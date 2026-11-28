import re
import unicodedata

from odoo import api, fields, models
from odoo.exceptions import ValidationError
from odoo.tools import is_html_empty


class ResPartner(models.Model):
    _inherit = 'res.partner'

    is_deceased = fields.Boolean(
        string='Défunt',
        help="Cochez cette case si ce contact correspond à une personne décédée.",
    )
    heading_label = fields.Char(
        string="Titre de l'avis",
        translate=True,
        help="Texte affiché au-dessus du nom sur la page d'avis de décès. "
             "Vide : « En souvenir de ».",
    )
    birth_date = fields.Date(string='Date de naissance')
    death_date = fields.Date(string='Date de décès')
    birth_place = fields.Char(string='Lieu de naissance')
    death_place = fields.Char(string='Lieu de décès')
    obituary_html = fields.Html(
        string='Avis de décès',
        translate=True,
        sanitize=True,
        help="Texte de l'avis de décès publié sur le site.",
    )
    has_obituary = fields.Boolean(
        string='A un avis de décès',
        compute='_compute_has_obituary',
        store=True,
    )
    obituary_published = fields.Boolean(
        string='Avis publié',
        default=False,
        help="Si coché, l'avis de décès est visible publiquement sur le site.",
    )

    @api.depends('obituary_html')
    def _compute_has_obituary(self):
        for partner in self:
            partner.has_obituary = not is_html_empty(partner.obituary_html)

    @api.constrains('birth_date', 'death_date')
    def _check_death_after_birth(self):
        for partner in self:
            if partner.birth_date and partner.death_date and partner.death_date < partner.birth_date:
                raise ValidationError(self.env._("La date de décès ne peut pas précéder la date de naissance."))

    @staticmethod
    def _slugify(text):
        text = unicodedata.normalize('NFKD', text or '')
        text = text.encode('ascii', 'ignore').decode('ascii')
        return re.sub(r'[^a-zA-Z0-9]+', '-', text).strip('-').lower()

    def get_obituary_url(self):
        self.ensure_one()
        slug = self._slugify(self.name) or 'contact'
        return '/avis-de-deces/%s-%d' % (slug, self.id)

    def action_open_obituary(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_url',
            'url': self.get_obituary_url(),
            'target': 'self',
        }
