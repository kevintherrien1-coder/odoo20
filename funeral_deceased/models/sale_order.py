from odoo import api, fields, models


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    case_id = fields.Many2one(
        'ofunero.funeral.case', string='Dossier funéraire', index='btree_not_null', copy=False)
    case_deceased_name = fields.Char(related='case_id.deceased_name', string='Défunt(e)')

    def action_open_case(self):
        """Back to the funeral case of this contract."""
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'ofunero.funeral.case',
            'res_id': self.case_id.id,
            'views': [(False, 'form')],
            'target': 'current',
        }

    @api.onchange('case_id')
    def _onchange_case_id(self):
        # The contract is signed and paid by the respondent, not the deceased.
        if self.case_id.responsible_partner_id:
            self.partner_id = self.case_id.responsible_partner_id

    disposition_warning = fields.Char(
        string='Item hors disposition', compute='_compute_disposition_warning')

    @api.depends('order_line.product_id', 'case_id.disposition_type')
    def _compute_disposition_warning(self):
        selection = dict(self.env['ofunero.funeral.case']._fields['disposition_type']._description_selection(self.env))
        for order in self:
            disposition = order.case_id.disposition_type
            products = order.order_line.product_id.filtered(
                lambda p: disposition and p.funeral_disposition_type and p.funeral_disposition_type != disposition)
            order.disposition_warning = self.env._(
                "%(items)s ne correspond pas à la disposition du dossier (%(disposition)s).",
                items=', '.join(products.mapped('name')), disposition=selection[disposition],
            ) if products else False
