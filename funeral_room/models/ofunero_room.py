from odoo import api, fields, models


class OfuneroRoom(models.Model):
    _name = 'ofunero.room'
    _description = 'Salle'
    _order = 'location_id, sequence, name, id'

    name = fields.Char(string='Nom', required=True)
    sequence = fields.Integer(string='Séquence', default=10)
    active = fields.Boolean(string='Active', default=True)
    location_id = fields.Many2one(
        'res.partner',
        string='Lieu',
        required=True,
        index=True,
        domain=[('is_funeral_location', '=', True)],
        ondelete='restrict',
    )
    capacity = fields.Integer(string='Capacité', help="Nombre de personnes que la salle peut accueillir.")
    preparation_time = fields.Integer(
        string='Temps de préparation (minutes)',
        default=0,
        help="Temps libre à garder entre deux réservations de la salle (préparation, ménage).",
    )
    color = fields.Integer(string='Couleur')
    description = fields.Text(string='Description')
    booking_ids = fields.One2many('ofunero.room.booking', 'room_id', string='Réservations')
    booking_count = fields.Integer(string='Nombre de réservations', compute='_compute_booking_count')

    _preparation_time_positive = models.Constraint(
        'CHECK (preparation_time >= 0)',
        "Le temps de préparation ne peut pas être négatif.",
    )
    _capacity_positive = models.Constraint(
        'CHECK (capacity >= 0)',
        "La capacité ne peut pas être négative.",
    )

    @api.depends('name', 'location_id.name')
    def _compute_display_name(self):
        for room in self:
            room.display_name = ' / '.join(filter(None, [room.location_id.name, room.name]))

    @api.depends('booking_ids.state', 'booking_ids.date_end')
    def _compute_booking_count(self):
        count_per_room = dict(self.env['ofunero.room.booking']._read_group(
            domain=[
                ('room_id', 'in', self.ids),
                ('state', '=', 'confirmed'),
                ('date_end', '>=', fields.Datetime.now()),
            ],
            groupby=['room_id'],
            aggregates=['__count'],
        ))
        for room in self:
            room.booking_count = count_per_room.get(room, 0)

    def action_view_bookings(self):
        self.ensure_one()
        action = self.env['ir.actions.actions']._for_xml_id('funeral_room.ofunero_room_booking_action')
        action['domain'] = [('room_id', '=', self.id)]
        action['context'] = {'default_room_id': self.id}
        return action
