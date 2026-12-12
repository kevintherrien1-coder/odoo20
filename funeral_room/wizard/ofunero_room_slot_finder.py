from datetime import datetime, time, timedelta

import pytz

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.fields import Command, Domain
from odoo.tools import format_date

MAX_DAYS = 14


def _event_types(self):
    return self.env['ofunero.room.booking']._fields['event_type']._description_selection(self.env)


class OfuneroRoomSlotFinder(models.TransientModel):
    _name = 'ofunero.room.slot.finder'
    _description = 'Trouver un moment libre dans les salles'

    case_id = fields.Many2one('ofunero.funeral.case', string='Dossier funéraire', readonly=True)
    event_type = fields.Selection(selection=_event_types, string='Pour', default='funeral', required=True)
    date_from = fields.Date(
        string='À partir du', required=True, default=lambda self: fields.Date.context_today(self) + timedelta(days=1))
    day_count = fields.Integer(string='Nombre de jours', default=3, required=True)
    duration = fields.Float(string='Durée', default=2.0, required=True)
    hour_from = fields.Float(string='Pas avant', default=9.0, required=True)
    hour_to = fields.Float(string='Fini avant', default=21.0, required=True)
    location_id = fields.Many2one(
        'res.partner', string='Lieu', domain=[('is_funeral_location', '=', True)],
        help="Laissez vide pour chercher dans toutes les salles.")
    line_ids = fields.One2many(
        'ofunero.room.slot.finder.line', 'finder_id', string='Moments libres',
        compute='_compute_line_ids', store=True, readonly=False)

    @api.depends('date_from', 'day_count', 'duration', 'hour_from', 'hour_to', 'location_id')
    def _compute_line_ids(self):
        for finder in self:
            finder.line_ids = [Command.clear()] + [
                Command.create(values) for values in finder._get_free_slots()]

    def action_book(self):
        """Book the chosen lines for the case, then close the window."""
        self.ensure_one()
        lines = self.line_ids.filtered('selected')
        if not lines:
            raise UserError(self.env._("Cochez « Choisir » sur le moment à réserver."))
        self.env['ofunero.room.booking'].create([{
            'case_id': self.case_id.id,
            'event_type': self.event_type,
            'room_id': line.room_id.id,
            'date_start': line.date_start,
            'date_end': line.date_end,
        } for line in lines])
        return {'type': 'ir.actions.act_window_close'}

    def _get_rooms(self):
        domain = Domain('location_id', '=', self.location_id.id) if self.location_id else Domain.TRUE
        return self.env['ofunero.room'].search(domain)

    def _get_free_slots(self):
        """Return the values of a line for each free period of each room, day by day.

        A period is kept when it is at least ``duration`` long, within the opening
        hours (``hour_from`` to ``hour_to``, user's time zone) and not past.
        """
        self.ensure_one()
        duration = timedelta(hours=self.duration)
        if not self.date_from or duration <= timedelta() or self.hour_to <= self.hour_from:
            return []
        rooms = self._get_rooms()
        if not rooms:
            return []
        tz = pytz.timezone(self.env.context.get('tz') or self.env.user.tz or 'UTC')
        days = [self.date_from + timedelta(days=n) for n in range(min(max(self.day_count, 1), MAX_DAYS))]

        def to_utc(day, hours):
            local = tz.localize(datetime.combine(day, time()) + timedelta(hours=hours))
            return local.astimezone(pytz.utc).replace(tzinfo=None)

        period_start, period_end = to_utc(days[0], self.hour_from), to_utc(days[-1], self.hour_to)
        max_padding = timedelta(minutes=max(rooms.mapped('preparation_time') or [0]))
        bookings = self.env['ofunero.room.booking'].search([
            ('state', '=', 'confirmed'), ('room_id', 'in', rooms.ids),
            ('date_start', '<', period_end + max_padding), ('date_end', '>', period_start - max_padding),
        ])
        now = fields.Datetime.now()
        slots = []
        for day in days:
            for room in rooms:
                padding = timedelta(minutes=room.preparation_time)
                start, end = max(to_utc(day, self.hour_from), now), to_utc(day, self.hour_to)
                busy = sorted(
                    (b.date_start - padding, b.date_end + padding)
                    for b in bookings if b.room_id == room)
                for busy_start, busy_end in busy + [(end, end)]:
                    free_end = min(busy_start, end)
                    if free_end - start >= duration:
                        slots.append({
                            'room_id': room.id,
                            'date_start': start,
                            'free_until': free_end,
                        })
                    start = max(start, busy_end)
                    if start >= end:
                        break
        slots.sort(key=lambda s: (s['date_start'], rooms.browse(s['room_id']).sequence, s['room_id']))
        return slots


class OfuneroRoomSlotFinderLine(models.TransientModel):
    _name = 'ofunero.room.slot.finder.line'
    _description = 'Moment libre dans une salle'
    _order = 'date_start, id'

    finder_id = fields.Many2one('ofunero.room.slot.finder', required=True, ondelete='cascade')
    room_id = fields.Many2one('ofunero.room', string='Salle', required=True, readonly=True)
    date_start = fields.Datetime(string='Début', required=True)
    date_end = fields.Datetime(string='Fin', compute='_compute_date_end', store=True, readonly=False)
    free_until = fields.Datetime(string='Libre jusqu\'à', readonly=True)
    free_label = fields.Char(string='Quand', compute='_compute_free_label')
    selected = fields.Boolean(string='Choisir')

    @api.depends('date_start', 'finder_id.duration')
    def _compute_date_end(self):
        for line in self:
            line.date_end = line.date_start and line.date_start + timedelta(hours=line.finder_id.duration)

    @api.depends('date_start', 'free_until')
    def _compute_free_label(self):
        Room = self.env['ofunero.room']
        for line in self:
            line.free_label = line.date_start and line.free_until and self.env._(
                "%(day)s, libre de %(start)s à %(end)s",
                day=format_date(self.env, fields.Datetime.context_timestamp(self, line.date_start).date(),
                                date_format='EEE d MMM'),
                start=Room._format_hour(line.date_start), end=Room._format_hour(line.free_until))

