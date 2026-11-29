"""The death declaration, as filled by the family manager.

``self`` is the manager's own membership, as returned by _get_portal_member
(sudo-ed). Only the fields listed here are ever written: the disposition of the
body and the state of the declaration stay with the funeral home.
"""

from odoo import api, models
from odoo.exceptions import UserError
from odoo.tools import email_normalize

from odoo.addons.funeral_family.models.ofunero_death_declaration import FAMILY_REQUIRED_FIELDS

from .ofunero_family_member import EMAIL_MAX_LENGTH, NAME_MAX_LENGTH

ADDRESS_MAX_LENGTH = 300
PHONE_MAX_LENGTH = 32
TEXT_MAX_LENGTH = 128
# {field: maximum length}
DECLARATION_TEXT_FIELDS = {
    **dict.fromkeys((
        'first_name', 'last_name', 'birth_name', 'spouse_first_name', 'spouse_birth_name',
        'father_first_name', 'father_last_name', 'mother_first_name', 'mother_birth_name',
    ), NAME_MAX_LENGTH),
    **dict.fromkeys((
        'birth_place', 'death_place', 'union_place', 'judgment_number', 'dissolution_place',
        'spouse_birth_place', 'declarant_name', 'declarant_relation',
    ), TEXT_MAX_LENGTH),
    'death_time': 5,
    'declarant_phone': PHONE_MAX_LENGTH,
}
DECLARATION_DATE_FIELDS = ('birth_date', 'death_date', 'union_date', 'dissolution_date', 'spouse_birth_date')
DECLARATION_SELECTION_FIELDS = ('sex', 'marital_status')
FAMILY_FIELDS = (
    *DECLARATION_TEXT_FIELDS, *DECLARATION_DATE_FIELDS, *DECLARATION_SELECTION_FIELDS,
    'last_address', 'declarant_email', 'spouse_unknown',
)


class OfuneroFamilyMember(models.Model):
    _inherit = 'ofunero.family.member'

    def _get_declaration(self):
        """Return the declaration of the manager's deceased, if started."""
        self._check_manager()
        # sudo: portal users have no access to declarations; the manager only
        # reaches the one of their own deceased.
        return self.env['ofunero.death.declaration'].sudo().search(
            [('deceased_id', '=', self.deceased_id.id)], limit=1)

    def _get_declaration_defaults(self):
        """Return what is proposed before the declaration is first saved."""
        self._check_manager()
        partner = self.partner_id
        relations = dict(self._fields['relation']._description_selection(self.env))
        return {
            **self.env['ofunero.death.declaration']._get_default_values(self.deceased_id),
            'declarant_name': partner.name,
            'declarant_relation': relations[self.relation],
            'declarant_phone': partner.phone or False,
            'declarant_email': partner.email or False,
        }

    @api.model
    def _parse_declaration(self, post):
        """Return the checked values of the declaration form."""
        Declaration = self.env['ofunero.death.declaration']
        values = {}
        for name, max_length in DECLARATION_TEXT_FIELDS.items():
            if name in post:
                value = ' '.join(post[name].split())
                if len(value) > max_length:
                    raise UserError(self.env._(
                        "Le champ « %s » est trop long.", Declaration._fields[name]._description_string(self.env)))
                values[name] = value or False
        for name in DECLARATION_DATE_FIELDS:
            if name in post:
                values[name] = self._parse_family_date(post[name])
        for name in DECLARATION_SELECTION_FIELDS:
            if name in post:
                value = post[name] or False
                if value and value not in dict(Declaration._fields[name].selection):
                    raise UserError(self.env._("Choix invalide."))
                values[name] = value
        if 'last_address' in post:
            lines = (' '.join(line.split()) for line in post['last_address'].splitlines())
            address = '\n'.join(filter(None, lines))
            if len(address) > ADDRESS_MAX_LENGTH:
                raise UserError(self.env._("L'adresse est trop longue."))
            values['last_address'] = address or False
        if 'declarant_email' in post:
            typed = post['declarant_email'].strip()
            email = email_normalize(typed)
            if (typed and not email) or len(typed) > EMAIL_MAX_LENGTH:
                raise UserError(self.env._("Indiquez un courriel valide."))
            values['declarant_email'] = email or False
        # An unticked box is not sent: it always takes the value of the form.
        values['spouse_unknown'] = bool(post.get('spouse_unknown'))
        return values

    def _manager_save_declaration(self, post, action):
        """Save the form, then do ``action``: 'save', 'fill' or 'submit'.

        Return the labels still missing when a submission is not possible; the
        declaration is saved as a draft in that case.
        """
        declaration = self._get_declaration()
        if declaration and declaration.state != 'draft':
            raise UserError(self.env._("La déclaration est entre les mains du salon."))
        if action not in ('save', 'fill', 'submit'):
            raise UserError(self.env._("Action inconnue."))
        values = self._parse_declaration(post)
        if not declaration:
            declaration = declaration.create({**values, 'deceased_id': self.deceased_id.id})
            changed = True
        elif changes := self._get_changes(declaration, values):
            declaration.write(changes)
            changed = True
        else:
            changed = False
        if action == 'fill':
            declaration.action_fill_from_obituary_list()
        if changed:
            # Who and when only: the content stays in the declaration.
            self._log_family_change(self.env._(
                "Portail famille : %s a enregistré la déclaration de décès.", self.partner_id.name))
        if action != 'submit':
            return []
        if missing := declaration._get_missing_labels(FAMILY_REQUIRED_FIELDS):
            return missing
        declaration._submit()
        self._ask_funeral_home(
            self.env._("Déclaration de décès à valider"),
            self.env._("%s a soumis la déclaration de décès à partir du portail famille.", self.partner_id.name),
        )
        return []
