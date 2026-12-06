from odoo import fields, models

MEETING_TYPES = [('at_need', 'Au décès'), ('prearrangement', 'Préarrangement')]
PRIORITIES = [('1', 'Obligatoire'), ('2', 'À organiser')]


class OfuneroMeetingItem(models.Model):
    """Something the counselor must not forget before the family leaves."""

    _name = 'ofunero.meeting.item'
    _description = 'Point à ne pas oublier en rencontre'
    _order = 'meeting_type, sequence, id'

    name = fields.Char(string='Point', required=True, translate=True)
    description = fields.Text(string='Explication', translate=True)
    meeting_type = fields.Selection(MEETING_TYPES, string='Rencontre', required=True, default='at_need')
    priority = fields.Selection(
        PRIORITIES, string='Priorité', required=True, default='2',
        help="Obligatoire : exigé par la loi ou bloquant, à faire avant que la famille parte. "
             "À organiser : peut se compléter après la rencontre.")
    sequence = fields.Integer(string='Ordre', default=10)
    active = fields.Boolean(string='Actif', default=True)


class OfuneroMeetingCheck(models.Model):
    """One item of the list, for one case."""

    _name = 'ofunero.meeting.check'
    _description = 'Point coché en rencontre'
    _order = 'case_id, sequence, id'

    case_id = fields.Many2one(
        'ofunero.funeral.case', string='Dossier funéraire', required=True, ondelete='cascade', index=True)
    item_id = fields.Many2one('ofunero.meeting.item', string='Point', required=True, ondelete='cascade')
    name = fields.Char(related='item_id.name')
    description = fields.Text(related='item_id.description')
    priority = fields.Selection(related='item_id.priority')
    meeting_type = fields.Selection(related='item_id.meeting_type')
    sequence = fields.Integer(related='item_id.sequence', store=True)
    done = fields.Boolean(string='Fait')

    _unique_item = models.Constraint(
        'UNIQUE (case_id, item_id)',
        "Ce point est déjà dans la liste de ce dossier.",
    )
