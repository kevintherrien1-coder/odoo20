from datetime import datetime, time, timezone
from urllib.parse import urlencode

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.fields import Command, Domain


class OfuneroRoomBooking(models.Model):
    _inherit = 'ofunero.room.booking'

    shift_ids = fields.One2many('ofunero.shift', 'booking_id', string='Personnel et véhicules')
    open_shift_count = fields.Integer(string='Postes à combler', compute='_compute_open_shift_count')
    location_latitude = fields.Float(related='location_id.partner_latitude', string='Latitude du lieu')
    location_longitude = fields.Float(related='location_id.partner_longitude', string='Longitude du lieu')
    directions_url = fields.Char(string='Itinéraire', compute='_compute_directions_url')
    state = fields.Selection(
        selection_add=[('confirmed',), ('in_progress', 'En cours'), ('done', 'Complété')],
        ondelete={'in_progress': 'set confirmed', 'done': 'set confirmed'})
    in_progress_date = fields.Datetime(string='Parti le', readonly=True, copy=False)
    can_start = fields.Boolean(string='Peut être démarré', compute='_compute_can_mark_done')
    done_date = fields.Datetime(string='Complété le', readonly=True, copy=False)
    done_user_id = fields.Many2one('res.users', string='Complété par', readonly=True, copy=False)
    can_mark_done = fields.Boolean(string='Peut être complété', compute='_compute_can_mark_done')
    staff_names = fields.Char(string='Personnel', compute='_compute_staff_names')
    vehicle_names = fields.Char(string='Véhicule', compute='_compute_staff_names')
    is_late = fields.Boolean(
        string='En retard', compute='_compute_is_late', search='_search_is_late',
        help="Transfert encore à faire dont le jour est passé.")

    @api.depends('shift_ids.employee_id', 'shift_ids.vehicle_id', 'shift_ids.resource_type')
    def _compute_staff_names(self):
        for booking in self:
            shifts = booking.shift_ids
            booking.staff_names = ', '.join(shifts.filtered(lambda s: s.resource_type == 'employee').employee_id.mapped('name'))
            booking.vehicle_names = ', '.join(shifts.filtered(lambda s: s.resource_type == 'vehicle').vehicle_id.mapped('display_name'))

    @api.depends('state', 'event_type')
    def _compute_can_mark_done(self):
        for booking in self:
            is_transfer = booking.event_type == 'transfer'
            booking.can_start = is_transfer and booking.state == 'confirmed'
            booking.can_mark_done = is_transfer and booking.state in ('confirmed', 'in_progress')

    @api.model
    def _get_local_today_start(self):
        """Naive UTC datetime of midnight today, in the timezone of the user."""
        local_now = datetime.now(self.env.tz)
        midnight = datetime.combine(local_now.date(), time.min, tzinfo=self.env.tz)
        return midnight.astimezone(timezone.utc).replace(tzinfo=None)

    @api.depends_context('tz')
    @api.depends('state', 'event_type', 'date_start')
    def _compute_is_late(self):
        today_start = self._get_local_today_start()
        for booking in self:
            # A transfer under way is not late: the team is on it.
            booking.is_late = (booking.can_start and bool(booking.date_start)
                               and booking.date_start < today_start)

    def _search_is_late(self, operator, value):
        if operator != 'in':
            return NotImplemented
        late = Domain([
            ('state', '=', 'confirmed'),
            ('event_type', '=', 'transfer'),
            ('date_start', '<', self._get_local_today_start()),
        ])
        return late if True in value else ~late

    def action_start(self):
        """The team has left for the pick-up: the transfer is under way."""
        if not all(self.mapped('can_start')):
            raise UserError(self.env._("Seul un transfert réservé peut être mis en cours."))
        self._write_progress({'state': 'in_progress', 'in_progress_date': fields.Datetime.now()})
        return True

    def action_mark_done(self):
        """The deceased has been picked up: the transfer leaves the map of the day."""
        if not all(self.mapped('can_mark_done')):
            raise UserError(self.env._("Seul un transfert réservé peut être marqué comme complété."))
        self._write_progress({'state': 'done', 'done_date': fields.Datetime.now(), 'done_user_id': self.env.uid})
        self.env['project.task']._cron_auto_close_bookings(cases=self.case_id)
        return True

    def action_reopen(self):
        self.filtered(lambda b: b.state in ('in_progress', 'done'))._write_progress(
            {'state': 'confirmed', 'done_date': False, 'done_user_id': False, 'in_progress_date': False})
        return True

    def _write_progress(self, values):
        """Move the transfers along: the team on the road may only read the
        bookings (roles of ofunero_roles), yet it says where the transfer stands."""
        self.check_access('read')
        # sudo: only the progress fields above, on bookings the user can read.
        self.sudo().write(values)

    @api.depends('location_id.partner_latitude', 'location_id.partner_longitude', 'location_id.contact_address')
    def _compute_directions_url(self):
        for booking in self:
            location = booking.location_id
            if location.partner_latitude or location.partner_longitude:
                destination = '%s,%s' % (location.partner_latitude, location.partner_longitude)
            else:
                destination = ', '.join(filter(None, [
                    location.street, location.city, location.state_id.name, location.zip, location.country_id.name]))
            booking.directions_url = destination and 'https://www.google.com/maps/dir/?%s' % urlencode(
                {'api': 1, 'destination': destination})

    def action_open_directions(self):
        """Route from where the phone is to the place of the booking, in Google Maps."""
        self.ensure_one()
        return {'type': 'ir.actions.act_url', 'url': self.directions_url, 'target': 'new'}

    @api.depends('shift_ids.state')
    def _compute_open_shift_count(self):
        for booking in self:
            booking.open_shift_count = len(booking.shift_ids.filtered(lambda s: s.state == 'open'))

    @api.model_create_multi
    def create(self, vals_list):
        bookings = super().create(vals_list)
        # A booking planned from a task of the contract gets the shifts its item needs.
        for booking in bookings.filtered(lambda b: b.task_id and not b.shift_ids):
            booking._add_item_shifts()
        return bookings

    def _get_staff_needs(self):
        self.ensure_one()
        return self.task_id.sudo().sale_line_id.product_id.product_tmpl_id.staff_need_ids

    def _add_item_shifts(self):
        for booking in self:
            values = [vals for need in booking._get_staff_needs() for vals in need._prepare_shift_values(booking)]
            if values:
                booking.shift_ids = [Command.create(vals) for vals in values]

    def action_add_item_shifts(self):
        """Add again the shifts asked by the item of the task (button)."""
        self._add_item_shifts()
        return True
