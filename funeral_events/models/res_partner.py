from odoo import api, fields, models


class ResPartner(models.Model):
    _inherit = 'res.partner'

    event_ids = fields.One2many(
        'ofunero.service.event',
        'deceased_id',
        string='Événements funéraires',
    )
    event_count = fields.Integer(
        string="Nombre d'événements",
        compute='_compute_event_count',
    )

    @api.depends('event_ids')
    def _compute_event_count(self):
        count_per_partner = dict(self.env['ofunero.service.event']._read_group(
            domain=[('deceased_id', 'in', self.ids)],
            groupby=['deceased_id'],
            aggregates=['__count'],
        ))
        for partner in self:
            partner.event_count = count_per_partner.get(partner, 0)
