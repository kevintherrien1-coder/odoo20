from odoo import fields, models


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    staff_need_ids = fields.One2many(
        'ofunero.staff.need', 'product_tmpl_id', string='Postes requis', copy=True,
        help="Postes à combler (employés par rôle, véhicules) quand l'opération de cet item est réservée.")
