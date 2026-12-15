#!/usr/bin/env python3
"""Keeps the kiosk Chromium of a room screen on its address.

Chromium is driven through its DevTools port, open to this device only. A page
is reloaded only when the server answers: without network, the slideshow on
screen goes on, and a reload would replace it with an error page.

ecran.txt holds either a full address, shown as it is, or the address of an
Odoo site: the device then calls it every 30 seconds with its own secret key,
and is told its pairing code, or what to show and what to do.

The address is a secret: it is never written to the logs.
"""

import http.client
import json
import os
import secrets
import subprocess
import time
import urllib.error
import urllib.request
from functools import partial
from urllib.parse import urljoin, urlsplit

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
# How often Odoo is called, and a site which is not Odoo asked again.
CALL_SECONDS = 30
DIRECT_RECHECK_SECONDS = 300
# A room screen unheard for this long is reported as frozen.
REPORT_SILENT_SECONDS = 90
STATE_DIRECTORY = '/var/lib/ofunero-screen'
DEVICE_PATH = '/ecran/appareil'
CAPTURE_PATH = '/ecran/appareil/capture'
# Encoding a full screen takes a while on a slow Pi.
CAPTURE_TIMEOUT_SECONDS = 30
# What call_server answers for a site which is not Ofunero.
DIRECT = 'direct'
WEB_PREFIXES = ('https://', 'http://')
# The address of ecran.txt: the key of the screen travels with every call,
# never in clear over the network.
CONFIG_PREFIX = 'https://'

# Shown on the waiting page, in French like the rest of the screen.
MESSAGES = {
    'no_url': "Aucune adresse. Inscrivez-la dans le fichier ecran.txt.",
    'not_found': "Adresse introuvable. Vérifiez le fichier ecran.txt.",
    'unreachable': "En attente du réseau…",
    'no_content': "Aucun contenu choisi pour cet écran dans Odoo.",
    'code': "Code de jumelage\n%s\nDans Odoo : Écrans, « Ajouter un écran »",
}


def read_url(path=CONFIG_PATH):
    """Return the first line of ``path`` that is not a comment, if it is an
    https address, else an empty string."""
    try:
        # utf-8-sig and errors='replace': the file may come from Windows.
        with open(path, encoding='utf-8-sig', errors='replace') as config:
            lines = config.read().splitlines()
    except OSError:
        return ''
    for line in lines:
        line = line.strip()
        if line and not line.startswith('#'):
            return line if line.lower().startswith(CONFIG_PREFIX) else ''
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


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """urllib would follow a redirected POST with a GET."""

    def redirect_request(self, *args, **kwargs):
        return None


def _post(address, payload, timeout=10):
    """POST ``payload`` as JSON, following redirects, and return the body."""
    body = json.dumps(payload).encode()
    opener = urllib.request.build_opener(_NoRedirect)
    for hop in range(3):
        request = urllib.request.Request(address, data=body, method='POST', headers={
            'Content-Type': 'application/json', 'User-Agent': 'ofunero-screen'})
        try:
            with opener.open(request, timeout=timeout) as response:
                return response.read()
        except urllib.error.HTTPError as error:
            location = error.headers.get('Location')
            if hop == 2 or error.code not in (301, 302, 303, 307, 308) or not location:
                raise
            address = urljoin(address, location)


def send_capture(base, key, image):
    """Send the capture of the screen, ``image`` in base64, to Odoo."""
    try:
        _post(urljoin(base, CAPTURE_PATH), {'key': key, 'image': image}, CAPTURE_TIMEOUT_SECONDS)
    except (OSError, ValueError, http.client.HTTPException) as error:
        print('Capture not sent (%s)' % type(error).__name__)


def call_server(base, key, page_state):
    """Call Odoo at ``base``. Return its answer, ``DIRECT`` when the site is not
    Ofunero, or None when it cannot be reached."""
    try:
        content = _post(urljoin(base, DEVICE_PATH), {'key': key, 'page': page_state})
    except urllib.error.HTTPError as error:
        # Refused: not Ofunero. 408 and 429 only ask to try later.
        refused = 400 <= error.code < 500 and error.code not in (408, 429)
        return DIRECT if refused or error.code == 501 else None
    except http.client.RemoteDisconnected:
        # Some sites drop a POST instead of refusing it: when the page itself
        # answers, this is not Ofunero.
        return DIRECT if check_server(base) == 'ok' else None
    except (OSError, ValueError, http.client.HTTPException):
        return None
    try:
        answer = json.loads(content)
    except ValueError:
        return DIRECT
    if not isinstance(answer, dict):
        return DIRECT
    if isinstance(answer.get('code'), str) or isinstance(answer.get('url'), str):
        return answer
    return None


def read_key(folder):
    """Return the secret key of this device, made up at its first start."""
    path = os.path.join(folder, 'key')
    try:
        with open(path, encoding='ascii') as stored:
            key = stored.read().strip()
    except OSError:
        key = ''
    if len(key) < 32:
        key = secrets.token_urlsafe(32)
        with open(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), 'w') as stored:
            stored.write(key)
    return key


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

    def capture(self):
        """Return what the page shows, as a JPEG picture in base64."""
        result = self._call(
            'Page.captureScreenshot', {'format': 'jpeg', 'quality': 70}, CAPTURE_TIMEOUT_SECONDS)
        return result['data']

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

    def _call(self, method, params=None, timeout=10):
        self.last_id += 1
        self.socket.settimeout(timeout)
        self.socket.send(json.dumps({'id': self.last_id, 'method': method, 'params': params or {}}))
        deadline = time.monotonic() + timeout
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

    def __init__(self, read_url, check_server, restart, call_server=None, reboot=None,
                 send_capture=None, waiting_url=WAITING_URL, clock=time.monotonic,
                 silence_seconds=SILENCE_SECONDS, hung_seconds=HUNG_SECONDS):
        self.browser = None
        self.call_server = call_server
        self.reboot = reboot
        self.send_capture = send_capture
        self.capture_asked = False
        # The Odoo site of ecran.txt, its last answer and the next call.
        self.server = None
        self.answer = None
        self.next_call = 0
        self.browser_answers = True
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
        target, message, replace = self._target(self.read_url())
        try:
            self.browser.connect()
            page_url = self.browser.evaluate('location.href') or ''
            self._supervise(page_url, target, message, replace)
            if self.capture_asked:
                # Asked once: a capture which fails is not tried again.
                self.capture_asked = False
                self.send_capture(self.server, image=self.browser.capture())
        except Exception as error:  # the watcher outlives any failure of the browser
            print('Chromium does not answer (%s)' % type(error).__name__)
            self.browser.close()
            self.browser_answers = False
            if self.clock() - self.last_answer > self.hung_seconds:
                self._restart('Chromium hung')
        else:
            self.browser_answers = True
            self.last_answer = self.clock()

    def _target(self, url):
        """Return the address to show for ``url``, the line of ecran.txt, or why
        there is none and whether this replaces the page on screen."""
        if not url:
            return None, MESSAGES['no_url'], False
        if urlsplit(url).path not in ('', '/'):
            return url, None, False
        if url != self.server:
            self.server, self.answer, self.next_call = url, None, 0
        if self.clock() >= self.next_call:
            self._call()
        if self.answer is None:
            return None, MESSAGES['unreachable'], False
        if self.answer == DIRECT:
            return url, None, False
        if 'code' in self.answer:
            code = self.answer['code']
            return None, MESSAGES['code'] % ('%s %s' % (code[:3], code[3:])), True
        if not self.answer['url']:
            return None, MESSAGES['no_content'], True
        return urljoin(url, self.answer['url']), None, False

    def _call(self):
        answer = self.call_server(self.server, page_state=self._page_state())
        if answer is None or (answer == DIRECT and isinstance(self.answer, dict)):
            # Unreachable, or a maintenance page in place of Odoo: the last
            # answer still holds.
            self.next_call = self.clock() + (CALL_SECONDS if self.answer else TICK_SECONDS)
            return
        self.answer = answer
        self.next_call = self.clock() + (
            DIRECT_RECHECK_SECONDS if answer == DIRECT else CALL_SECONDS)
        command = '' if answer == DIRECT else answer.get('command')
        if command == 'reload':
            print('Reload asked from Odoo')
            self.loaded_url = None
        elif command == 'reboot':
            print('Reboot asked from Odoo')
            self.reboot()
        elif command == 'screenshot':
            print('Capture asked from Odoo')
            self.capture_asked = True

    def _page_state(self):
        if not self.loaded_url:
            return 'waiting'
        if not self.browser_answers or (
                heartbeat_path(self.loaded_url)
                and self.clock() - self.last_heard > REPORT_SILENT_SECONDS):
            return 'silent'
        return 'ok'

    def _supervise(self, page_url, url, message, replace):
        if not url:
            if replace:
                self.loaded_url = None
            self._wait(message, page_url, replace)
            return
        on_web_page = page_url.startswith(WEB_PREFIXES)
        up_to_date = on_web_page and url == self.loaded_url
        silent = bool(up_to_date and heartbeat_path(url)
                      and self.clock() - self.last_heard > self.silence_seconds)
        if up_to_date and not silent:
            return
        status = self.check_server(url)
        if status != 'ok':
            self._wait(MESSAGES[status], page_url)
            return
        if silent:
            if self.reloads >= RELOADS_BEFORE_RESTART:
                self._restart('page still silent')
                return
            self.reloads += 1
            print('Page silent: reloading')
        self.loaded_url, self.last_heard = url, self.clock()
        self.browser.navigate(url)

    def _wait(self, message, page_url, replace=False):
        """Say why nothing is shown. A web page already on screen is left alone,
        unless ``replace``."""
        if page_url.startswith(WEB_PREFIXES) and not replace:
            return
        if page_url != self.waiting_url:
            self.browser.navigate(self.waiting_url)
        self.browser.evaluate(
            "var el = document.getElementById('message'); if (el) { el.textContent = %s; }"
            % json.dumps(message))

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


def reboot_device():
    subprocess.run(['sudo', '-n', '/usr/bin/systemctl', 'reboot'], check=False)


def main():
    key = read_key(os.environ.get('STATE_DIRECTORY', STATE_DIRECTORY))
    watcher = Watcher(
        read_url, check_server, restart_chromium,
        call_server=partial(call_server, key=key), reboot=reboot_device,
        send_capture=partial(send_capture, key=key))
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
