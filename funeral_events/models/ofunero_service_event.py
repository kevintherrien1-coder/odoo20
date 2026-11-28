from odoo import fields, models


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
            ('funeral', 'Funérailles'),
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
        default='confirmed',
        required=True,
    )
