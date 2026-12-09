from odoo import models


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    def _action_launch_stock_rule(self, *, previous_product_uom_qty=False):
        # A pre-arrangement is signed years before the death: no delivery and no
        # purchase until the case is converted to an at-need case.
        lines = self.filtered(lambda line: line.order_id.case_id.case_type != 'prearrangement')
        return super(SaleOrderLine, lines)._action_launch_stock_rule(
            previous_product_uom_qty=previous_product_uom_qty)
