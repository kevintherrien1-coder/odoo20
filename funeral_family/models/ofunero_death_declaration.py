"""The information of a death declaration, one per deceased.

Its content follows article 126 of the Civil Code of Quebec as summarised by
the Directeur de l'etat civil in its guides for the declarant and for the
funeral director, and article 125 for the disposition of the body. It holds no
social insurance nor health insurance number.
"""

import re

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError

TIME_PATTERN = re.compile(r'([01]\d|2[0-3]):[0-5]\d')
# Needed before the family can submit the declaration.
FAMILY_REQUIRED_FIELDS = (
    'first_name', 'last_name', 'sex', 'birth_date', 'birth_place', 'last_address',
    'death_date', 'death_place', 'marital_status', 'declarant_name', 'declarant_phone',
)
# Added by the funeral home before it validates.
DISPOSITION_FIELDS = ('disposition_mode', 'disposition_date', 'disposition_place')
# Contact fields proposed in a new declaration.
DECEASED_FIELDS = (
    'first_name', 'last_name', 'birth_name', 'birth_date', 'birth_place', 'death_date', 'death_place',
)
# {relation in the obituary list: {declaration field: relative field}}. The
# list does not hold names at birth: only the father's last name is taken.
OBITUARY_SOURCES = {
    'father': {'father_first_name': 'first_name', 'father_last_name': 'last_name'},
    'mother': {'mother_first_name': 'first_name'},
    'spouse': {'spouse_first_name': 'first_name'},
}


class OfuneroDeathDeclaration(models.Model):
    _name = 'ofunero.death.declaration'
    _description = 'Déclaration de décès'
    _rec_name = 'deceased_id'
    _order = 'id desc'

    deceased_id = fields.Many2one(
        'res.partner',
        string='Défunt',
        required=True,
        domain=[('is_deceased', '=', True)],
        ondelete='cascade',
    )
    state = fields.Selection(
        selection=[
            ('draft', 'Brouillon'),
            ('submitted', 'Soumise'),
            ('validated', 'Validée'),
        ],
        string='État',
        default='draft',
        required=True,
        copy=False,
    )

    # The deceased
    first_name = fields.Char(string='Prénom')
    last_name = fields.Char(string='Nom de famille')
    birth_name = fields.Char(string='Nom à la naissance')
    sex = fields.Selection(
        selection=[('male', 'Masculin'), ('female', 'Féminin'), ('x', 'X')],
        string="Sexe à l'acte de naissance",
    )
    birth_date = fields.Date(string='Date de naissance')
    birth_place = fields.Char(string='Lieu de naissance')
    last_address = fields.Text(string='Dernier domicile')
    death_date = fields.Date(string='Date du décès')
    death_time = fields.Char(string='Heure du décès', help="Format 24 heures : 14:30.")
    death_place = fields.Char(string='Lieu du décès')

    # Last marriage or civil union
    marital_status = fields.Selection(
        selection=[
            ('single', 'Célibataire'),
            ('married', 'Marié ou mariée'),
            ('civil_union', 'Uni ou unie civilement'),
            ('divorced', 'Divorcé ou divorcée'),
            ('union_dissolved', "Ex-conjoint d'union civile"),
            ('widowed', 'Veuf ou veuve'),
        ],
        string='État matrimonial',
        help="Celui du dernier mariage ou de la dernière union civile. L'union de fait n'est pas "
             "un état matrimonial.",
    )
    union_date = fields.Date(string="Date du mariage ou de l'union")
    union_place = fields.Char(string="Lieu du mariage ou de l'union")
    dissolution_date = fields.Date(string='Date de la dissolution')
    judgment_number = fields.Char(string='Numéro du jugement')
    dissolution_place = fields.Char(string='Province ou pays, si hors Québec')

    # Spouse or former spouse
    spouse_first_name = fields.Char(string='Prénom du conjoint')
    spouse_birth_name = fields.Char(string='Nom du conjoint à la naissance')
    spouse_birth_date = fields.Date(string='Date de naissance du conjoint')
    spouse_birth_place = fields.Char(string='Lieu de naissance du conjoint')
    spouse_unknown = fields.Boolean(string="Renseignements sur l'ex-conjoint inconnus")

    # Parents
    father_first_name = fields.Char(string='Prénom du père (ou premier parent)')
    father_last_name = fields.Char(string='Nom du père (ou premier parent)')
    mother_first_name = fields.Char(string='Prénom de la mère (ou second parent)')
    mother_birth_name = fields.Char(string='Nom de la mère (ou second parent) à la naissance')

    # Declarant
    declarant_name = fields.Char(string='Nom du déclarant')
    declarant_relation = fields.Char(string='Lien du déclarant avec le défunt')
    declarant_phone = fields.Char(string='Téléphone du déclarant')
    declarant_email = fields.Char(string='Courriel du déclarant')

    # Disposition of the body, filled by the funeral home
    disposition_mode = fields.Selection(
        selection=[('burial', 'Inhumation'), ('cremation', 'Crémation'), ('other', 'Autre')],
        string='Mode de disposition du corps',
    )
    disposition_date = fields.Date(string='Date de disposition', help="Prévue ou réelle.")
    disposition_place = fields.Char(
        string='Lieu de disposition',
        help="Pour une crémation, le lieu de la crémation, même si les cendres sont inhumées.",
    )

    submitted_date = fields.Datetime(string='Soumise le', readonly=True, copy=False)
    validated_date = fields.Datetime(string='Validée le', readonly=True, copy=False)
    validated_by = fields.Many2one('res.users', string='Validée par', readonly=True, copy=False)
    missing_information = fields.Char(string='À compléter', compute='_compute_missing_information')

    _unique_deceased = models.Constraint(
        'UNIQUE (deceased_id)',
        "Ce défunt a déjà une déclaration de décès.",
    )

    @api.depends(*FAMILY_REQUIRED_FIELDS, *DISPOSITION_FIELDS)
    def _compute_missing_information(self):
        for declaration in self:
            missing = declaration._get_missing_labels(FAMILY_REQUIRED_FIELDS + DISPOSITION_FIELDS)
            declaration.missing_information = ', '.join(missing)

    @api.constrains('birth_date', 'death_date', 'union_date', 'dissolution_date', 'spouse_birth_date')
    def _check_dates(self):
        today = fields.Date.context_today(self)
        for declaration in self:
            past = (
                declaration.birth_date, declaration.death_date, declaration.union_date,
                declaration.dissolution_date, declaration.spouse_birth_date,
            )
            if any(value and value > today for value in past):
                raise ValidationError(self.env._("Ces dates ne peuvent pas être dans le futur."))
            if declaration.birth_date and declaration.death_date and declaration.death_date < declaration.birth_date:
                raise ValidationError(self.env._("La date de décès ne peut pas précéder la date de naissance."))
            if (declaration.union_date and declaration.dissolution_date
                    and declaration.dissolution_date < declaration.union_date):
                raise ValidationError(self.env._("La dissolution ne peut pas précéder le mariage ou l'union."))

    @api.constrains('death_time')
    def _check_death_time(self):
        for declaration in self.filtered('death_time'):
            if not TIME_PATTERN.fullmatch(declaration.death_time):
                raise ValidationError(self.env._("Écrivez l'heure du décès sur 24 heures, par exemple 14:30."))

    def write(self, vals):
        # A validated declaration is a record of what was sent: reopen it first.
        if 'state' not in vals and any(declaration.state == 'validated' for declaration in self):
            raise UserError(self.env._("Remettez la déclaration en brouillon avant de la modifier."))
        return super().write(vals)

    def action_validate(self):
        self.ensure_one()
        if missing := self._get_missing_labels(FAMILY_REQUIRED_FIELDS + DISPOSITION_FIELDS):
            raise UserError(self.env._("Il manque : %s.", ', '.join(missing)))
        self.write({
            'state': 'validated',
            'validated_date': fields.Datetime.now(),
            'validated_by': self.env.uid,
        })

    def action_reset_to_draft(self):
        self.ensure_one()
        self.write({
            'state': 'draft',
            'submitted_date': False,
            'validated_date': False,
            'validated_by': False,
        })

    def action_fill_from_obituary_list(self):
        """Fill the empty fields from the obituary list and the deceased's file."""
        self.ensure_one()
        values = self._get_default_values(self.deceased_id)
        empty = {name: value for name, value in values.items() if not self[name]}
        if empty:
            self.write(empty)

    def _submit(self):
        self.ensure_one()
        self.write({'state': 'submitted', 'submitted_date': fields.Datetime.now()})

    def _get_missing_labels(self, names):
        self.ensure_one()
        return [self._fields[name]._description_string(self.env) for name in names if not self[name]]

    @api.model
    def _get_values_from_obituary_list(self, deceased):
        """Return the names of the parents and spouse found in the obituary list."""
        values = {}
        for relative in deceased.obituary_relative_ids._sort_for_obituary():
            for target, source in OBITUARY_SOURCES.get(relative.relation, {}).items():
                values.setdefault(target, relative[source])
        return values

    @api.model
    def _get_deceased_values(self, deceased):
        """Return what the file of ``deceased`` already knows.

        A contact without first and last names gives them from its name, the
        first word then the rest, for the family to check.
        """
        values = {name: deceased[name] for name in DECEASED_FIELDS if deceased[name]}
        if not deceased.first_name and not deceased.last_name:
            first_name, _separator, last_name = (deceased.name or '').strip().partition(' ')
            if last_name:
                values.update(first_name=first_name, last_name=last_name.strip())
        return values

    @api.model
    def _get_default_values(self, deceased):
        """Return what a new declaration can take from the file and the
        obituary list of ``deceased``.
        """
        return {
            **self._get_deceased_values(deceased),
            **self._get_values_from_obituary_list(deceased),
        }
