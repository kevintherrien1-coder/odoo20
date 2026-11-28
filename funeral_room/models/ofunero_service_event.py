from odoo import api, fields, models
from odoo.exceptions import ValidationError

BOOKING_FIELDS = {'name', 'room_id', 'date_start', 'date_end', 'state'}


class OfuneroServiceEvent(models.Model):
    _inherit = 'ofunero.service.event'

    room_id = fields.Many2one(
        'ofunero.room',
        string='Salle',
        index='btree_not_null',
        help="Salle du salon à réserver pour l'événement, aux mêmes heures.",
    )
    room_booking_ids = fields.One2many('ofunero.room.booking', 'event_id', string='Réservation de salle')
    room_conflict_warning = fields.Char(
        string='Conflit de salle',
        compute='_compute_room_conflict_warning',
    )

    @api.depends('room_id', 'date_start', 'date_end', 'state')
    def _compute_room_conflict_warning(self):
        Booking = self.env['ofunero.room.booking']
        for event in self:
            event.room_conflict_warning = False
            if not event.room_id or not event.date_start or not event.date_end or event.state == 'cancelled':
                continue
            booking = Booking.new(event._prepare_room_booking_values())
            others = booking._get_conflicting_bookings().get(booking, Booking)
            # The event's own booking holds the old hours: it is not a conflict.
            others = others.filtered(lambda o: not o.event_id or o.event_id != event._origin)
            if others:
                event.room_conflict_warning = self.env._(
                    "La salle %(room)s est déjà réservée sur cette plage : %(bookings)s",
                    room=event.room_id.name,
                    bookings=others.mapped('name'),
                )

    @api.constrains('room_id', 'date_end')
    def _check_room_date_end(self):
        if any(event.room_id and not event.date_end for event in self):
            raise ValidationError(self.env._("Indiquez l'heure de fin de l'événement pour réserver une salle."))

    @api.onchange('room_id')
    def _onchange_room_id(self):
        if self.room_id and not self.location:
            self.location = self.room_id.name

    @api.model_create_multi
    def create(self, vals_list):
        events = super().create(vals_list)
        events.filtered('room_id')._sync_room_booking()
        return events

    def write(self, vals):
        res = super().write(vals)
        if BOOKING_FIELDS & vals.keys():
            self._sync_room_booking()
        return res

    def _prepare_room_booking_values(self):
        self.ensure_one()
        return {
            'name': self.name,
            'room_id': self.room_id._origin.id,
            'date_start': self.date_start,
            'date_end': self.date_end,
            'state': 'cancelled' if self.state == 'cancelled' else 'confirmed',
            'event_id': self._origin.id,
        }

    def _sync_room_booking(self):
        """Create, update or remove the room booking that mirrors each event."""
        Booking = self.env['ofunero.room.booking']
        to_create = []
        to_unlink = Booking
        for event in self:
            booking = event.room_booking_ids[:1]
            if not event.room_id:
                to_unlink |= booking
            elif booking:
                booking.write(event._prepare_room_booking_values())
            else:
                to_create.append(event._prepare_room_booking_values())
        to_unlink.unlink()
        Booking.create(to_create)
