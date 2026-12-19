from odoo import api, fields, models


class OfuneroFuneralCase(models.Model):
    _inherit = 'ofunero.funeral.case'

    operation_ids = fields.One2many('ofunero.room.booking', 'case_id', string='Opérations')
    room_booking_count = fields.Integer(string='Nombre de réservations', compute='_compute_room_booking_count')
    # Read from the ceremony in Services, so that there is one place to enter it; still
    # editable for a case without a ceremony booked here (church, other funeral home).
    funeral_date = fields.Datetime(compute='_compute_funeral_date_place', store=True, readonly=False)
    funeral_place = fields.Char(compute='_compute_funeral_date_place', store=True, readonly=False)

    def _get_ceremony(self):
        self.ensure_one()
        ceremonies = self.operation_ids.filtered(
            lambda b: b.state != 'cancelled' and b.event_type == 'funeral' and b.date_start)
        return ceremonies.sorted('date_start')[:1]

    @api.depends('operation_ids.event_type', 'operation_ids.state', 'operation_ids.date_start',
                 'operation_ids.location_id', 'operation_ids.room_id')
    def _compute_funeral_date_place(self):
        for case in self:
            ceremony = case._get_ceremony()
            if ceremony:
                case.funeral_date = ceremony.date_start
                case.funeral_place = ceremony.room_id.display_name or ceremony.location_id.name or case.funeral_place
            else:
                case.funeral_date = case.funeral_date
                case.funeral_place = case.funeral_place

    @api.model
    def _cron_advance_stage(self):
        """Move cases along with their operations, never backwards nor to Closed.

        Arrangements -> Service once the first exposition or ceremony has started;
        Service -> Disposition once the last one has ended.
        """
        now = fields.Datetime.now()
        cases = self.search([('stage', 'in', ('arrangements', 'service'))])
        for case in cases:
            services = case.operation_ids.filtered(
                lambda b: b.state != 'cancelled' and b.event_type in ('visitation', 'funeral') and b.date_start)
            if not services:
                continue
            last_end = max(b.date_end or b.date_start for b in services)
            if last_end <= now:
                case.stage = 'disposition'
            elif case.stage == 'arrangements' and min(services.mapped('date_start')) <= now:
                case.stage = 'service'

    @api.depends('operation_ids.state', 'operation_ids.room_id')
    def _compute_room_booking_count(self):
        counts = dict(self.env['ofunero.room.booking']._read_group(
            domain=[('case_id', 'in', self.ids), ('state', '=', 'confirmed'), ('room_id', '!=', False)],
            groupby=['case_id'],
            aggregates=['__count'],
        ))
        for case in self:
            case.room_booking_count = counts.get(case, 0)

    def action_view_room_calendar(self):
        # No case domain: every room booking is shown, to see which rooms are free. A click
        # on a free slot books it for this case.
        self.ensure_one()
        action = self.env['ir.actions.actions']._for_xml_id('funeral_room.ofunero_room_booking_action')
        action['name'] = action['display_name'] = self.env._("Disponibilités des salles")
        action['context'] = {
            'search_default_filter_confirmed': 1,
            'search_default_filter_with_room': 1,
            'default_case_id': self.id,
        }
        booking = self._get_calendar_booking()
        if booking:
            action['context']['initial_date'] = fields.Datetime.to_string(booking.date_start)
        return action

    def _get_calendar_booking(self):
        """Room booking the calendar opens on: the next one, or the last one once all are over."""
        self.ensure_one()
        bookings = self.operation_ids.filtered(
            lambda b: b.state == 'confirmed' and b.room_id and b.date_start).sorted('date_start')
        now = fields.Datetime.now()
        upcoming = bookings.filtered(lambda b: (b.date_end or b.date_start) >= now)
        return upcoming[:1] or bookings[-1:]

    def action_find_room_slot(self):
        # "When could the ceremony be?": free periods of every room, day by day.
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._("Trouver un moment"),
            'res_model': 'ofunero.room.slot.finder',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_case_id': self.id, 'dialog_size': 'extra-large'},
        }
