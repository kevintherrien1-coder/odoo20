from odoo import api, fields, models


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    case_id = fields.Many2one(
        'ofunero.funeral.case', string='Dossier funéraire', index='btree_not_null', copy=False)
    case_deceased_name = fields.Char(related='case_id.deceased_name', string='Défunt(e)')

    @api.onchange('case_id')
    def _onchange_case_id(self):
        # The contract is signed and paid by the respondent, not the deceased.
        if self.case_id.responsible_partner_id:
            self.partner_id = self.case_id.responsible_partner_id
