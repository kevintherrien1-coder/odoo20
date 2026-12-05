from odoo import fields, models


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    case_id = fields.Many2one(
        'ofunero.funeral.case', string='Dossier funéraire', index='btree_not_null', copy=False)
    case_deceased_name = fields.Char(related='case_id.deceased_name', string='Défunt(e)')
