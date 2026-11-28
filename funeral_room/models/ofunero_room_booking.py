from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import ValidationError
from odoo.fields import Domain
from odoo.tools import SQL, format_datetime


class OfuneroRoomBooking(models.Model):
    _name = 'ofunero.room.booking'
    _description = 'Réservation de salle'
    _order = 'date_start asc, id asc'

    name = fields.Char(string='Objet', required=True)
    room_id = fields.Many2one('ofunero.room', string='Salle', required=True, index=True, ondelete='restrict')
    date_start = fields.Datetime(string='Début', required=True)
    date_end = fields.Datetime(string='Fin', required=True)
    state = fields.Selection(
        selection=[
            ('confirmed', 'Réservée'),
            ('cancelled', 'Annulée'),
        ],
        string='État',
        default='confirmed',
        required=True,
    )
    user_id = fields.Many2one('res.users', string='Responsable', default=lambda self: self.env.user)
    event_id = fields.Many2one(
        'ofunero.service.event',
        string='Événement funéraire',
        ondelete='cascade',
        readonly=True,
    )
    deceased_id = fields.Many2one(
        'res.partner',
        string='Défunt',
        domain=[('is_deceased', '=', True)],
        compute='_compute_event_values',
        store=True,
        readonly=False,
        index='btree_not_null',
    )
    event_type = fields.Selection(
        selection='_selection_event_type',
        string="Type d'événement",
        compute='_compute_event_values',
        store=True,
        readonly=False,
    )
    notes = fields.Text(string='Notes')
    conflict_booking_ids = fields.Many2many(
        'ofunero.room.booking',
        string='Réservations en conflit',
        compute='_compute_conflict_booking_ids',
    )

    _date_end_after_start = models.Constraint(
        'CHECK (date_end > date_start)',
        "La fin d'une réservation doit suivre son début.",
    )
    _event_unique = models.UniqueIndex(
        '(event_id) WHERE event_id IS NOT NULL',
        "Un événement funéraire ne peut réserver qu'une seule salle.",
    )

    @api.depends('event_id.deceased_id', 'event_id.event_type')
    def _compute_event_values(self):
        # Without an event, both values are the ones entered on the booking.
        for booking in self:
            event = booking.event_id
            booking.deceased_id = event.deceased_id if event else booking.deceased_id
            booking.event_type = event.event_type if event else booking.event_type

    @api.depends('room_id', 'room_id.preparation_time', 'date_start', 'date_end', 'state')
    def _compute_conflict_booking_ids(self):
        conflicts = self._get_conflicting_bookings()
        for booking in self:
            booking.conflict_booking_ids = conflicts.get(booking, self.browse())

    def _selection_event_type(self):
        return self.env['ofunero.service.event']._fields['event_type']._description_selection(self.env)

    @api.constrains('room_id', 'date_start', 'date_end', 'state')
    def _check_room_availability(self):
        rooms = self.filtered(lambda b: b.state == 'confirmed').room_id
        if not rooms:
            return
        # Serialize the bookings of a room: without this row lock, two
        # transactions could each book the same slot without seeing the other.
        self.env.execute_query(SQL(
            "SELECT id FROM ofunero_room WHERE id IN %s FOR UPDATE",
            tuple(rooms.ids),
        ))
        conflicts = self._get_conflicting_bookings()
        for booking, others in conflicts.items():
            other = others[0]
            raise ValidationError(self.env._(
                "La salle %(room)s est déjà réservée du %(start)s au %(end)s (%(name)s).",
                room=booking.room_id.name,
                start=format_datetime(self.env, other.date_start, dt_format='short'),
                end=format_datetime(self.env, other.date_end, dt_format='short'),
                name=other.name,
            ))

    def action_confirm(self):
        self.state = 'confirmed'

    def action_cancel(self):
        self.state = 'cancelled'

    def _get_conflicting_bookings(self):
        """Return {booking: other confirmed bookings of its room that overlap it}.

        Two bookings of a room overlap when they are closer than the room's
        preparation time; bookings without conflict are left out.
        """
        bookings = self.filtered(
            lambda b: b.state == 'confirmed' and b.room_id and b.date_start and b.date_end
            and b.date_start < b.date_end
        )
        if not bookings:
            return {}

        def padding(booking):
            return timedelta(minutes=booking.room_id.preparation_time)

        domain = Domain('state', '=', 'confirmed') & Domain.OR(
            Domain('room_id', '=', booking.room_id._origin.id)
            & Domain('date_start', '<', booking.date_end + padding(booking))
            & Domain('date_end', '>', booking.date_start - padding(booking))
            for booking in bookings
        )
        candidates = self.search(domain)
        conflicts = {}
        for booking in bookings:
            others = candidates.filtered(
                lambda o: o.id != booking._origin.id
                and o.room_id == booking.room_id._origin
                and o.date_start < booking.date_end + padding(booking)
                and o.date_end > booking.date_start - padding(booking)
            )
            if others:
                conflicts[booking] = others
        return conflicts
