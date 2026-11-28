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
        for partner in self:
            partner.event_count = len(partner.event_ids)
