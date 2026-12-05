from odoo import api, fields, models


class OfuneroFuneralCase(models.Model):
    _inherit = 'ofunero.funeral.case'

    operation_ids = fields.One2many('ofunero.room.booking', 'case_id', string='Opérations')
    room_booking_count = fields.Integer(string='Nombre de réservations', compute='_compute_room_booking_count')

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
        # No domain: every booking is shown, to see which rooms are free.
        self.ensure_one()
        action = self.env['ir.actions.actions']._for_xml_id('funeral_room.ofunero_room_booking_action')
        action['context'] = {'search_default_filter_confirmed': 1, 'default_case_id': self.id}
        return action
