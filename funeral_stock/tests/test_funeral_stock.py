from odoo.fields import Command
from odoo.tests import tagged

from odoo.addons.funeral_prearrangement.tests.common import PrearrangementCommon


@tagged('post_install', '-at_install')
class TestFuneralStock(PrearrangementCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # As after the install of funeral_stock (post_init_hook), whatever the test database.
        mto_route = cls.env.ref('stock.route_warehouse0_mto')
        mto_route.active = True
        cls.vendor = cls.env['res.partner'].create({'name': 'Fournisseur funéraire'})
        cls.urn = cls.env['product.product'].create({
            'name': 'Urne en stock', 'type': 'consu', 'funeral_item_type': 'good', 'list_price': 400})
        # Made to measure: bought from the vendor for each contract.
        cls.engraved_urn = cls.env['product.product'].create({
            'name': 'Urne gravée', 'type': 'consu', 'funeral_item_type': 'good', 'list_price': 600,
            'route_ids': [Command.set(mto_route.ids)],
            'seller_ids': [Command.create({'partner_id': cls.vendor.id, 'price': 250})],
        })

    def _order(self, case_type, name='Gilles Défunt'):
        partner = self.env['res.partner'].create({'name': name})
        case = self.env['ofunero.funeral.case'].create({'partner_id': partner.id, 'case_type': case_type})
        return self.env['sale.order'].create({
            'partner_id': partner.id,
            'case_id': case.id,
            'order_line': [Command.create({'product_id': self.service.id}),
                           Command.create({'product_id': self.urn.id}),
                           Command.create({'product_id': self.engraved_urn.id})],
        })

    def _purchases(self):
        return self.env['purchase.order'].search([('partner_id', '=', self.vendor.id)])

    def test_at_need_contract_delivers_and_buys_for_the_case(self):
        order = self._order('at_need')
        order.action_confirm()
        self.assertEqual(order.picking_ids.move_ids.product_id, self.urn | self.engraved_urn)
        purchase = self._purchases()
        self.assertEqual(len(purchase), 1)
        self.assertEqual(purchase.state, 'draft')
        self.assertEqual(purchase.order_line.product_id, self.engraved_urn)
        self.assertEqual(purchase.case_id, order.case_id)
        self.assertEqual(order.case_id.purchase_order_ids, purchase)

    def test_one_request_per_case(self):
        self.vendor.group_rfq = 'all'  # would merge every draft request without the case
        first, second = self._order('at_need'), self._order('at_need', 'Rita Défunte')
        (first | second).action_confirm()
        purchases = self._purchases()
        self.assertEqual(len(purchases), 2)
        self.assertEqual(purchases.case_id, first.case_id | second.case_id)

    def test_purchase_without_case_stays_apart(self):
        unrelated = self.env['purchase.order'].create({
            'partner_id': self.vendor.id,
            'picking_type_id': self.env.ref('stock.warehouse0').in_type_id.id,
        })
        self.vendor.group_rfq = 'all'
        order = self._order('at_need')
        order.action_confirm()
        self.assertFalse(unrelated.order_line)
        self.assertEqual(len(self._purchases()), 2)

    def test_prearrangement_waits_for_the_death(self):
        order = self._order('prearrangement')
        order.action_confirm()
        self.assertEqual(order.state, 'sale')
        self.assertFalse(order.picking_ids)
        self.assertFalse(self._purchases())

        order.case_id.action_convert_to_at_need()
        self.assertEqual(order.picking_ids.move_ids.product_id, self.urn | self.engraved_urn)
        self.assertEqual(self._purchases().case_id, order.case_id)

        # Launching again (a second conversion path, a reload) never doubles anything.
        order.order_line._action_launch_stock_rule()
        self.assertEqual(len(order.picking_ids.move_ids), 2)
        self.assertEqual(len(self._purchases().order_line), 1)
        self.assertEqual(self._purchases().order_line.product_qty, 1)

    def test_prearrangement_quantity_change_waits_too(self):
        order = self._order('prearrangement')
        order.action_confirm()
        order.order_line.filtered(lambda line: line.product_id == self.urn).product_uom_qty = 2
        self.assertFalse(order.picking_ids)
