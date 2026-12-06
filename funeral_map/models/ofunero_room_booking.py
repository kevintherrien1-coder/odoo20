# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from odoo import api, fields, models

from odoo.addons.funeral_deceased.controllers.obituary import format_date_fr, format_time_fr


class OfuneroRoomBooking(models.Model):
    _inherit = 'ofunero.room.booking'

    map_summary = fields.Text(string='Résumé pour la carte', compute='_compute_map_summary')

    @api.depends_context('tz')
    @api.depends('case_deceased_name', 'date_start', 'location_id', 'shift_ids.employee_id',
                 'shift_ids.vehicle_id', 'shift_ids.state', 'shift_ids.resource_type')
    def _compute_map_summary(self):
        for booking in self:
            lines = []
            if booking.case_deceased_name:
                lines.append(self.env._("Défunt(e) : %s", booking.case_deceased_name))
            if booking.date_start:
                start = fields.Datetime.context_timestamp(booking, booking.date_start)
                lines.append(self.env._("Heure : %(date)s, %(time)s", date=format_date_fr(start), time=format_time_fr(start)))
            location = booking.location_id
            if location:
                address = ', '.join(filter(None, [location.street, location.city]))
                lines.append(self.env._("Lieu : %s", ' – '.join(filter(None, [location.name, address]))))
            vehicles = booking.shift_ids.filtered(lambda s: s.resource_type == 'vehicle')
            if vehicles:
                lines.append(self.env._("Véhicule : %s", booking._map_resource_names(vehicles, 'vehicle_id')))
            team = booking.shift_ids.filtered(lambda s: s.resource_type == 'employee')
            if team:
                lines.append(self.env._("Équipe : %s", booking._map_resource_names(team, 'employee_id')))
            booking.map_summary = '\n'.join(lines)

    def _map_resource_names(self, shifts, field_name):
        names = shifts.mapped('%s.name' % field_name)
        open_count = len(shifts.filtered(lambda s: s.state == 'open'))
        if open_count:
            names.append(self.env._("%s à combler", open_count))
        return ', '.join(names)
