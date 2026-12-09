from odoo.fields import Command
from odoo.tests import tagged

from odoo.addons.funeral_prearrangement.tests.common import PrearrangementCommon


@tagged('post_install', '-at_install')
class TestFuneralStock(PrearrangementCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        mto_route = cls.env.ref('stock.route_warehouse0_mto')
        mto_route.active = True
        mto_route.rule_ids.procure_method = 'make_to_order'
        buy_route = cls.env.ref('purchase_stock.route_warehouse0_buy')
        (mto_route | buy_route).product_selectable = True
        cls.vendor = cls.env['res.partner'].create({'name': 'Fournisseur de cercueils'})
        cls.urn = cls.env['product.product'].create({
            'name': 'Urne en stock', 'type': 'consu', 'funeral_item_type': 'good', 'list_price': 400})
        cls.casket = cls.env['product.product'].create({
            'name': 'Cercueil commandé', 'type': 'consu', 'funeral_item_type': 'good', 'list_price': 3000,
            'route_ids': [Command.set([mto_route.id, buy_route.id])],
            'seller_ids': [Command.create({'partner_id': cls.vendor.id, 'price': 1500})],
        })
        cls.partner = cls.env['res.partner'].create({'name': 'Gilles Défunt'})

    def _order(self, case_type):
        case = self.env['ofunero.funeral.case'].create({'partner_id': self.partner.id, 'case_type': case_type})
        return self.env['sale.order'].create({
            'partner_id': self.partner.id,
            'case_id': case.id,
            'order_line': [Command.create({'product_id': self.service.id}),
                           Command.create({'product_id': self.urn.id}),
                           Command.create({'product_id': self.casket.id})],
        })

    def _purchases(self):
        return self.env['purchase.order'].search([('partner_id', '=', self.vendor.id)])

    def test_at_need_contract_delivers_and_buys_at_once(self):
        order = self._order('at_need')
        order.action_confirm()
        self.assertTrue(order.picking_ids)
        self.assertEqual(order.picking_ids.move_ids.product_id, self.urn | self.casket)
        self.assertEqual(self._purchases().order_line.product_id, self.casket)

    def test_prearrangement_waits_for_the_death(self):
        order = self._order('prearrangement')
        order.action_confirm()
        self.assertEqual(order.state, 'sale')
        self.assertFalse(order.picking_ids)
        self.assertFalse(self._purchases())

        order.case_id.action_convert_to_at_need()
        self.assertEqual(order.picking_ids.move_ids.product_id, self.urn | self.casket)
        self.assertEqual(len(self._purchases().order_line), 1)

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
