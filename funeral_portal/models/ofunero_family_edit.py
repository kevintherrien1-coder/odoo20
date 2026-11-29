"""What the family manager may edit from the portal.

``self`` is always the manager's own membership, as returned by
_get_portal_member (sudo-ed). Only the fields listed here are ever written.
"""

from datetime import date

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools import email_normalize

from .ofunero_family_member import (
    EMAIL_MAX_LENGTH,
    MANAGER_ROLES,
    MAX_FAMILY_MEMBERS,
    NAME_FORBIDDEN_PARTS,
    NAME_MAX_LENGTH,
)

NAME_FIELDS = ('first_name', 'last_name', 'birth_name')
DATE_FIELDS = ('birth_date', 'death_date')
PLACE_FIELDS = ('birth_place', 'death_place')
# Once the obituary is published, these only change on request.
LOCKED_DECEASED_FIELDS = NAME_FIELDS + DATE_FIELDS
RELATIVE_FIELDS = NAME_FIELDS + DATE_FIELDS
OLDEST_DATE = date(1850, 1, 1)
PLACE_MAX_LENGTH = 128
CORRECTION_MAX_LENGTH = 1000
MAX_OPEN_CORRECTIONS = 5


class OfuneroFamilyMember(models.Model):
    _inherit = 'ofunero.family.member'

    is_family_editable = fields.Boolean(
        string='Fiche modifiable par la famille',
        compute='_compute_is_family_editable',
        store=True,
        readonly=False,
        precompute=True,
        help="Le responsable de la famille peut modifier le nom, les dates et le lien de ce "
             "proche. Sans effet si le contact a un compte, sert à plusieurs défunts ou est "
             "responsable.",
    )

    @api.depends('partner_id')
    def _compute_is_family_editable(self):
        # sudo: only whether the contact has an account is read. Proposed off
        # for such a contact: its identity belongs to its owner.
        for member in self:
            member.is_family_editable = not member.sudo().partner_id.with_context(active_test=False).user_ids

    def _is_relative_editable(self):
        """Tell whether the family manager may change this relative's contact."""
        self.ensure_one()
        member = self.sudo()
        partner = member.partner_id
        return bool(
            member.is_family_editable
            and member.portal_role != 'manager'
            and not partner.with_context(active_test=False).user_ids
            and not partner.is_company
            and not partner.is_deceased
            and not partner.parent_id
            # A contact shared by two families belongs to neither.
            and member.search_count([('partner_id', '=', partner.id)], limit=2) == 1
        )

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

    # The relatives

    def _manager_add_relative(self, post):
        """Add a new relative, and invite them when given a role.

        Return False when the email cannot be used: the funeral home is then
        asked to follow up. Existing contacts are never searched nor linked.
        """
        self._check_manager()
        values = self._parse_person_values(post, RELATIVE_FIELDS)
        if not values.get('first_name') or not values.get('last_name'):
            raise UserError(self.env._("Indiquez le prénom et le nom."))
        relation = post.get('relation')
        if relation not in dict(self._fields['relation'].selection):
            raise UserError(self.env._("Choisissez le lien avec le défunt."))
        portal_role = post.get('portal_role') or 'none'
        if portal_role not in MANAGER_ROLES:
            raise UserError(self.env._("Choisissez un rôle."))
        typed_email = (post.get('email') or '').strip()
        email = email_normalize(typed_email)
        if (typed_email and not email) or len(typed_email) > EMAIL_MAX_LENGTH:
            raise UserError(self.env._("Indiquez un courriel valide."))
        if portal_role != 'none':
            if not email:
                raise UserError(self.env._("Un courriel est nécessaire pour donner un accès."))
            if values.get('death_date'):
                raise UserError(self.env._("Une personne décédée ne peut pas avoir d'accès."))
        family = self.deceased_id.family_member_ids
        if len(family) >= MAX_FAMILY_MEMBERS:
            raise UserError(self.env._("La liste des proches est complète. Communiquez avec le salon."))
        if email and any(email_normalize(member.partner_id.email) == email for member in family):
            raise UserError(self.env._("Un proche de la liste a déjà ce courriel."))
        full_name = '%s %s' % (values['first_name'], values['last_name'])
        if portal_role != 'none' and self._is_email_taken(email):
            self._ask_funeral_home(
                self.env._("Portail famille : invitation à compléter"),
                self.env._(
                    "%(manager)s veut inviter %(relative)s (%(email)s), mais ce courriel a déjà un compte.",
                    manager=self.partner_id.name, relative=full_name, email=email,
                ),
            )
            return False
        # sudo: portal users cannot create contacts; only these checked values
        # are written, on a new contact.
        partner = self.env['res.partner'].sudo().create({**values, 'email': email})
        member = self.create({
            'deceased_id': self.deceased_id.id,
            'partner_id': partner.id,
            'relation': relation,
            'portal_role': portal_role,
        })
        if portal_role != 'none':
            member._send_portal_invitation()
        self._log_family_change(self.env._(
            "Portail famille : %(manager)s a ajouté %(relative)s.",
            manager=self.partner_id.name, relative=partner.name,
        ))
        return member

    def _manager_update_relative(self, member, post):
        """Save a relative's details; return whether anything changed."""
        self._check_manager()
        if member.deceased_id != self.deceased_id or not member._is_relative_editable():
            raise UserError(self.env._("Cette fiche est gérée par le salon."))
        partner = member.partner_id
        values = self._parse_person_values(post, RELATIVE_FIELDS)
        self._check_name_parts(partner, values)
        changes = self._get_changes(partner, values)
        member_changes = {}
        if 'relation' in post:
            if post['relation'] not in dict(self._fields['relation'].selection):
                raise UserError(self.env._("Choisissez le lien avec le défunt."))
            member_changes = self._get_changes(member, {'relation': post['relation']})
        if changes.get('death_date') and member.portal_role != 'none':
            member_changes['portal_role'] = 'none'
        if not changes and not member_changes:
            return False
        description = ' ; '.join(filter(None, [
            self._describe_changes(partner, changes),
            self._describe_changes(member, member_changes),
        ]))
        name = partner.name
        partner.write(changes)
        member.write(member_changes)
        self._log_family_change(self.env._(
            "Portail famille : %(manager)s a modifié la fiche de %(relative)s. %(changes)s",
            manager=self.partner_id.name, relative=name, changes=description,
        ))
        return True
