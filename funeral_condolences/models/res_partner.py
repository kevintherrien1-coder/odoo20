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
        for partner in self:
            partner.condolence_count = len(partner.condolence_ids)
