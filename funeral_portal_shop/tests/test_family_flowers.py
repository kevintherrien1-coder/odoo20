from datetime import timedelta

from odoo import Command, fields
from odoo.tests import HttpCase, tagged

from odoo.addons.funeral_portal.tests.common import FamilyCommon


@tagged('post_install', '-at_install')
class TestFamilyFlowers(FamilyCommon, HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._create_family_records()
        cls.manager, cls.manager_member = cls._create_portal_relative('manon', 'manager')
        cls.reader, cls.reader_member = cls._create_portal_relative('remi', 'contributor')
        cls.url = '/my/defunt/%d' % cls.deceased.id
        Partner = cls.env['res.partner']
        cls.location = Partner.create({'name': 'Salon des Pins', 'is_funeral_location': True})
        florist = Partner.create({'name': 'Fleuriste', 'email': 'fleuriste@example.com'})
        cls.buyer = Partner.create({'name': 'Gaston Acheteur', 'email': 'gaston@example.com'})
        cls.flower = cls.env['product.template'].create({
            'name': 'Gerbe blanche', 'type': 'consu', 'list_price': 87.43,
            'is_funeral_flower': True,
            'seller_ids': [Command.create({'partner_id': florist.id, 'price': 30})],
        }).product_variant_id

    def _order(self, sender='La famille Roy', state='sale', deceased=None, **values):
        booking = self.env['ofunero.room.booking'].create({
            'name': 'Objet interne', 'case_id': (deceased or self.deceased).id,
            'event_type': 'funeral', 'location_id': self.location.id,
            'date_start': fields.Datetime.now() + timedelta(days=3),
        })
        order = self.env['sale.order'].create({
            'partner_id': self.buyer.id,
            'funeral_booking_id': booking.id,
            'funeral_sender': sender,
            'funeral_card_message': 'Avec toute notre affection',
            'order_line': [Command.create({'product_id': self.flower.id, 'product_uom_qty': 2})],
            **values,
        })
        # Only the state matters to the portal: no purchase is needed.
        order.state = state
        return order

    def _page(self, user):
        self.authenticate(user.login, user.login + '-password')
        return self.url_open(self.url + '/fleurs').text

    def test_manager_sees_sender_card_and_flowers(self):
        self._order()
        page = self._page(self.manager)
        block = page.split('id="o_funeral_portal_flowers"')[1].split('</section>')[0]
        self.assertIn('La famille Roy', block)
        self.assertIn('Avec toute notre affection', block)
        self.assertIn('2 x Gerbe blanche', block)
        self.assertIn('Salon des Pins' if 'Salon des Pins' in block else 'Cérémonie', block)
        for secret in ('87.43', '87,43', '174', 'Gaston', 'gaston@example.com', 'Objet interne'):
            self.assertNotIn(secret, block)

    def test_buyer_is_not_named_without_sender(self):
        self._order(sender=False)
        page = self._page(self.manager)
        self.assertIn('Expéditeur non précisé', page)
        self.assertNotIn('Gaston', page)

    def test_only_paid_orders_of_this_deceased(self):
        self._order(sender='Panier abandonné', state='draft')
        self._order(sender='Commande annulée', state='cancel')
        self._order(sender='Autre défunt', deceased=self.other_deceased)
        page = self._page(self.manager)
        self.assertIn('Aucune commande de fleurs', page)
        for sender in ('Panier abandonné', 'Commande annulée', 'Autre défunt'):
            self.assertNotIn(sender, page)

    def test_only_the_manager_sees_the_flowers(self):
        self._order()
        self.authenticate(self.reader.login, self.reader.login + '-password')
        self.assertEqual(self.url_open(self.url + '/fleurs').status_code, 404)
        self.assertNotIn('/fleurs', self.url_open(self.url + '/autres').text)
        self.authenticate(self.manager.login, self.manager.login + '-password')
        self.assertIn('/fleurs', self.url_open(self.url + '/autres').text)
        self.assertFalse(self.reader_member._get_received_flowers())

    def test_card_markup_is_escaped(self):
        self._order(sender='<script>alert(1)</script>')
        self.assertNotIn('<script>alert(1)', self._page(self.manager))

    def test_summary_announces_flowers_to_the_manager_only(self):
        since = fields.Datetime.now() - timedelta(hours=1)
        self._order(date_order=fields.Datetime.now())
        news = self.manager_member._get_digest_news(since)
        self.assertIn('Nouvelles commandes de fleurs : 1', news)
        self.assertFalse(any('fleurs' in line for line in self.reader_member._get_digest_news(since)))
