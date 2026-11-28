from odoo import api, models


class ProductSupplierinfo(models.Model):
    _inherit = 'product.supplierinfo'

    @api.constrains('partner_id', 'product_tmpl_id')
    def _check_funeral_flower_supplier(self):
        # Also covers vendor lines created outside the product form.
        self.product_tmpl_id._check_funeral_flower_supplier()
