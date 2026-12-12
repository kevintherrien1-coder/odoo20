from odoo import api, fields, models

from .product_template import MEETING_TRIGGERS


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    meeting_refusal_warning = fields.Char(
        string='Item refusé en rencontre', compute='_compute_meeting_refusal_warning')

    @api.depends(
        'order_line.product_id.funeral_meeting_trigger', 'case_id.embalming', 'case_id.exposition_kind',
        'case_id.ceremony_kind', 'case_id.plot_status', 'case_id.ashes_destination',
    )
    def _compute_meeting_refusal_warning(self):
        labels = dict(MEETING_TRIGGERS)
        for order in self:
            refused = order.case_id._get_meeting_refusals() if order.case_id else set()
            lines = order.order_line.filtered(
                lambda line: line.product_id.funeral_meeting_trigger in refused)
            order.meeting_refusal_warning = self.env._(
                "%(items)s ne correspond pas aux choix de la famille en rencontre (%(choices)s).",
                items=', '.join(lines.product_id.mapped('name')),
                choices=', '.join(sorted({labels[t] for t in lines.product_id.mapped('funeral_meeting_trigger')})),
            ) if lines else False
