from datetime import datetime, time, timedelta

from odoo import api, fields, models
from odoo.fields import Domain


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
    @api.depends_context('formatted_display_name', 'availability_start', 'availability_end',
                         'availability_booking_id', 'tz')
    def _compute_display_name(self):
        # In the room dropdown of a booking, each room also says whether it is free
        # for the booking's hours (context set by the view), so that nobody has to
        # open the calendar to answer "is the chapel free Saturday at 2?".
        availability = self._get_availability_labels() if self.env.context.get('formatted_display_name') else {}
        for room in self:
            name = ' / '.join(filter(None, [room.location_id.name, room.name]))
            if room in availability:
                name = f"{name} \v{availability[room]}"
            room.display_name = name

    @api.model
    def name_search(self, name='', domain=None, operator='ilike', limit=100):
        # Free rooms first in the dropdown of a booking.
        result = super().name_search(name, domain, operator, limit)
        if self.env.context.get('availability_start') and len(result) > 1:
            busy = self.browse([room_id for room_id, _name in result])._get_busy_bookings()
            result.sort(key=lambda pair: bool(busy.get(self.browse(pair[0]))))
        return result

    def _get_availability_period(self):
        """Return the (start, end, whole_day) UTC period read from the context, or None.

        With a start and no end, the period is the start's whole day (user's time zone).
        """
        start = fields.Datetime.to_datetime(self.env.context.get('availability_start') or False)
        if not start:
            return None
        end = fields.Datetime.to_datetime(self.env.context.get('availability_end') or False)
        if end and end > start:
            return start, end, False
        # Midnight of the start's local day, expressed in UTC.
        local_start = fields.Datetime.context_timestamp(self, start)
        day_start = datetime.combine(local_start.date(), time.min) - (local_start.utcoffset() or timedelta())
        return day_start, day_start + timedelta(days=1), True

    def _get_busy_bookings(self):
        """Return {room: confirmed bookings of the room within the context period}.

        The room's preparation time is kept around each booking; the booking being
        edited (``availability_booking_id``) is left out.
        """
        period = self._get_availability_period()
        if not period:
            return {}
        start, end, _whole_day = period
        max_padding = timedelta(minutes=max(self.mapped('preparation_time') or [0]))
        domain = Domain('state', '=', 'confirmed') & Domain('room_id', 'in', self.ids) \
            & Domain('date_start', '<', end + max_padding) & Domain('date_end', '>', start - max_padding)
        if booking_id := self.env.context.get('availability_booking_id'):
            domain &= Domain('id', '!=', booking_id)
        bookings = self.env['ofunero.room.booking'].search(domain)
        busy = {}
        for room in self:
            padding = timedelta(minutes=room.preparation_time)
            room_bookings = bookings.filtered(
                lambda b: b.room_id == room
                and b.date_start < end + padding and b.date_end > start - padding)
            if room_bookings:
                busy[room] = room_bookings
        return busy

    def _get_availability_labels(self):
        """Return {room: odoomark label saying whether it is free for the context period}."""
        period = self._get_availability_period()
        if not period:
            return {}
        whole_day = period[2]
        busy = self._get_busy_bookings()
        labels = {}
        for room in self:
            bookings = busy.get(room)
            if not bookings:
                labels[room] = '**' + (self.env._("Libre toute la journée") if whole_day else self.env._("Libre")) + '**'
                continue
            hours = self.env._(" et de ").join(
                f"{self._format_hour(b.date_start)} à {self._format_hour(b.date_end)}" for b in bookings)
            labels[room] = '!!' + self.env._("Occupée de %(hours)s", hours=hours) + '!!'
        return labels

    def _format_hour(self, value):
        """Quebec style hour in the user's time zone: 13 h, 13 h 30."""
        local = fields.Datetime.context_timestamp(self, value)
        return f"{local.hour} h {local.minute:02d}" if local.minute else f"{local.hour} h"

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
