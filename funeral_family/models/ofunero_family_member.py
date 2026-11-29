from odoo import api, fields, models
from odoo.exceptions import ValidationError


class OfuneroFamilyMember(models.Model):
    _name = 'ofunero.family.member'
    _description = 'Proche du défunt'
    _rec_name = 'partner_id'
    _order = 'deceased_id, id'

    deceased_id = fields.Many2one(
        'res.partner',
        string='Défunt',
        required=True,
        domain=[('is_deceased', '=', True)],
        ondelete='cascade',
    )
    partner_id = fields.Many2one(
        'res.partner',
        string='Proche',
        required=True,
        domain=[('is_company', '=', False)],
        ondelete='cascade',
        index=True,
    )
    relation = fields.Selection(
        selection=[
            ('spouse', 'Conjoint ou conjointe'),
            ('father', 'Père'),
            ('mother', 'Mère'),
            ('child', 'Enfant'),
            ('sibling', 'Frère ou sœur'),
            ('grandchild', 'Petit-enfant'),
            ('other', 'Autre proche'),
        ],
        string='Lien',
        required=True,
        help="Ce que le proche est pour le défunt.",
    )
    portal_role = fields.Selection(
        selection=[
            ('manager', 'Responsable'),
            ('contributor', 'Contributeur'),
            ('reader', 'Lecteur'),
            ('none', 'Aucun accès'),
        ],
        string='Rôle dans le portail',
        default='none',
        required=True,
        help="Responsable : gère les informations et l'album. Contributeur : ajoute des photos. "
             "Lecteur : consulte seulement.",
    )
    invitation_date = fields.Datetime(string='Invité le', readonly=True, copy=False)
    birth_date = fields.Date(related='partner_id.birth_date', readonly=False)
    death_date = fields.Date(related='partner_id.death_date', readonly=False)
    email = fields.Char(related='partner_id.email', readonly=False)
    phone = fields.Char(related='partner_id.phone', readonly=False)

    _unique_member = models.Constraint(
        'UNIQUE (deceased_id, partner_id)',
        "Ce proche est déjà dans la famille de ce défunt.",
    )
    _not_own_relative = models.Constraint(
        'CHECK (deceased_id != partner_id)',
        "Le défunt ne peut pas être son propre proche.",
    )

    @api.constrains('portal_role', 'partner_id')
    def _check_portal_role_alive(self):
        for member in self.filtered(lambda member: member.portal_role != 'none'):
            if member.partner_id.is_deceased or member.partner_id.death_date:
                raise ValidationError(self.env._(
                    "%s ne peut pas avoir accès au portail : cette personne est décédée.",
                    member.partner_id.name,
                ))
