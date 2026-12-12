from odoo import api, fields, models


class OfuneroFuneralCase(models.Model):
    _inherit = 'ofunero.funeral.case'

    obituary_published_date = fields.Datetime(
        string='Avis publié le', readonly=True, copy=False, index='btree_not_null',
        help="Première publication de l'avis. Seul un avis publié depuis l'installation de "
             "l'infolettre part dans l'infolettre des avis de décès.")
    obituary_mailing_id = fields.Many2one(
        'mailing.mailing', string='Infolettre', readonly=True, copy=False, index='btree_not_null',
        ondelete='set null', help="Infolettre des avis de décès qui a annoncé cet avis.")

    @api.model_create_multi
    def create(self, vals_list):
        cases = super().create(vals_list)
        cases._stamp_obituary_published_date()
        return cases

    def write(self, vals):
        res = super().write(vals)
        if vals.get('obituary_published'):
            self._stamp_obituary_published_date()
        return res

    def _stamp_obituary_published_date(self):
        # Unpublished then published again: the first date is kept, the
        # obituary is announced once.
        self.filtered(lambda c: c.obituary_published and not c.obituary_published_date).write({
            'obituary_published_date': fields.Datetime.now(),
        })
