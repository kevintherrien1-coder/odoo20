from odoo import Command, api, fields, models
from odoo.exceptions import ValidationError


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    is_funeral_flower = fields.Boolean(
        string='Fleurs pour un rassemblement',
        help="Se commande à partir d'un avis de décès. Le fournisseur livre directement au lieu.",
    )

    @api.constrains('is_funeral_flower', 'seller_ids', 'type')
    def _check_funeral_flower_supplier(self):
        for product in self.filtered('is_funeral_flower'):
            if product.type != 'consu':
                raise ValidationError(self.env._("%s : des fleurs doivent être de type « Biens ».", product.name))
            if len(product.sudo().seller_ids.partner_id) != 1:
                raise ValidationError(self.env._("%s : des fleurs doivent avoir un seul fournisseur.", product.name))

    @api.model_create_multi
    def create(self, vals_list):
        products = super().create(vals_list)
        products._set_dropship_route()
        return products

    def write(self, vals):
        res = super().write(vals)
        if 'is_funeral_flower' in vals:
            self._set_dropship_route()
        return res

    def _set_dropship_route(self):
        """Flowers go straight from the supplier to the gathering."""
        flowers = self.filtered('is_funeral_flower')
        if flowers:
            route = self.env.ref('stock_dropshipping.route_drop_shipping')
            flowers.write({'route_ids': [Command.link(route.id)]})
