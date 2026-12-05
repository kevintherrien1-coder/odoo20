"""Checks of what the family types on the portal, and the corrections it asks.

``self`` is always the manager's own membership, as returned by
_get_portal_member (sudo-ed). The family does not edit the details of the
deceased: it tells the funeral home what to correct.
"""

from datetime import date

from odoo import api, fields, models
from odoo.exceptions import UserError

from .ofunero_family_member import NAME_FORBIDDEN_PARTS, NAME_MAX_LENGTH

NAME_FIELDS = ('first_name', 'last_name', 'birth_name')
OLDEST_DATE = date(1850, 1, 1)
PLACE_MAX_LENGTH = 128
CORRECTION_MAX_LENGTH = 1000
MAX_OPEN_CORRECTIONS = 5


class OfuneroFamilyMember(models.Model):
    _inherit = 'ofunero.family.member'

    # Validation

    @api.model
    def _parse_family_date(self, value):
        value = (value or '').strip()
        if not value:
            return False
        try:
            parsed = date.fromisoformat(value)
        except ValueError:
            raise UserError(self.env._("Date invalide."))
        if not OLDEST_DATE <= parsed <= fields.Date.context_today(self):
            raise UserError(self.env._("La date doit se situer entre 1850 et aujourd'hui."))
        return parsed

    @api.model
    def _parse_family_text(self, name, value):
        value = ' '.join((value or '').split())
        max_length = NAME_MAX_LENGTH if name in NAME_FIELDS else PLACE_MAX_LENGTH
        if len(value) > max_length:
            raise UserError(self.env._("Un des champs est trop long."))
        if name in NAME_FIELDS and any(part in value.lower() for part in NAME_FORBIDDEN_PARTS):
            raise UserError(self.env._("Le prénom ou le nom contient des caractères non permis."))
        return value or False

    @api.model
    def _get_changes(self, record, values):
        """Keep the values that differ from those of ``record``."""
        return {name: value for name, value in values.items() if (record[name] or False) != value}

    # The deceased

    def _manager_request_correction(self, text):
        self._check_manager()
        text = (text or '').strip()
        if not 0 < len(text) <= CORRECTION_MAX_LENGTH:
            raise UserError(self.env._("Décrivez la correction en %s caractères au maximum.", CORRECTION_MAX_LENGTH))
        summary = self.env._("Portail famille : correction demandée")
        pending = self.case_id.activity_ids.filtered(lambda activity: activity.summary == summary)
        if len(pending) >= MAX_OPEN_CORRECTIONS:
            raise UserError(self.env._("Plusieurs demandes sont déjà en attente. Communiquez avec le salon."))
        self._ask_funeral_home(summary, self.env._(
            "%(manager)s demande : %(text)s", manager=self.partner_id.name, text=text))
