from odoo import api, fields, models


class OfuneroCondolence(models.Model):
    _inherit = 'ofunero.condolence'

    # The date of a message is that of its writing: the family summary needs
    # the moment it became visible.
    family_published_date = fields.Datetime(string='Publié le', readonly=True, copy=False)

    @api.model_create_multi
    def create(self, vals_list):
        return super().create([self._with_publication_date(vals) for vals in vals_list])

    def write(self, vals):
        return super().write(self._with_publication_date(vals))

    @api.model
    def _with_publication_date(self, vals):
        if vals.get('state') == 'published':
            return {**vals, 'family_published_date': fields.Datetime.now()}
        return vals
