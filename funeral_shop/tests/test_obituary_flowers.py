from datetime import timedelta

from odoo import Command, fields
from odoo.tests import HttpCase, tagged
from odoo.addons.funeral_deceased.tests.common import create_funeral_case


@tagged('post_install', '-at_install')
class TestObituaryFlowers(HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Partner = cls.env['res.partner']
        cls.deceased = create_funeral_case(Partner.env, 'Jeanne Tremblay', **{
            'obituary_published': True,
        })
        cls.location = Partner.create({'name': 'Salon funéraire ABC', 'is_funeral_location': True})
        cls.florist, other = Partner.create([{'name': 'Fleuriste'}, {'name': 'Autre fleuriste'}])
        cls.product, cls.other_product = cls.env['product.template'].create([{
            'name': name,
            'list_price': 50,
            'sale_ok': True,
            'is_funeral_flower': True,
            'type': 'consu',
            'is_published': True,
            'seller_ids': [Command.create({'partner_id': supplier.id})],
        } for name, supplier in (('Bouquet desservi', cls.florist), ('Bouquet ailleurs', other))])
        cls.service = cls.env['ofunero.delivery.service'].create({
            'location_id': cls.location.id,
            'supplier_id': cls.florist.id,
            'notice_hours': 24,
        })
        cls.booking = cls.env['ofunero.room.booking'].create({
            'name': 'Cérémonie',
            'case_id': cls.deceased.id,
            'event_type': 'funeral',
            'location_id': cls.location.id,
            'date_start': fields.Datetime.now() + timedelta(days=3),
        })

    def _flowers_url(self):
        return '%s/fleurs/%d' % (self.deceased.get_obituary_url(), self.booking.id)

    def _assert_offered(self, offered):
        page = self.url_open(self.deceased.get_obituary_url())
        self.assertEqual(page.status_code, 200)
        self.assertEqual(self._flowers_url() in page.text, offered)
        flowers = self.url_open(self._flowers_url(), allow_redirects=False)
        self.assertEqual(flowers.status_code == 200, offered)

    def test_button_and_page(self):
        self._assert_offered(True)
        page = self.url_open(self._flowers_url()).text
        self.assertIn('Bouquet desservi', page)
        self.assertNotIn('Bouquet ailleurs', page)

    def test_location_without_supplier(self):
        self.service.active = False
        self._assert_offered(False)

    def test_notice_not_respected(self):
        self.service.notice_hours = 96
        self._assert_offered(False)

    def test_supplier_without_published_product(self):
        self.product.is_published = False
        self._assert_offered(False)

    def test_past_gathering(self):
        self.service.notice_hours = 0
        self.booking.date_start = fields.Datetime.now() - timedelta(hours=1)
        self._assert_offered(False)

    def test_booking_of_another_obituary(self):
        other = create_funeral_case(self.env['res.partner'].env, 'Paul Gagnon', **{
            'obituary_published': True,
        })
        url = '%s/fleurs/%d' % (other.get_obituary_url(), self.booking.id)
        self.assertNotEqual(self.url_open(url, allow_redirects=False).status_code, 200)
