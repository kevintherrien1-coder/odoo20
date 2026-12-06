from odoo import api, fields, models
from odoo.fields import Command


class OfuneroRoomBooking(models.Model):
    _inherit = 'ofunero.room.booking'

    shift_ids = fields.One2many('ofunero.shift', 'booking_id', string='Personnel et véhicules')
    open_shift_count = fields.Integer(string='Postes à combler', compute='_compute_open_shift_count')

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
