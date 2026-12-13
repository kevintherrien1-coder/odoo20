"""Run with: python -m unittest discover -s pi/room_screen"""

import tempfile
import unittest
from pathlib import Path

import watcher

URL = 'https://example.test/ecran/key'
STATE = URL + '/etat'
WAITING = watcher.WAITING_URL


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


if __name__ == '__main__':
    unittest.main()
