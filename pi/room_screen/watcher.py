#!/usr/bin/env python3
"""Keeps the kiosk Chromium of a room screen on its address.

Chromium is driven through its DevTools port, open to this device only. A page
is reloaded only when the server answers: without network, the slideshow on
screen goes on, and a reload would replace it with an error page.

The address is a secret: it is never written to the logs.
"""

import http.client
import json
import subprocess
import time
import urllib.error
import urllib.request
from urllib.parse import urlsplit

CONFIG_PATH = '/boot/firmware/ecran.txt'
WAITING_URL = 'file:///opt/ofunero-screen/waiting.html'
DEVTOOLS_PORT = 9222
TICK_SECONDS = 5
# The room screen page asks for its state every 30 seconds.
SILENCE_SECONDS = 180
# Chromium that answers nothing for this long is restarted. Long enough for its
# first start on a slow Pi, which must not be cut short.
HUNG_SECONDS = 180
RELOADS_BEFORE_RESTART = 2
WEB_PREFIXES = ('https://', 'http://')

# Shown on the waiting page, in French like the rest of the screen.
MESSAGES = {
    'no_url': "Aucune adresse. Inscrivez-la dans le fichier ecran.txt.",
    'not_found': "Adresse introuvable. Vérifiez le fichier ecran.txt.",
    'unreachable': "En attente du réseau…",
}


def read_url(path=CONFIG_PATH):
    """Return the first line of ``path`` that is not a comment, if it is a web
    address, else an empty string."""
    try:
        # utf-8-sig and errors='replace': the file may come from Windows.
        with open(path, encoding='utf-8-sig', errors='replace') as config:
            lines = config.read().splitlines()
    except OSError:
        return ''
    for line in lines:
        line = line.strip()
        if line and not line.startswith('#'):
            return line if line.startswith(WEB_PREFIXES) else ''
    return ''


def heartbeat_path(url):
    """Return the path the room screen page keeps requesting, or None when
    ``url`` is another page."""
    path = urlsplit(url).path.rstrip('/')
    return path + '/etat' if '/ecran/' in path else None


def check_server(url):
    """Return 'ok', 'not_found' or 'unreachable'."""
    is_room_screen = bool(heartbeat_path(url))
    target = url.rstrip('/') + '/etat' if is_room_screen else url
    request = urllib.request.Request(target, headers={'User-Agent': 'ofunero-screen'})
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            if is_room_screen and 'session' not in json.load(response):
                return 'unreachable'
            return 'ok'
    except urllib.error.HTTPError as error:
        return 'not_found' if error.code == 404 else 'unreachable'
    except (OSError, ValueError, TypeError, http.client.HTTPException):
        return 'unreachable'


class Browser:
    """The one page of the kiosk, through the DevTools protocol."""

    def __init__(self, port, on_request):
        self.port = port
        self.on_request = on_request
        self.socket = None
        self.last_id = 0

    def connect(self):
        if self.socket:
            return
        import websocket  # Debian package python3-websocket

        with urllib.request.urlopen('http://127.0.0.1:%d/json' % self.port, timeout=5) as response:
            pages = [target for target in json.load(response) if target.get('type') == 'page']
        if not pages:
            raise OSError('no page')
        self.socket = websocket.create_connection(
            pages[0]['webSocketDebuggerUrl'], timeout=10, suppress_origin=True)
        self._call('Network.enable')

    def close(self):
        if self.socket:
            self.socket.close()
            self.socket = None

    def evaluate(self, expression):
        result = self._call('Runtime.evaluate', {'expression': expression, 'returnByValue': True})
        return result.get('result', {}).get('value')

    def navigate(self, url):
        self._call('Page.navigate', {'url': url})

    def listen(self, seconds):
        """Read the events of the next ``seconds``."""
        if not self.socket:
            time.sleep(seconds)
            return
        import websocket

        end = time.monotonic() + seconds
        while (left := end - time.monotonic()) > 0:
            self.socket.settimeout(left)
            try:
                self._receive()
            except websocket.WebSocketTimeoutException:
                return

    def _call(self, method, params=None):
        self.last_id += 1
        self.socket.settimeout(10)
        self.socket.send(json.dumps({'id': self.last_id, 'method': method, 'params': params or {}}))
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            message = self._receive()
            if message.get('id') == self.last_id:
                if 'error' in message:
                    raise OSError(method)
                return message.get('result', {})
        raise TimeoutError(method)

    def _receive(self):
        message = json.loads(self.socket.recv())
        if message.get('method') == 'Network.requestWillBeSent':
            self.on_request(message['params']['request']['url'])
        return message


class Watcher:
    """Decides, at each tick, whether the page must be loaded again."""

    def __init__(self, read_url, check_server, restart, waiting_url=WAITING_URL,
                 clock=time.monotonic, silence_seconds=SILENCE_SECONDS, hung_seconds=HUNG_SECONDS):
        self.browser = None
        self.read_url = read_url
        self.check_server = check_server
        self.restart = restart
        self.waiting_url = waiting_url
        self.clock = clock
        self.silence_seconds = silence_seconds
        self.hung_seconds = hung_seconds
        # The address last sent to Chromium, and when its page was last heard.
        self.loaded_url = None
        self.last_heard = clock()
        self.last_answer = clock()
        self.reloads = 0

    def on_request(self, request_url):
        if self.loaded_url and urlsplit(request_url).path == heartbeat_path(self.loaded_url):
            self.last_heard = self.clock()
            self.reloads = 0

    def tick(self):
        try:
            self.browser.connect()
            self._supervise(self.browser.evaluate('location.href') or '')
        except Exception as error:  # the watcher outlives any failure of the browser
            print('Chromium does not answer (%s)' % type(error).__name__)
            self.browser.close()
            if self.clock() - self.last_answer > self.hung_seconds:
                self._restart('Chromium hung')
        else:
            self.last_answer = self.clock()

    def _supervise(self, page_url):
        url = self.read_url()
        if not url:
            self._wait('no_url', page_url)
            return
        on_web_page = page_url.startswith(WEB_PREFIXES)
        up_to_date = on_web_page and url == self.loaded_url
        silent = bool(up_to_date and heartbeat_path(url)
                      and self.clock() - self.last_heard > self.silence_seconds)
        if up_to_date and not silent:
            return
        status = self.check_server(url)
        if status != 'ok':
            self._wait(status, page_url)
            return
        if silent:
            if self.reloads >= RELOADS_BEFORE_RESTART:
                self._restart('page still silent')
                return
            self.reloads += 1
            print('Page silent: reloading')
        self.loaded_url, self.last_heard = url, self.clock()
        self.browser.navigate(url)

    def _wait(self, status, page_url):
        """Say why nothing is shown. A web page already on screen is left alone."""
        if page_url.startswith(WEB_PREFIXES):
            return
        if page_url != self.waiting_url:
            self.browser.navigate(self.waiting_url)
        self.browser.evaluate(
            "var el = document.getElementById('message'); if (el) { el.textContent = %s; }"
            % json.dumps(MESSAGES[status]))

    def _restart(self, reason):
        print('Restarting Chromium: %s' % reason)
        self.restart()
        self.loaded_url = None
        self.reloads = 0
        self.last_answer = self.clock()


def restart_chromium():
    """Kill Chromium; the kiosk service starts it again."""
    subprocess.run(
        ['pkill', '-KILL', '-f', '--', '--remote-debugging-port=%d' % DEVTOOLS_PORT], check=False)


def main():
    watcher = Watcher(read_url, check_server, restart_chromium)
    watcher.browser = Browser(DEVTOOLS_PORT, watcher.on_request)
    while True:
        watcher.tick()
        try:
            watcher.browser.listen(TICK_SECONDS)
        except Exception:  # connection lost: the next tick connects again
            watcher.browser.close()
            time.sleep(TICK_SECONDS)


if __name__ == '__main__':
    main()
