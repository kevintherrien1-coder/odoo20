from odoo import fields, models


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    is_funeral_fee = fields.Boolean(string='Frais de livraison de fleurs', copy=False)

    def _compute_price_unit(self):
        # The fee comes from the delivery service: a price recomputation (new
        # address, pricelist) must not replace it by the price of the product.
        super(SaleOrderLine, self.filtered(lambda line: not line.is_funeral_fee))._compute_price_unit()
