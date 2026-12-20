from odoo import api, fields, models
from odoo.exceptions import ValidationError

# In the order an obituary usually names them.
OBITUARY_RELATIONS = [
    ('spouse', 'Conjoint ou conjointe'),
    ('child', 'Enfant'),
    ('child_in_law', 'Gendre ou bru'),
    ('grandchild', 'Petit-enfant'),
    ('great_grandchild', 'Arrière-petit-enfant'),
    ('father', 'Père'),
    ('mother', 'Mère'),
    ('sibling', 'Frère ou sœur'),
    ('sibling_in_law', 'Beau-frère ou belle-sœur'),
    ('uncle', 'Oncle'),
    ('aunt', 'Tante'),
    ('nephew', 'Neveu'),
    ('niece', 'Nièce'),
    ('cousin', 'Cousin ou cousine'),
    ('friend', 'Ami ou amie'),
    ('other', 'Autre'),
]


class OfuneroFamilyMember(models.Model):
    """A relative of the person of a funeral case.

    One list for the obituary and the family portal. A relative only named in
    the obituary has no contact; a contact is created when they get access to
    the portal.
    """

    _name = 'ofunero.family.member'
    _description = 'Proche'
    _order = 'case_id, sequence, id'

    case_id = fields.Many2one(
        'ofunero.funeral.case',
        string='Dossier funéraire',
        required=True,
        ondelete='cascade',
        index=True,
    )
    sequence = fields.Integer(string='Ordre', default=1000)
    partner_id = fields.Many2one(
        'res.partner',
        string='Contact',
        domain=[('is_company', '=', False)],
        ondelete='restrict',
        index='btree_not_null',
        help="Créé à l'invitation au portail. Inutile pour un proche seulement nommé dans l'avis.",
    )
    first_name = fields.Char(
        string='Prénom', compute='_compute_from_partner', store=True, readonly=False, precompute=True)
    last_name = fields.Char(
        string='Nom de famille', compute='_compute_from_partner', store=True, readonly=False, precompute=True)
    email = fields.Char(
        string='Courriel', compute='_compute_from_partner', store=True, readonly=False, precompute=True)
    phone = fields.Char(
        string='Téléphone', compute='_compute_from_partner', store=True, readonly=False, precompute=True)
    relation = fields.Selection(
        selection=OBITUARY_RELATIONS,
        string='Lien',
        required=True,
        help="Ce que le proche est pour la personne du dossier.",
    )
    relation_other = fields.Char(string='Précision du lien', help="Pour le lien « Autre ».")
    companion_name = fields.Char(
        string='Conjoint(e)',
        help="Nom du conjoint ou de la conjointe de ce proche, affiché entre parenthèses dans l'avis.",
    )
    is_predeceased = fields.Boolean(string='Décédé(e) avant')
    in_obituary = fields.Boolean(string="Nommé dans l'avis", default=True)
    portal_role = fields.Selection(
        selection=[
            ('manager', 'Responsable'),
            ('contributor', 'Contributeur'),
            ('reader', 'Lecteur'),
            ('photos', 'Photos seulement'),
            ('none', 'Aucun accès'),
        ],
        string='Accès portail',
        default='none',
        required=True,
        help="Responsable : gère les informations et l'album. Contributeur : ajoute des photos. "
             "Lecteur : consulte seulement. Photos seulement : voit l'album et ajoute ses photos, rien d'autre.",
    )
    invitation_date = fields.Datetime(string='Invité le', readonly=True, copy=False)

    _unique_member = models.Constraint(
        'UNIQUE (case_id, partner_id)',
        "Ce contact est déjà dans la famille de ce dossier.",
    )

    @api.depends('partner_id')
    def _compute_from_partner(self):
        for member in self:
            partner = member.partner_id
            if not partner:
                # Typed names are kept: a relative without contact.
                member.first_name = member.first_name
                member.last_name = member.last_name
                member.email = member.email
                member.phone = member.phone
                continue
            first_name, last_name = partner.first_name, partner.last_name
            if not first_name and not last_name:
                first_name, _separator, last_name = (partner.name or '').strip().partition(' ')
            member.first_name = first_name or member.first_name
            member.last_name = last_name or member.last_name
            member.email = partner.email or member.email
            member.phone = partner.phone or member.phone

    @api.depends('first_name', 'last_name', 'partner_id')
    def _compute_display_name(self):
        for member in self:
            name = ' '.join(filter(None, [member.first_name, member.last_name]))
            member.display_name = name or member.partner_id.name or ''

    @api.constrains('first_name', 'last_name', 'partner_id')
    def _check_name(self):
        for member in self:
            if not member.partner_id and not (member.first_name and member.last_name):
                raise ValidationError(self.env._("Indiquez le prénom et le nom du proche."))

    @api.constrains('partner_id', 'case_id')
    def _check_not_own_relative(self):
        if any(member.partner_id and member.partner_id == member.case_id.partner_id for member in self):
            raise ValidationError(self.env._("La personne du dossier ne peut pas être son propre proche."))

    @api.constrains('portal_role', 'partner_id', 'is_predeceased')
    def _check_portal_role_alive(self):
        for member in self.filtered(lambda member: member.portal_role != 'none'):
            if member.is_predeceased or member.partner_id.is_deceased:
                raise ValidationError(self.env._(
                    "%s ne peut pas avoir accès au portail : cette personne est décédée.",
                    member.display_name,
                ))

    def _sort_for_obituary(self):
        """Return these relatives by relation, then in the order chosen."""
        ranks = {value: rank for rank, (value, _label) in enumerate(OBITUARY_RELATIONS)}
        return self.sorted(lambda r: (ranks[r.relation], r.sequence, r.id))

    def _move(self, offset):
        """Move one place up (-1) or down (1) among those of the same relation in the obituary."""
        self.ensure_one()
        group = list(self.search([
            ('case_id', '=', self.case_id.id),
            ('relation', '=', self.relation),
            ('in_obituary', '=', True),
        ]).sorted(lambda r: (r.sequence, r.id)))
        position = group.index(self)
        target = position + offset
        if not 0 <= target < len(group):
            return False
        group[position], group[target] = group[target], group[position]
        for rank, relative in enumerate(group, start=1):
            relative.sequence = rank * 10
        return True
