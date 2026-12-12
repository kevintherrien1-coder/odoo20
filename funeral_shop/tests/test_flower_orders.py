from datetime import timedelta

from odoo import Command, fields
from odoo.exceptions import UserError, ValidationError
from odoo.tests import HttpCase, tagged

from odoo.addons.funeral_deceased.controllers.obituary import WEEKDAYS_FR
from odoo.addons.funeral_deceased.tests.common import TRACKER_MARKERS, enable_website_trackers
from odoo.addons.website_sale.tests.common import MockRequest
from odoo.addons.funeral_deceased.tests.common import create_funeral_case


@tagged('post_install', '-at_install')
class TestFlowerOrders(HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Partner = cls.env['res.partner']
        cls.website = cls.env.ref('base.default_website')
        cls.deceased = create_funeral_case(Partner.env, 'Jeanne Tremblay', **{
            'obituary_published': True,
        })
        cls.location = Partner.create({
            'name': 'Salon funéraire ABC', 'is_funeral_location': True, 'street': '12 rue Principale',
        })
        cls.florist, cls.other_florist = Partner.create([
            {'name': 'Fleuriste', 'email': 'fleuriste@example.com'},
            {'name': 'Autre fleuriste', 'email': 'autre@example.com'},
        ])
        cls.buyer = Partner.create({'name': 'Acheteur', 'email': 'acheteur@example.com'})
        cls.flower = cls._create_flower('Bouquet', cls.florist)
        cls.other_flower = cls._create_flower('Gerbe', cls.other_florist)
        cls.candle = cls.env['product.product'].create({
            'name': 'Chandelle', 'list_price': 10, 'sale_ok': True, 'is_published': True,
        })
        cls.env['ofunero.delivery.service'].create([{
            'location_id': cls.location.id,
            'supplier_id': supplier.id,
            'delivery_fee': fee,
            'notice_hours': 24,
        } for supplier, fee in ((cls.florist, 15), (cls.other_florist, 20))])
        cls.booking = cls.env['ofunero.room.booking'].create({
            'name': 'Cérémonie',
            'case_id': cls.deceased.id,
            'event_type': 'funeral',
            'location_id': cls.location.id,
            'date_start': fields.Datetime.now() + timedelta(days=3),
        })

    @classmethod
    def _create_flower(cls, name, supplier):
        return cls.env['product.template'].create({
            'name': name,
            'type': 'consu',
            'list_price': 50,
            'sale_ok': True,
            'is_published': True,
            'is_funeral_flower': True,
            'seller_ids': [Command.create({'partner_id': supplier.id, 'price': 30})],
        }).product_variant_id

    def _cart(self):
        return self.env['sale.order'].create({
            'partner_id': self.buyer.id,
            'website_id': self.website.id,
            'funeral_booking_id': self.booking.id,
            'funeral_supplier_id': self.florist.id,
            'funeral_card_message': 'Avec toute notre affection',
            'funeral_sender': 'La famille Roy',
        })

    def _add(self, cart, product):
        with MockRequest(self.env, website=self.website):
            cart._cart_add(product.id, 1)

    def _confirmed_order(self):
        cart = self._cart()
        self._add(cart, self.flower)
        cart.action_confirm()
        return cart, cart.order_line.purchase_line_ids.order_id

    def test_flower_has_one_supplier_and_is_dropshipped(self):
        route = self.env.ref('stock_dropshipping.route_drop_shipping')
        self.assertIn(route, self.flower.route_ids)
        with self.assertRaisesRegex(ValidationError, 'un seul fournisseur'):
            self.env['product.supplierinfo'].create({
                'partner_id': self.other_florist.id,
                'product_tmpl_id': self.flower.product_tmpl_id.id,
            })

    def test_cart_gets_one_delivery_fee(self):
        cart = self._cart()
        self._add(cart, self.flower)
        self._add(cart, self.flower)
        fee = cart.order_line.filtered('is_funeral_fee')
        self.assertEqual(len(fee), 1)
        self.assertEqual((fee.product_uom_qty, fee.price_unit), (1, 15))
        self.assertFalse(cart._has_deliverable_products())
        self.assertFalse(cart._get_funeral_cart_error())

    def test_price_recomputation_keeps_the_fee(self):
        cart = self._cart()
        self._add(cart, self.flower)
        cart._recompute_prices()
        self.assertEqual(cart.order_line.filtered('is_funeral_fee').price_unit, 15)

    def test_removing_the_flowers_removes_the_fee(self):
        cart = self._cart()
        self._add(cart, self.flower)
        cart._get_funeral_flower_lines().unlink()
        cart._sync_funeral_fee()
        self.assertFalse(cart.order_line)
        self.assertFalse(cart.funeral_booking_id)

    def test_cart_refuses_other_products(self):
        cart = self._cart()
        for product in (self.other_flower, self.candle):
            with self.assertRaises(UserError):
                self._add(cart, product)
        plain_cart = self.env['sale.order'].create({'partner_id': self.buyer.id, 'website_id': self.website.id})
        with self.assertRaisesRegex(UserError, "avis de décès"):
            self._add(plain_cart, self.flower)

    def test_cart_is_checked_again_before_payment(self):
        cart = self._cart()
        self._add(cart, self.flower)
        self.booking.date_start = fields.Datetime.now() + timedelta(hours=5)
        self.assertTrue(cart._get_funeral_cart_error())
        with MockRequest(self.env, website=self.website):
            self.assertFalse(cart._is_cart_ready_for_checkout())

    def test_only_immediate_payments(self):
        provider = self.env['payment.provider'].create({'name': 'Test', 'code': 'none'})
        self.assertTrue(provider._is_immediate_payment())
        provider.capture_manually = True
        self.assertFalse(provider._is_immediate_payment())

    def test_confirmation_sends_one_purchase_order(self):
        cart, purchase = self._confirmed_order()
        delivery_date = self.booking.date_start - timedelta(hours=2)
        self.assertEqual(len(purchase), 1)
        self.assertEqual(purchase.partner_id, self.florist)
        self.assertEqual(purchase.state, 'purchase')
        self.assertFalse(purchase.acknowledged)
        self.assertEqual(purchase.dest_address_id, self.location)
        self.assertEqual(cart.partner_shipping_id, self.location)
        self.assertEqual(purchase.date_planned, delivery_date)
        self.assertEqual(purchase.order_line.product_id, self.flower)
        self.assertEqual(purchase.case_id, self.deceased)
        self.assertRegex(purchase.funeral_delivery_when, r'^\w+ \d+ \w+ \d{4} à \d+ h')
        self.assertIn(purchase.funeral_delivery_when.split()[0].lower(), WEEKDAYS_FR)
        mail = self.env['mail.mail'].search([('model', '=', 'purchase.order'), ('res_id', '=', purchase.id)])
        self.assertEqual(len(mail), 1)
        for expected in ('Jeanne Tremblay', 'Salon funéraire ABC', 'Avec toute notre affection',
                         'Confirmer la commande', purchase.access_token):
            self.assertIn(expected, mail.body_html)
        self.assertFalse(cart.activity_ids)

    def test_purchase_report_shows_the_delivery_details(self):
        _cart, purchase = self._confirmed_order()
        html, _kind = self.env['ir.actions.report']._render_qweb_html(
            'purchase.action_report_purchase_order', purchase.ids)
        for expected in ('Jeanne Tremblay', 'Salon funéraire ABC', 'Livraison demandée'):
            self.assertIn(expected, html.decode())

    def test_flowers_delivered_to_our_own_company(self):
        company_partner = self.env.company.partner_id
        company_partner.is_funeral_location = True
        self.env['ofunero.delivery.service'].create({
            'location_id': company_partner.id, 'supplier_id': self.florist.id, 'delivery_fee': 15,
        })
        self.booking.location_id = company_partner
        _first, first_purchase = self._confirmed_order()
        cart, purchase = self._confirmed_order()
        self.assertEqual(purchase.state, 'purchase')
        self.assertEqual(cart.partner_shipping_id.parent_id, company_partner)
        self.assertEqual(cart.partner_shipping_id, first_purchase.dest_address_id)
        self.assertEqual(purchase.dest_address_id, cart.partner_shipping_id)
        self.assertEqual(purchase.funeral_location_id, company_partner)

    def test_two_sales_give_two_purchase_orders(self):
        _first, first_purchase = self._confirmed_order()
        _second, second_purchase = self._confirmed_order()
        self.assertNotEqual(first_purchase, second_purchase)

    def test_obituary_counts_the_paid_bouquets(self):
        def counter():
            page = self.url_open(self.deceased.get_obituary_url()).text
            return 'o_funeral_counts' in page, page
        shown, _page = counter()
        self.assertFalse(shown)
        unpaid = self._cart()
        self._add(unpaid, self.flower)
        self._confirmed_order()
        shown, page = counter()
        self.assertTrue(shown)
        self.assertIn('1 bouquet', page)
        self.assertNotIn('1 bouquets', page)
        self._confirmed_order()
        self.assertEqual(self.deceased._get_flower_order_count(), 2)
        self.assertIn('2 bouquets', counter()[1])

    def test_supplier_without_email_asks_an_employee(self):
        self.florist.email = False
        cart, purchase = self._confirmed_order()
        self.assertEqual(purchase.state, 'purchase')
        self.assertEqual(cart.activity_ids.mapped('summary'), ['Fleuriste sans courriel'])

    def test_late_order_stays_draft(self):
        cart = self._cart()
        self._add(cart, self.flower)
        self.booking.date_start = fields.Datetime.now() + timedelta(hours=1)
        cart.action_confirm()
        self.assertEqual(cart.order_line.purchase_line_ids.order_id.state, 'draft')
        self.assertTrue(cart.activity_ids)

    def test_alerts_when_not_confirmed_or_not_delivered(self):
        cart, purchase = self._confirmed_order()
        self.env['purchase.order']._cron_check_funeral_orders()
        self.assertFalse(cart.activity_ids)
        past = fields.Datetime.now() - timedelta(hours=5)
        purchase.date_approve = past
        purchase.order_line.date_planned = past
        self.env['purchase.order']._cron_check_funeral_orders()
        self.env['purchase.order']._cron_check_funeral_orders()
        self.assertEqual(sorted(cart.activity_ids.mapped('summary')), [
            "Le fleuriste n'a pas confirmé", 'Livraison de fleurs non validée',
        ])

    def test_late_delivery_alert_opens_the_delivery_and_closes_once_validated(self):
        cart, purchase = self._confirmed_order()
        past = fields.Datetime.now() - timedelta(hours=1)
        purchase.order_line.date_planned = past
        self.env['purchase.order']._cron_check_funeral_orders()
        alert = cart.activity_ids.filtered(lambda a: a.summary == 'Livraison de fleurs non validée')
        delivery = purchase.picking_ids
        self.assertTrue(delivery.is_dropship)
        action = alert.action_open_document()
        self.assertEqual((action['res_model'], action['res_id']), ('stock.picking', delivery.id))
        delivery.move_ids.quantity = 1
        delivery.button_validate()
        self.assertEqual(delivery.state, 'done')
        # The florist's own confirmation alert is another matter: it stays.
        self.assertEqual(cart.activity_ids.mapped('summary'), ["Le fleuriste n'a pas confirmé"])

    def test_alert_when_a_paid_sale_stays_unconfirmed(self):
        cart = self._cart()
        self._add(cart, self.flower)
        provider = self.env['payment.provider'].create({'name': 'Test', 'code': 'none'})
        method = self.env['payment.method'].with_context(active_test=False).search([], limit=1)
        self.env['payment.transaction'].create({
            'provider_id': provider.id,
            'payment_method_id': method.id,
            'amount': cart.amount_total,
            'currency_id': cart.currency_id.id,
            'partner_id': self.buyer.id,
            'sale_order_ids': [Command.set(cart.ids)],
            'state': 'done',
            'last_state_change': fields.Datetime.now() - timedelta(hours=1),
        })
        self.env['purchase.order']._cron_check_funeral_orders()
        self.assertEqual(cart.activity_ids.mapped('summary'), ['Fleurs payées, commande non confirmée'])

    def test_changed_gathering_asks_an_employee(self):
        cart, _purchase = self._confirmed_order()
        self.booking.name = 'Nouveau titre'
        self.assertFalse(cart.activity_ids)
        self.booking.action_cancel()
        self.assertEqual(cart.activity_ids.mapped('summary'), ['Rassemblement modifié : aviser le fleuriste'])
        with self.assertRaises(UserError):
            self.booking.unlink()

    def test_supplier_page_loads_no_third_party_code(self):
        _cart, purchase = self._confirmed_order()
        enable_website_trackers(self.env)
        page = self.url_open('/fleuriste/commande/%d?access_token=%s' % (purchase.id, purchase.access_token))
        self.assertEqual(page.status_code, 200)
        self.assertEqual(page.headers['Referrer-Policy'], 'no-referrer')
        self.assertEqual(page.headers['Cache-Control'], 'no-store')
        for marker in TRACKER_MARKERS:
            self.assertNotIn(marker, page.text)

    def test_supplier_confirms_with_the_button_only(self):
        _cart, purchase = self._confirmed_order()
        url = '/fleuriste/commande/%d' % purchase.id
        token = purchase.access_token
        self.authenticate(None, None)
        self.assertEqual(self.url_open('%s?access_token=wrong' % url).status_code, 404)
        self.assertEqual(self.url_open(url).status_code, 404)
        page = self.url_open('%s?access_token=%s' % (url, token))
        self.assertEqual(page.status_code, 200)
        self.assertIn('Jeanne Tremblay', page.text)
        self.assertFalse(purchase.acknowledged, "Opening the link must not confirm")
        data = {'csrf_token': self.csrf_token(), 'access_token': 'wrong'}
        self.assertEqual(self.url_open('%s/confirmer' % url, data=data).status_code, 404)
        data['access_token'] = token
        self.assertEqual(self.url_open('%s/confirmer' % url, data=data).status_code, 200)
        self.assertTrue(purchase.acknowledged)

    def test_add_to_cart_from_the_flower_page(self):
        self.authenticate(None, None)
        url = '%s/fleurs/%d/panier' % (self.deceased.get_obituary_url(), self.booking.id)
        data = {
            'csrf_token': self.csrf_token(),
            'product_id': self.flower.id,
            'card_message': 'Nos pensées',
            'sender': 'Les voisins',
        }
        response = self.url_open(url, data=data, allow_redirects=False)
        self.assertEqual(response.status_code, 303)
        self.assertIn('/shop/cart', response.headers['Location'])
        cart = self.env['sale.order'].search([('funeral_booking_id', '=', self.booking.id)])
        self.assertEqual(cart.funeral_sender, 'Les voisins')
        self.assertEqual(cart._get_funeral_flower_lines().product_id, self.flower)
        self.assertEqual(cart.order_line.filtered('is_funeral_fee').price_unit, 15)
        # Another florist: the visitor is asked before the cart is emptied.
        data['product_id'] = self.other_flower.id
        self.assertEqual(self.url_open(url, data=data, allow_redirects=False).status_code, 200)
        self.assertEqual(cart._get_funeral_flower_lines().product_id, self.flower)
        data['replace'] = '1'
        self.url_open(url, data=data, allow_redirects=False)
        self.assertEqual(cart._get_funeral_flower_lines().product_id, self.other_flower)
        self.assertEqual(cart.order_line.filtered('is_funeral_fee').price_unit, 20)
