from odoo import api, fields, models


class OfuneroFuneralCase(models.Model):
    _inherit = 'ofunero.funeral.case'

    condolence_ids = fields.One2many(
        'ofunero.condolence',
        'case_id',
        string='Messages de sympathie',
    )
    condolence_count = fields.Integer(
        string='Nombre de messages',
        compute='_compute_condolence_count',
    )

    @api.depends('condolence_ids')
    def _compute_condolence_count(self):
        count_per_case = dict(self.env['ofunero.condolence']._read_group(
            domain=[('case_id', 'in', self.ids)],
            groupby=['case_id'],
            aggregates=['__count'],
        ))
        for case in self:
            case.condolence_count = count_per_case.get(case, 0)
