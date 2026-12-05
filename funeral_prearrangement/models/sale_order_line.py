from odoo import fields, models


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    funeral_item_type = fields.Selection(
        related='product_id.product_tmpl_id.funeral_item_type', store=True)
