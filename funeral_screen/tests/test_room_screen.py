from datetime import timedelta

from psycopg2 import IntegrityError

from odoo import fields
from odoo.exceptions import AccessError
from odoo.tests import HttpCase, new_test_user, tagged
from odoo.tools import mute_logger
from odoo.tools.binary import BinaryBytes

from odoo.addons.funeral_album.tests.common import picture
from odoo.addons.funeral_deceased.tests.common import TRACKER_MARKERS, enable_website_trackers
from odoo.addons.funeral_deceased.tests.common import create_funeral_case


@tagged('post_install', '-at_install')
class TestRoomScreen(HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Partner = cls.env['res.partner']
        cls.deceased = create_funeral_case(Partner.env, 'Jeanne Tremblay', **{
            'birth_date': '1942-03-04',
            'death_date': '2026-11-20', 'image_1920': BinaryBytes(picture()),
        })
        cls.neighbour = create_funeral_case(Partner.env, 'Paul Gagnon', **{})
        location = Partner.create({'name': 'Salon des Pins', 'is_funeral_location': True})
        cls.room, cls.other_room = cls.env['ofunero.room'].create([
            {'name': name, 'location_id': location.id, 'preparation_time': 0}
            for name in ('Salle Érable', 'Salle Bouleau')
        ])
        cls.room.action_generate_screen_token()
        cls.url = '/ecran/%s' % cls.room.screen_token
        cls.photo = cls._create_photo(cls.deceased, 'Au chalet')
        cls.neighbour_photo = cls._create_photo(cls.neighbour, 'Autre album')

    @classmethod
    def _create_photo(cls, deceased, caption):
        return cls.env['ofunero.album.photo'].create({
            'case_id': deceased.id, 'caption': caption, 'image_1920': BinaryBytes(picture()),
        })

    def _book(self, start, end=None, deceased=None, room=None, **values):
        """Book from ``start`` to ``end`` minutes from now."""
        now = fields.Datetime.now()
        end = start + 60 if end is None else end
        return self.env['ofunero.room.booking'].create({
            'name': 'Objet interne',
            'notes': 'Note interne',
            'room_id': (room or self.room).id,
            'case_id': (self.deceased if deceased is None else deceased).id,
            'date_start': now + timedelta(minutes=start),
            'date_end': now + timedelta(minutes=end),
            **values,
        })

    def _chosen(self):
        return self.room._get_screen_booking(fields.Datetime.now())

    def _session(self):
        response = self.url_open(self.url + '/etat')
        self.assertEqual(response.status_code, 200)
        return response.json()['session']

    def _photo_status(self, photo=None):
        return self.url_open('%s/photo/%d' % (self.url, (photo or self.photo).id)).status_code

    # The address

    def test_screen_loads_no_third_party_code(self):
        enable_website_trackers(self.env)
        page = self.url_open(self.url)
        self.assertEqual(page.status_code, 200)
        self.assertEqual(page.headers['Referrer-Policy'], 'no-referrer')
        for marker in TRACKER_MARKERS:
            self.assertNotIn(marker, page.text)

    def test_each_address_is_long_and_replaceable(self):
        token = self.room.screen_token
        self.assertGreaterEqual(len(token), 40)
        self.assertTrue(self.room.screen_url.endswith('/ecran/' + token))
        self.assertFalse(self.other_room.screen_token)
        self.room.action_generate_screen_token()
        self.assertNotEqual(self.room.screen_token, token)
        self.assertEqual(self.url_open('/ecran/' + token).status_code, 404)
        self.assertEqual(self.url_open('/ecran/%s' % self.room.screen_token).status_code, 200)
        self.room.action_disable_screen()
        self.assertEqual(self.url_open(self.url + '/etat').status_code, 404)

    def test_wrong_address_is_not_found(self):
        for token in ('x', 'a' * 43, 'a' * 200, 'False'):
            self.assertEqual(self.url_open('/ecran/%s' % token).status_code, 404, token)

    def test_copied_room_has_no_address(self):
        self.assertFalse(self.room.copy({'name': 'Copie'}).screen_token)

    def test_margins_are_bounded(self):
        with self.assertRaises(IntegrityError), mute_logger('odoo.sql_db'):
            self.room.screen_before_minutes = -1
            self.room.flush_recordset()

    # The booking shown

    def test_idle_without_booking(self):
        self.assertIsNone(self._session())
        self.assertEqual(self._photo_status(), 404)

    def test_window_before_and_after(self):
        for start, end, shown in (
            (29, 90, True), (40, 90, False), (-90, -14, True), (-90, -20, False), (-10, 50, True),
        ):
            booking = self._book(start, end)
            self.assertEqual(self._chosen() == booking, shown, (start, end))
            booking.unlink()

    def test_margins_are_chosen_by_room(self):
        booking = self._book(45, 90)
        self.assertFalse(self._chosen())
        self.room.screen_before_minutes = 60
        self.assertEqual(self._chosen(), booking)

    def test_booking_in_progress_wins(self):
        ended = self._book(-70, -5, deceased=self.neighbour)
        upcoming = self._book(20, 80, deceased=self.neighbour)
        current = self._book(-4, 10)
        self.assertEqual(self._chosen(), current)
        current.state = 'cancelled'
        self.assertEqual(self._chosen(), upcoming)
        upcoming.state = 'cancelled'
        self.assertEqual(self._chosen(), ended)

    def test_bookings_that_show_nothing(self):
        self._book(-10, state='cancelled')
        self._book(-10, room=self.other_room)
        self.assertFalse(self._chosen())
        self._book(-9, deceased=self.env['res.partner'])
        self.assertFalse(self._chosen())

    def test_album_left_off_does_not_borrow_a_neighbour(self):
        self._book(-70, -5, deceased=self.neighbour)
        self._book(-4, 50, show_album_on_screen=False)
        self.assertFalse(self._chosen())
        self.assertEqual(self._photo_status(self.neighbour_photo), 404)

    # What the screen gets

    def test_session_during_a_booking(self):
        self._book(-10)
        session = self._session()
        self.assertEqual(session['name'], 'Jeanne Tremblay')
        self.assertEqual(session['years'], '1942 - 2026')
        self.assertEqual([slide['caption'] for slide in session['slides']], ['Au chalet'])
        self.assertTrue(session['ends_at'].endswith('Z'))
        text = self.url_open(self.url + '/etat').text
        for secret in ('Objet interne', 'Note interne', 'Autre album', 'Paul'):
            self.assertNotIn(secret, text)
        response = self.url_open(session['slides'][0]['url'])
        self.assertTrue(response.headers['Content-Type'].startswith('image/'))
        self.assertEqual(response.headers['Cache-Control'], 'no-store')
        portrait = self.url_open(session['portrait_url'])
        self.assertTrue(portrait.headers['Content-Type'].startswith('image/'))

    def test_only_the_photos_of_the_current_deceased(self):
        self._book(-10)
        self.assertEqual(self._photo_status(), 200)
        self.assertEqual(self._photo_status(self.neighbour_photo), 404)
        for deceased in (self.neighbour, self.room.location_id):
            path = '%s/portrait/%d' % (self.url, deceased.id)
            self.assertEqual(self.url_open(path).status_code, 404)

    def test_photos_close_with_the_booking(self):
        booking = self._book(-10)
        self.assertEqual(self._photo_status(), 200)
        booking.state = 'cancelled'
        self.assertEqual(self._photo_status(), 404)

    def test_another_room_does_not_see_the_booking(self):
        self.other_room.action_generate_screen_token()
        self._book(-10)
        response = self.url_open('/ecran/%s/etat' % self.other_room.screen_token)
        self.assertIsNone(response.json()['session'])

    def test_page_names_only_the_room(self):
        self._book(-10)
        response = self.url_open(self.url)
        self.assertIn('Salle Érable', response.text)
        self.assertNotIn('Jeanne', response.text)
        self.assertIn('noindex', response.headers['X-Robots-Tag'])
        self.assertEqual(response.headers['Cache-Control'], 'no-store')
        self.assertEqual(response.headers['Referrer-Policy'], 'no-referrer')

    def test_portal_user_cannot_read_the_key(self):
        user = new_test_user(self.env, login='screen_portal', groups='base.group_portal')
        with self.assertRaises(AccessError), mute_logger('odoo.addons.base.models.ir_access'):
            self.room.with_user(user).read(['screen_token'])

    # The QR code of the request page

    def _qr_status(self):
        return self.url_open(self.url + '/qr').status_code

    def test_qr_code_leads_to_the_request_page(self):
        self.deceased.obituary_published = True
        self._book(-10)
        session = self._session()
        self.assertIn('Jeanne', session['request_text'])
        response = self.url_open(session['request_qr_url'])
        self.assertEqual(response.headers['Content-Type'], 'image/png')
        self.assertEqual(response.headers['Cache-Control'], 'no-store')
        # The code holds the address of the request page, never the screen's key.
        request_url = self.deceased.access_request_url
        self.assertIn('/demande-acces/', request_url)
        self.assertNotIn(self.room.screen_token, request_url)
        self.assertNotIn(self.room.screen_token, session['request_qr_url'].split('/qr')[1])

    def test_qr_code_only_during_a_booking(self):
        self.deceased.obituary_published = True
        self.assertEqual(self._qr_status(), 404)
        booking = self._book(-10)
        self.assertEqual(self._qr_status(), 200)
        booking.state = 'cancelled'
        self.assertEqual(self._qr_status(), 404)

    def test_qr_code_follows_the_room_and_the_obituary(self):
        self._book(-10)
        self.assertEqual(self._qr_status(), 404)
        self.assertFalse(self._session()['request_qr_url'])
        self.deceased.obituary_published = True
        self.room.screen_show_request_qr = False
        self.assertEqual(self._qr_status(), 404)
        self.assertFalse(self._session()['request_qr_url'])
        self.assertFalse(self._session()['request_text'])

    def test_new_request_address_changes_the_qr_code(self):
        self.deceased.obituary_published = True
        self._book(-10)
        before = self._session()['request_qr_url']
        self.deceased.action_renew_access_request_token()
        self.assertNotEqual(self._session()['request_qr_url'], before)
