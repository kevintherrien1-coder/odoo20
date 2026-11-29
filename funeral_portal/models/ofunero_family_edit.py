"""What the family manager may edit from the portal.

``self`` is always the manager's own membership, as returned by
_get_portal_member (sudo-ed). Only the fields listed here are ever written.
"""

from datetime import date

from odoo import api, fields, models
from odoo.exceptions import UserError

from .ofunero_family_member import NAME_FORBIDDEN_PARTS, NAME_MAX_LENGTH

NAME_FIELDS = ('first_name', 'last_name', 'birth_name')
DATE_FIELDS = ('birth_date', 'death_date')
PLACE_FIELDS = ('birth_place', 'death_place')
# Once the obituary is published, these only change on request.
LOCKED_DECEASED_FIELDS = NAME_FIELDS + DATE_FIELDS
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
    def _parse_person_values(self, post, allowed):
        """Return the checked values of the ``allowed`` fields present in ``post``."""
        return {
            name: self._parse_family_date(post[name]) if name in DATE_FIELDS
            else self._parse_family_text(name, post[name])
            for name in allowed if name in post
        }

    @api.model
    def _get_changes(self, record, values):
        """Keep the values that differ from those of ``record``."""
        return {name: value for name, value in values.items() if (record[name] or False) != value}

    @api.model
    def _check_name_parts(self, partner, values):
        """First and last names go together, and are never emptied."""
        if 'first_name' not in values and 'last_name' not in values:
            return
        first_name = values.get('first_name', partner.first_name)
        last_name = values.get('last_name', partner.last_name)
        if first_name and last_name:
            return
        if first_name or last_name or partner.first_name or partner.last_name:
            raise UserError(self.env._("Indiquez le prénom et le nom ensemble."))
        # A contact without name parts, left as it is.
        values.pop('first_name', None)
        values.pop('last_name', None)

    def _describe_changes(self, record, changes):
        """Return "label: old -> new" for each change, before it is written."""
        def display(name, value):
            if not value:
                return self.env._("(vide)")
            field = record._fields[name]
            if field.type == 'selection':
                return dict(field._description_selection(self.env))[value]
            return str(value)

        return ' ; '.join(
            '%s : %s -> %s' % (
                record._fields[name]._description_string(self.env),
                display(name, record[name]),
                display(name, value),
            )
            for name, value in changes.items()
        )

    # The deceased

    def _manager_update_deceased(self, post):
        """Save the details of the deceased; return whether anything changed."""
        self._check_manager()
        deceased = self.deceased_id
        allowed = PLACE_FIELDS
        if not deceased.obituary_published:
            allowed += LOCKED_DECEASED_FIELDS
        values = self._parse_person_values(post, allowed)
        self._check_name_parts(deceased, values)
        changes = self._get_changes(deceased, values)
        if not changes:
            return False
        description = self._describe_changes(deceased, changes)
        deceased.write(changes)
        self._log_family_change(self.env._(
            "Portail famille : %(manager)s a modifié les renseignements. %(changes)s",
            manager=self.partner_id.name, changes=description,
        ))
        return True

    def _manager_request_correction(self, text):
        self._check_manager()
        text = (text or '').strip()
        if not 0 < len(text) <= CORRECTION_MAX_LENGTH:
            raise UserError(self.env._("Décrivez la correction en %s caractères au maximum.", CORRECTION_MAX_LENGTH))
        summary = self.env._("Portail famille : correction demandée")
        pending = self.deceased_id.activity_ids.filtered(lambda activity: activity.summary == summary)
        if len(pending) >= MAX_OPEN_CORRECTIONS:
            raise UserError(self.env._("Plusieurs demandes sont déjà en attente. Communiquez avec le salon."))
        self._ask_funeral_home(summary, self.env._(
            "%(manager)s demande : %(text)s", manager=self.partner_id.name, text=text))
