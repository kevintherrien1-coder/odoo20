import re
import unicodedata

from odoo import api, fields, models
from odoo.exceptions import ValidationError

# Language of the contacts, hence of the emails and documents sent to them.
OFUNERO_LANG = 'fr_CA'


class ResPartner(models.Model):
    _inherit = 'res.partner'

    # Not copied: a duplicate keeps the "(copy)" name that the ORM gives it.
    first_name = fields.Char(string='Prénom(s)', copy=False)
    last_name = fields.Char(string='Nom de famille', copy=False)
    usual_name = fields.Char(
        string='Nom usuel',
        help="Surnom ou prénom usuel, affiché entre parenthèses dans l'avis : Paul (Ti-Paul) Tremblay.",
    )
    birth_name = fields.Char(string='Nom à la naissance')
    birth_date = fields.Date(string='Date de naissance')
    birth_place = fields.Char(string='Lieu de naissance')
    death_date = fields.Date(string='Date du décès')
    death_place = fields.Char(string='Lieu du décès')
    is_deceased = fields.Boolean(string='Décédé(e)', compute='_compute_is_deceased', store=True)
    funeral_case_ids = fields.One2many('ofunero.funeral.case', 'partner_id', string='Dossier funéraire')

    @api.model
    def _ofunero_set_default_lang(self):
        """Make French the language of every new contact.

        A new contact takes the ``ir.default`` language of the database (the one
        chosen when it was created, often en_US), even when the user who creates
        it works in French. Invoices sent to such a contact went out in English.
        An explicit ``lang`` given at creation still wins. Nothing changes while
        fr_CA is not active.
        """
        if OFUNERO_LANG not in dict(self.env['res.lang'].get_installed()):
            return False
        self.env['ir.default'].set('res.partner', 'lang', OFUNERO_LANG)
        return True

    @api.depends('death_date')
    def _compute_is_deceased(self):
        for partner in self:
            partner.is_deceased = bool(partner.death_date)

    @api.constrains('birth_date', 'death_date')
    def _check_death_after_birth(self):
        for partner in self:
            if partner.birth_date and partner.death_date and partner.death_date < partner.birth_date:
                raise ValidationError(self.env._("La date de décès ne peut pas précéder la date de naissance."))

    @api.onchange('first_name', 'last_name')
    def _onchange_name_parts(self):
        self.name = self._compose_name(self.first_name, self.last_name, self.name)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('first_name') or vals.get('last_name'):
                vals['name'] = self._compose_name(
                    vals.get('first_name'), vals.get('last_name'), vals.get('name'))
        partners = super().create(vals_list)
        partners.filtered('death_date')._blacklist_deceased()
        return partners

    def write(self, vals):
        res = super().write(vals)
        if 'first_name' in vals or 'last_name' in vals:
            for partner in self:
                name = self._compose_name(partner.first_name, partner.last_name, partner.name)
                if partner.name != name:
                    partner.name = name
        if vals.get('death_date') or ('email' in vals and any(self.mapped('death_date'))):
            self.filtered('death_date')._blacklist_deceased()
        return res

    def _blacklist_deceased(self):
        """Keep deceased persons out of mailing lists and email campaigns."""
        # sudo: any employee entering a death date may not manage the blacklist.
        Blacklist = self.env['mail.blacklist'].sudo()
        for partner in self.filtered('email_normalized'):
            Blacklist._add(partner.email_normalized, message=self.env._("Personne décédée."))

    @api.model
    def _compose_name(self, first_name, last_name, current_name):
        """Return the name of a contact having these name parts.

        A single part never replaces an existing name: filling only the first
        name of "Jeanne Tremblay" must not drop the last name.
        """
        parts = [part.strip() for part in (first_name, last_name) if part and part.strip()]
        if len(parts) == 2 or (parts and not current_name):
            return ' '.join(parts)
        return current_name

    def _get_obituary_name(self):
        """Return the name as an obituary writes it: Paul (Ti-Paul) Tremblay."""
        self.ensure_one()
        if self.usual_name and (self.first_name or self.last_name):
            return ' '.join(filter(None, [self.first_name, '(%s)' % self.usual_name, self.last_name]))
        return self.name or ''

    @staticmethod
    def _slugify(text):
        text = unicodedata.normalize('NFKD', text or '')
        text = text.encode('ascii', 'ignore').decode('ascii')
        return re.sub(r'[^a-zA-Z0-9]+', '-', text).strip('-').lower()

    def action_open_funeral_case(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._("Dossier funéraire"),
            'res_model': 'ofunero.funeral.case',
            'res_id': self.funeral_case_ids[:1].id,
            'view_mode': 'form',
        }
