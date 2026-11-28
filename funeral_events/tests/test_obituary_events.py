from odoo.exceptions import ValidationError
from odoo.tests import HttpCase, tagged


@tagged('post_install', '-at_install')
class TestObituaryEvents(HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.deceased = cls.env['res.partner'].create({
            'name': 'Jeanne Tremblay',
            'is_deceased': True,
            'obituary_published': True,
        })
        # Stored in UTC: 19:00 to 02:00 UTC is 14 h to 21 h in Montreal (EST).
        cls.event = cls.env['ofunero.service.event'].create({
            'name': 'Exposition au salon',
            'deceased_id': cls.deceased.id,
            'event_type': 'visitation',
            'date_start': '2026-12-03 19:00:00',
            'date_end': '2026-12-04 02:00:00',
            'location': 'Salon Aurore, 12 rue Principale & fils',
            'state': 'confirmed',
        })
        cls.env.ref('base.default_website').company_id.partner_id.tz = 'America/Toronto'

    def test_event_hours_in_local_time(self):
        response = self.url_open(self.deceased.get_obituary_url())
        self.assertEqual(response.status_code, 200)
        self.assertIn('Jeudi 3 décembre · 14 h à 21 h', response.text)
        self.assertIn('datetime="2026-12-03T14:00-05:00"', response.text)

    def test_default_time_zone(self):
        self.env.ref('base.default_website').company_id.partner_id.tz = False
        response = self.url_open(self.deceased.get_obituary_url())
        self.assertIn('Jeudi 3 décembre · 14 h à 21 h', response.text)

    def test_map_link_is_url_encoded(self):
        response = self.url_open(self.deceased.get_obituary_url())
        self.assertIn('query=Salon+Aurore%2C+12+rue+Principale+%26+fils', response.text)

    def test_unconfirmed_event_is_hidden(self):
        self.event.state = 'draft'
        response = self.url_open(self.deceased.get_obituary_url())
        self.assertNotIn('Jeudi 3 décembre', response.text)
        self.assertIn('Les dates des rassemblements seront annoncées prochainement.', response.text)

    def test_new_event_is_draft(self):
        event = self.env['ofunero.service.event'].create({
            'name': 'Messe',
            'deceased_id': self.deceased.id,
            'event_type': 'funeral',
            'date_start': '2026-12-04 16:00:00',
            'location': 'Église Saint-Michel',
        })
        self.assertEqual(event.state, 'draft')
        event.action_confirm()
        self.assertEqual(event.state, 'confirmed')
        response = self.url_open(self.deceased.get_obituary_url())
        self.assertIn('Cérémonie', response.text)

    def test_event_count(self):
        self.assertEqual(self.deceased.event_count, 1)

    def test_end_before_start_is_rejected(self):
        with self.assertRaises(ValidationError):
            self.event.date_end = '2026-12-03 18:00:00'
