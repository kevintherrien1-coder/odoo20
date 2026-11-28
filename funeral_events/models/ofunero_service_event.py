from odoo import api, fields, models
from odoo.exceptions import ValidationError


class OfuneroServiceEvent(models.Model):
    _name = 'ofunero.service.event'
    _description = 'Événement funéraire'
    _rec_name = 'name'
    _order = 'date_start asc, id asc'

    name = fields.Char(string='Titre', required=True)
    deceased_id = fields.Many2one(
        'res.partner',
        string='Défunt',
        required=True,
        domain=[('is_deceased', '=', True)],
        ondelete='cascade',
        index=True,
    )
    event_type = fields.Selection(
        selection=[
            ('visitation', 'Exposition'),
            ('funeral', 'Cérémonie'),
            ('reception', 'Réception'),
            ('burial', 'Inhumation'),
            ('other', 'Autre'),
        ],
        string='Type',
        default='visitation',
        required=True,
    )
    date_start = fields.Datetime(string='Début', required=True)
    date_end = fields.Datetime(string='Fin')
    location = fields.Char(string='Lieu', required=True)
    description = fields.Text(string='Description')
    state = fields.Selection(
        selection=[
            ('draft', 'Brouillon'),
            ('confirmed', 'Confirmé'),
            ('cancelled', 'Annulé'),
        ],
        string='État',
        default='draft',
        required=True,
    )

    @api.constrains('date_start', 'date_end')
    def _check_dates(self):
        for event in self:
            if event.date_end and event.date_end < event.date_start:
                raise ValidationError(self.env._("La fin d'un événement ne peut pas précéder son début."))

    def action_confirm(self):
        self.state = 'confirmed'

    def action_cancel(self):
        self.state = 'cancelled'

    def action_draft(self):
        self.state = 'draft'
