from odoo import api, fields, models


class ResPartner(models.Model):
    _inherit = 'res.partner'

    condolence_ids = fields.One2many(
        'ofunero.condolence',
        'deceased_id',
        string='Messages de sympathie',
    )
    condolence_count = fields.Integer(
        string='Nombre de messages',
        compute='_compute_condolence_count',
    )

    @api.depends('condolence_ids')
    def _compute_condolence_count(self):
        count_per_partner = dict(self.env['ofunero.condolence']._read_group(
            domain=[('deceased_id', 'in', self.ids)],
            groupby=['deceased_id'],
            aggregates=['__count'],
        ))
        for partner in self:
            partner.condolence_count = count_per_partner.get(partner, 0)
