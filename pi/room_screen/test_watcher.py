"""Run with: python -m unittest discover -s pi/room_screen"""

import json
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import watcher

URL = 'https://example.test/ecran/key'
STATE = URL + '/etat'
WAITING = watcher.WAITING_URL
KEY = 'k' * 43


class FakeBrowser:

    def __init__(self):
        self.page_url = WAITING
        self.visited = []
        self.messages = []
        self.broken = False

    def connect(self):
        if self.broken:
            raise OSError('broken')

    def close(self):
        pass

    def evaluate(self, expression):
        if expression == 'location.href':
            return self.page_url
        self.messages.append(expression)
        return None

    def navigate(self, url):
        self.page_url = url
        self.visited.append(url)

    def capture(self):
        return 'picture of ' + self.page_url


class TestReadUrl(unittest.TestCase):

    def read(self, content):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, 'ecran.txt')
            path.write_bytes(content)
            return watcher.read_url(path)

    def test_windows_file_with_comments(self):
        content = b'\xef\xbb\xbf# Adresse\r\n\r\n  ' + URL.encode() + b'  \r\n'
        self.assertEqual(self.read(content), URL)

    def test_comment_not_saved_as_utf8(self):
        self.assertEqual(self.read(b'# \xe9cran\n' + URL.encode()), URL)

    def test_not_a_web_address(self):
        self.assertEqual(self.read(b'file:///etc/passwd\n' + URL.encode()), '')
        self.assertEqual(self.read(b'# nothing yet\n'), '')

    def test_plain_http_is_refused(self):
        self.assertEqual(self.read(b'http://example.test/ecran/key\n'), '')
        self.assertEqual(self.read(b'HTTPS://example.test/ecran/key\n'), 'HTTPS://example.test/ecran/key')

    def test_missing_file(self):
        self.assertEqual(watcher.read_url('/nowhere/ecran.txt'), '')


class TestHeartbeatPath(unittest.TestCase):

    def test_room_screen_and_other_page(self):
        self.assertEqual(watcher.heartbeat_path(URL + '/'), '/ecran/key/etat')
        self.assertIsNone(watcher.heartbeat_path('https://example.test/menu'))


class TestWatcher(unittest.TestCase):

    def setUp(self):
        self.now = 0
        self.url = URL
        self.status = 'ok'
        self.restarts = 0
        self.browser = FakeBrowser()
        self.watcher = watcher.Watcher(
            lambda: self.url, lambda url: self.status, self._count_restart,
            clock=lambda: self.now)
        self.watcher.browser = self.browser

    def _count_restart(self):
        self.restarts += 1

    def tick(self, after=5):
        self.now += after
        self.watcher.tick()

    def test_waits_for_the_network_then_loads(self):
        self.status = 'unreachable'
        self.tick()
        self.assertEqual(self.browser.visited, [])
        self.assertIn('En attente', self.browser.messages[-1])
        self.status = 'ok'
        self.tick()
        self.assertEqual(self.browser.visited, [URL])

    def test_error_page_goes_back_to_the_waiting_page(self):
        self.browser.page_url = 'chrome-error://chromewebdata/'
        self.status = 'unreachable'
        self.tick()
        self.assertEqual(self.browser.visited, [WAITING])

    def test_no_address(self):
        self.url = ''
        self.tick()
        self.assertEqual(self.browser.visited, [])
        self.assertIn('Aucune adresse', self.browser.messages[-1])

    def test_polling_page_is_left_alone(self):
        self.tick()
        for _count in range(20):
            self.tick(after=30)
            self.watcher.on_request(STATE)
        self.assertEqual(self.browser.visited, [URL])

    def test_silent_page_is_reloaded_then_chromium_restarted(self):
        self.tick()
        self.tick(after=200)
        self.tick(after=200)
        self.assertEqual(self.browser.visited, [URL, URL, URL])
        self.assertEqual(self.restarts, 0)
        self.tick(after=200)
        self.assertEqual(self.restarts, 1)

    def test_silent_page_without_network_is_kept(self):
        self.tick()
        self.status = 'unreachable'
        for _count in range(10):
            self.tick(after=200)
        self.assertEqual(self.browser.visited, [URL])
        self.assertEqual(self.restarts, 0)

    def test_other_page_needs_no_heartbeat(self):
        self.url = 'https://example.test/menu'
        self.tick()
        self.tick(after=1000)
        self.assertEqual(self.browser.visited, [self.url])

    def test_new_address_is_loaded(self):
        self.tick()
        self.url = URL + '2'
        self.tick()
        self.assertEqual(self.browser.visited, [URL, URL + '2'])

    def test_hung_chromium_is_restarted(self):
        self.tick()
        self.browser.broken = True
        self.tick()
        self.assertEqual(self.restarts, 0)
        self.tick(after=watcher.HUNG_SECONDS)
        self.assertEqual(self.restarts, 1)


SITE = 'https://example.test'


class TestPairedDevice(unittest.TestCase):

    def setUp(self):
        self.now = 0
        self.answer = {'code': '123456'}
        self.calls = []
        self.reboots = 0
        self.captures = []
        self.browser = FakeBrowser()
        self.watcher = watcher.Watcher(
            lambda: SITE, lambda url: 'ok', self.fail, call_server=self._call,
            reboot=self._count_reboot, send_capture=self._capture, clock=lambda: self.now)
        self.watcher.browser = self.browser

    def _call(self, base, page_state):
        self.calls.append(page_state)
        return self.answer

    def _count_reboot(self):
        self.reboots += 1

    def _capture(self, base, image):
        self.captures.append((base, image))

    def tick(self, after=30):
        self.now += after
        self.watcher.tick()

    def test_code_then_room(self):
        self.tick()
        self.assertIn('123 456', json.loads('"%s"' % self.browser.messages[-1].split('"')[1]))
        self.answer = {'url': '/ecran/key', 'command': ''}
        self.tick()
        self.assertEqual(self.browser.visited, [SITE + '/ecran/key'])

    def test_called_every_30_seconds_only(self):
        for _count in range(7):
            self.tick(after=5)
        self.assertEqual(len(self.calls), 2)

    def test_removed_screen_shows_a_code_again(self):
        self.answer = {'url': '/ecran/key', 'command': ''}
        self.tick()
        self.answer = {'code': '654321'}
        self.tick()
        self.assertEqual(self.browser.page_url, WAITING)

    def test_nothing_chosen(self):
        self.answer = {'url': '', 'command': ''}
        self.tick()
        self.assertIn('Aucun contenu', self.browser.messages[-1])

    def test_unreachable_keeps_the_last_answer(self):
        self.answer = {'url': '/ecran/key', 'command': ''}
        self.tick()
        self.answer = None
        self.tick()
        self.answer = watcher.DIRECT
        self.tick()
        self.assertEqual(self.browser.visited, [SITE + '/ecran/key'])

    def test_site_which_is_not_odoo_is_shown_as_it_is(self):
        self.answer = watcher.DIRECT
        self.tick()
        self.assertEqual(self.browser.visited, [SITE])

    def test_commands(self):
        self.answer = {'url': '/ecran/key', 'command': ''}
        self.tick()
        self.answer = {'url': '/ecran/key', 'command': 'reload'}
        self.tick()
        self.assertEqual(self.browser.visited, [SITE + '/ecran/key'] * 2)
        self.answer = {'url': '/ecran/key', 'command': 'reboot'}
        self.tick()
        self.assertEqual(self.reboots, 1)

    def test_capture_is_sent_once(self):
        self.answer = {'url': '/ecran/key', 'command': ''}
        self.tick()
        self.answer = {'url': '/ecran/key', 'command': 'screenshot'}
        self.tick()
        self.answer = {'url': '/ecran/key', 'command': ''}
        self.tick()
        self.assertEqual(self.captures, [(SITE, 'picture of %s/ecran/key' % SITE)])

    def test_reports_the_page(self):
        self.answer = {'url': '/ecran/key', 'command': ''}
        self.tick()
        self.tick()
        self.tick(after=120)
        self.assertEqual(self.calls, ['waiting', 'ok', 'silent'])


class TestCallServer(unittest.TestCase):

    def setUp(self):
        test = self
        self.received = []
        self.page_status = 200

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                if not test.page_status:
                    return
                self.send_response(test.page_status)
                self.send_header('Content-Length', '0')
                self.end_headers()

            def do_POST(self):
                body = self.rfile.read(int(self.headers['Content-Length']))
                status, content, location = test.routes.get(self.path, (404, b'', None))
                test.received.append((self.path, json.loads(body)))
                if not status:
                    return
                self.send_response(status)
                if location:
                    self.send_header('Location', location)
                self.send_header('Content-Length', str(len(content)))
                self.end_headers()
                self.wfile.write(content)

        server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.base = 'http://127.0.0.1:%d' % server.server_address[1]

    def call(self, status, content=b'', location=None):
        self.routes = {'/ecran/appareil': (status, content, location), '/moved': (200, b'{"code": "1"}', None)}
        return watcher.call_server(self.base, KEY, 'ok')

    def test_answers(self):
        self.assertEqual(self.call(200, b'{"code": "1"}'), {'code': '1'})
        self.assertEqual(self.received[-1], ('/ecran/appareil', {'key': KEY, 'page': 'ok'}))
        self.assertIsNone(self.call(200, b'{"error": "full"}'))
        self.assertIsNone(self.call(503))
        self.assertEqual(self.call(404), watcher.DIRECT)
        self.assertEqual(self.call(200, b'<html></html>'), watcher.DIRECT)

    def test_site_which_drops_the_post(self):
        self.assertEqual(self.call(0), watcher.DIRECT)

    def test_server_which_drops_everything(self):
        self.page_status = 0
        self.assertIsNone(self.call(0))

    def test_capture(self):
        self.routes = {'/ecran/appareil/capture': (200, b'{"stored": true}', None)}
        watcher.send_capture(self.base, KEY, 'abc')
        self.assertEqual(self.received, [('/ecran/appareil/capture', {'key': KEY, 'image': 'abc'})])

    def test_refused_capture_is_not_an_error(self):
        self.routes = {}
        watcher.send_capture(self.base, KEY, 'abc')

    def test_redirect_keeps_the_post(self):
        self.assertEqual(self.call(301, location='/moved'), {'code': '1'})
        self.assertEqual(self.received[-1], ('/moved', {'key': KEY, 'page': 'ok'}))


class TestReadKey(unittest.TestCase):

    def test_made_once(self):
        with tempfile.TemporaryDirectory() as folder:
            key = watcher.read_key(folder)
            self.assertEqual(len(key), 43)
            self.assertEqual(watcher.read_key(folder), key)


if __name__ == '__main__':
    unittest.main()
