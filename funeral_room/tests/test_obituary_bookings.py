from odoo.tests import HttpCase, tagged


@tagged('post_install', '-at_install')
class TestObituaryBookings(HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.deceased = cls.env['ofunero.funeral.case'].create({
            'first_name': 'Jeanne',
            'last_name': 'Tremblay',
            'death_date': '2026-11-20',
            'obituary_published': True,
        })
        cls.church = cls.env['res.partner'].create({
            'name': 'Église Saint-Michel',
            'is_funeral_location': True,
            'street': '12 rue Principale & fils',
            'city': 'Montréal',
        })
        # Stored in UTC: 19:00 to 02:00 UTC is 14 h to 21 h in Montreal (EST).
        cls.booking = cls.env['ofunero.room.booking'].create({
            'name': 'Note interne',
            'case_id': cls.deceased.id,
            'event_type': 'funeral',
            'date_start': '2099-12-03 19:00:00',
            'date_end': '2099-12-04 02:00:00',
            'location_id': cls.church.id,
        })
        cls.env.ref('base.default_website').company_id.partner_id.tz = 'America/Toronto'

    def _get_page(self):
        response = self.url_open(self.deceased.get_obituary_url())
        self.assertEqual(response.status_code, 200)
        return response.text

    def test_hours_in_local_time(self):
        page = self._get_page()
        self.assertIn('Jeudi 3 décembre · 14 h à 21 h', page)
        self.assertIn('datetime="2099-12-03T14:00-05:00"', page)

    def test_default_time_zone(self):
        self.env.ref('base.default_website').company_id.partner_id.tz = False
        self.assertIn('Jeudi 3 décembre · 14 h à 21 h', self._get_page())

    def test_map_link_is_url_encoded(self):
        self.assertIn('12+rue+Principale+%26+fils', self._get_page())

    def test_internal_name_is_not_published(self):
        self.assertNotIn('Note interne', self._get_page())

    def test_location_room_and_address(self):
        room = self.env['ofunero.room'].create({'name': 'Sous-sol', 'location_id': self.church.id})
        self.booking.room_id = room
        page = self._get_page()
        self.assertIn('Sous-sol', page)
        self.assertIn('12 rue Principale &amp; fils, Montréal', page)

    def test_unchecked_booking_is_hidden(self):
        self.booking.show_on_obituary = False
        page = self._get_page()
        self.assertNotIn('Jeudi 3 décembre', page)
        self.assertIn('Les dates des rassemblements seront annoncées prochainement.', page)

    def test_cancelled_booking_is_hidden(self):
        self.booking.action_cancel()
        self.assertNotIn('Jeudi 3 décembre', self._get_page())
