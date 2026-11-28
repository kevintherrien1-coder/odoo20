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
    location_id = fields.Many2one(
        'res.partner',
        string='Lieu',
        required=True,
        index=True,
        domain=[('is_funeral_location', '=', True)],
        ondelete='restrict',
        compute='_compute_location_id',
        store=True,
        readonly=False,
        precompute=True,
    )
    room_id = fields.Many2one('ofunero.room', string='Salle', index=True, ondelete='restrict')
    date_start = fields.Datetime(string='Début', required=True)
    date_end = fields.Datetime(string='Fin')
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
    deceased_id = fields.Many2one(
        'res.partner',
        string='Défunt',
        domain=[('is_deceased', '=', True)],
        index='btree_not_null',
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
    )
    show_on_obituary = fields.Boolean(
        string="Afficher sur l'avis de décès",
        compute='_compute_show_on_obituary',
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

    @api.depends('room_id.location_id')
    def _compute_location_id(self):
        # Without a room, the location is the one entered on the booking.
        for booking in self:
            booking.location_id = booking.room_id.location_id or booking.location_id

    @api.depends('event_type', 'deceased_id')
    def _compute_show_on_obituary(self):
        # Only ceremonies are announced by default: the rest may be private.
        for booking in self:
            booking.show_on_obituary = booking.event_type == 'funeral' and bool(booking.deceased_id)

    @api.depends('room_id', 'room_id.preparation_time', 'date_start', 'date_end', 'state')
    def _compute_conflict_booking_ids(self):
        conflicts = self._get_conflicting_bookings()
        for booking in self:
            booking.conflict_booking_ids = conflicts.get(booking, self.browse())

    @api.constrains('room_id', 'location_id', 'date_end')
    def _check_place(self):
        for booking in self.filtered('room_id'):
            if booking.room_id.location_id != booking.location_id:
                raise ValidationError(self.env._(
                    "La salle %(room)s n'appartient pas au lieu %(location)s.",
                    room=booking.room_id.name,
                    location=booking.location_id.name,
                ))
            if not booking.date_end:
                raise ValidationError(self.env._("Indiquez l'heure de fin pour réserver une salle."))

    @api.constrains('show_on_obituary', 'deceased_id')
    def _check_obituary_deceased(self):
        if any(booking.show_on_obituary and not booking.deceased_id for booking in self):
            raise ValidationError(self.env._("Choisissez un défunt pour afficher la réservation sur son avis de décès."))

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

    @api.onchange('location_id')
    def _onchange_location_id(self):
        if self.room_id and self.room_id.location_id != self.location_id:
            self.room_id = False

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
