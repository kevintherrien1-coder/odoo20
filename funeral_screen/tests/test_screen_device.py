import base64
from datetime import timedelta

from odoo import fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import HttpCase, new_test_user, tagged

from odoo.addons.funeral_album.tests.common import picture
from odoo.addons.funeral_screen.models import ofunero_screen

KEY = 'k' * 43


@tagged('post_install', '-at_install')
class TestScreenDevice(HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        location = cls.env['res.partner'].create({'name': 'Salon des Pins', 'is_funeral_location': True})
        cls.room = cls.env['ofunero.room'].create({'name': 'Salle Érable', 'location_id': location.id})
        cls.manager = new_test_user(
            cls.env, 'screen_manager', 'base.group_user,funeral_screen.group_screen_manager')
        cls.employee = new_test_user(cls.env, 'screen_employee', 'base.group_user')
        cls.portal = new_test_user(cls.env, 'screen_portal', 'base.group_portal')

    def _call(self, key=KEY, page='ok'):
        response = self.url_open('/ecran/appareil', json={'key': key, 'page': page})
        self.assertEqual(response.headers['Cache-Control'], 'no-store')
        return response.json()

    def _screens(self):
        return self.env['ofunero.screen'].search([('key_hash', '!=', False)])

    def _pair(self, code, **values):
        self.env['ofunero.screen.pair'].with_user(self.manager).create(
            {'code': code, 'name': 'Écran Érable', **values}).action_pair()
        return self._screens().filtered(lambda screen: screen.state == 'paired')

    def _paired_screen(self, **values):
        return self._pair(self._call()['code'], **values)

    def test_new_device_gets_one_code_and_nothing_else(self):
        answer = self._call()
        self.assertEqual(list(answer), ['code'])
        self.assertRegex(answer['code'], r'^\d{6}$')
        self.assertEqual(self._call(), answer)
        screen = self._screens()
        self.assertEqual(screen.state, 'pending')
        self.assertNotIn(KEY, screen.key_hash)

    def test_invalid_call(self):
        for body in ({'key': 'short'}, {'key': ['k'] * 43}, ['key']):
            self.assertEqual(self.url_open('/ecran/appareil', json=body).status_code, 400)
        self.assertEqual(self.url_open('/ecran/appareil', data='{').status_code, 400)
        self.assertFalse(self._screens())

    def test_code_is_renewed_after_an_hour(self):
        code = self._call()['code']
        screen = self._screens()
        screen.pairing_date = fields.Datetime.now() - timedelta(hours=2)
        with self.assertRaises(UserError):
            self._pair(code)
        self._call()
        self.assertGreater(screen.pairing_date, fields.Datetime.now() - timedelta(minutes=1))

    def test_waiting_devices_are_limited(self):
        self.patch(ofunero_screen, 'MAX_PENDING_SCREENS', 1)
        self._call()
        self.assertEqual(self._call(key='o' * 43), {'error': 'full'})
        self.assertEqual(len(self._screens()), 1)

    def test_abandoned_device_is_removed(self):
        self._call()
        self._screens().last_seen = fields.Datetime.now() - timedelta(hours=2)
        self.env['ofunero.screen']._remove_abandoned_screens()
        self.assertFalse(self._screens())

    def test_paired_screen_shows_its_room(self):
        code = self._call()['code']
        screen = self._pair('%s %s' % (code[:3], code[3:]), room_id=self.room.id)
        self.assertEqual(screen.room_id, self.room)
        self.assertTrue(self.room.screen_token, "Pairing gives the room its screen address")
        self.assertEqual(self._call(), {'url': '/ecran/%s' % self.room.screen_token, 'command': ''})
        self.room.action_disable_screen()
        self.assertEqual(self._call()['url'], '')

    def test_paired_screen_shows_a_free_address(self):
        screen = self._paired_screen(screen_type='url', url='https://example.com/menu')
        self.assertEqual(self._call()['url'], 'https://example.com/menu')
        with self.assertRaises(ValidationError):
            screen.url = 'file:///etc/passwd'

    def test_wrong_code(self):
        self._call()
        with self.assertRaises(UserError):
            self._pair('abc')

    def test_command_is_delivered_once_and_expires(self):
        screen = self._paired_screen()
        screen.with_user(self.employee).action_reboot()
        self.assertEqual(self._call()['command'], 'reboot')
        self.assertEqual(self._call()['command'], '')
        screen.action_reload()
        screen.command_date = fields.Datetime.now() - timedelta(minutes=10)
        self.assertEqual(self._call()['command'], '')

    def test_status(self):
        screen = self._paired_screen()
        self._call()
        self.assertEqual(screen.status, 'online')
        self._call(page='silent')
        screen.invalidate_recordset()
        self.assertEqual(screen.status, 'silent')
        screen.last_seen = fields.Datetime.now() - timedelta(minutes=5)
        self.assertEqual(screen.status, 'offline')

    def test_removed_screen_asks_to_be_paired_again(self):
        screen = self._paired_screen(room_id=self.room.id)
        screen.unlink()
        self.assertEqual(list(self._call()), ['code'])

    def _send_capture(self, image=None, key=KEY):
        image = picture() if image is None else image
        return self.url_open('/ecran/appareil/capture', json={
            'key': key, 'image': base64.b64encode(image).decode()}).status_code

    def test_capture_asked_by_the_team(self):
        screen = self._paired_screen()
        screen.with_user(self.employee).action_screenshot()
        self.assertEqual(self._call()['command'], 'screenshot')
        self.assertEqual(self._send_capture(), 200)
        self.assertTrue(screen.screenshot)
        self.assertTrue(screen.screenshot_date)
        self.assertTrue(screen.with_user(self.employee).screenshot)

    def test_capture_nobody_asked_for_is_refused(self):
        screen = self._paired_screen()
        self.assertEqual(self._send_capture(), 400)
        screen.action_screenshot()
        self.assertEqual(self._send_capture(key='o' * 43), 400)
        self.assertEqual(self._send_capture(b'<svg/>'), 400)
        oversized = b'\xff\xd8\xff' + bytes(ofunero_screen.MAX_SCREENSHOT_BYTES)
        self.assertEqual(self._send_capture(oversized), 400)
        screen.screenshot_requested = fields.Datetime.now() - timedelta(minutes=10)
        self.assertEqual(self._send_capture(), 400)
        self.assertFalse(screen.screenshot)

    def test_capture_of_a_waiting_device_is_refused(self):
        self._call()
        self._screens().screenshot_requested = fields.Datetime.now()
        self.assertEqual(self._send_capture(), 400)

    def test_access_rights(self):
        screen = self._paired_screen()
        as_employee = screen.with_user(self.employee)
        self.assertEqual(as_employee.name, 'Écran Érable')
        with self.assertRaises(AccessError):
            as_employee.name = 'Autre'
        with self.assertRaises(AccessError):
            self.env['ofunero.screen.pair'].with_user(self.employee).create({'code': '1', 'name': 'x'})
        with self.assertRaises(AccessError):
            as_employee.key_hash
        with self.assertRaises(AccessError):
            screen.with_user(self.portal).action_reboot()
