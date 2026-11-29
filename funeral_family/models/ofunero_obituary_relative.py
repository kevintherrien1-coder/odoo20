from odoo import api, fields, models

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


class OfuneroObituaryRelative(models.Model):
    """A person to name in the obituary: no contact and no access."""

    _name = 'ofunero.obituary.relative'
    _description = "Proche nommé dans l'avis de décès"
    _order = 'deceased_id, sequence, id'

    deceased_id = fields.Many2one(
        'res.partner',
        string='Défunt',
        required=True,
        domain=[('is_deceased', '=', True)],
        ondelete='cascade',
        index=True,
    )
    sequence = fields.Integer(string='Ordre', default=1000)
    first_name = fields.Char(string='Prénom', required=True)
    last_name = fields.Char(string='Nom de famille', required=True)
    relation = fields.Selection(selection=OBITUARY_RELATIONS, string='Lien', required=True)
    relation_other = fields.Char(string='Précision du lien', help="Pour le lien « Autre ».")
    companion_name = fields.Char(
        string='Conjoint(e)',
        help="Nom du conjoint ou de la conjointe de ce proche, affiché entre parenthèses.",
    )
    is_predeceased = fields.Boolean(string='Décédé(e) avant')

    @api.depends('first_name', 'last_name')
    def _compute_display_name(self):
        for relative in self:
            relative.display_name = ' '.join(filter(None, [relative.first_name, relative.last_name]))

    def _sort_for_obituary(self):
        """Return these relatives by relation, then in the order chosen."""
        ranks = {value: rank for rank, (value, _label) in enumerate(OBITUARY_RELATIONS)}
        return self.sorted(lambda r: (ranks[r.relation], r.sequence, r.id))

    def _move(self, offset):
        """Move one place up (-1) or down (1) among those of the same relation."""
        self.ensure_one()
        group = list(self.search([
            ('deceased_id', '=', self.deceased_id.id),
            ('relation', '=', self.relation),
        ]).sorted(lambda r: (r.sequence, r.id)))
        position = group.index(self)
        target = position + offset
        if not 0 <= target < len(group):
            return False
        group[position], group[target] = group[target], group[position]
        for rank, relative in enumerate(group, start=1):
            relative.sequence = rank * 10
        return True
