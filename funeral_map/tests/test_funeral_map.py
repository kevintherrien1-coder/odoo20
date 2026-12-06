# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from odoo.fields import Command
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestFuneralMap(TransactionCase):

    def test_map_summary(self):
        self.env.user.tz = 'America/Toronto'
        place = self.env['res.partner'].create({
            'name': 'Hôpital test', 'is_funeral_location': True, 'funeral_location_type': 'hospital',
            'street': '1 rue Test', 'city': 'Magog', 'partner_latitude': 45.27, 'partner_longitude': -72.15})
        employee = self.env['hr.employee'].create({'name': 'Alice Test'})
        partner = self.env['res.partner'].create({'name': 'Gilles Défunt'})
        case = self.env['ofunero.funeral.case'].create({'partner_id': partner.id})
        booking = self.env['ofunero.room.booking'].create({
            'event_type': 'transfer', 'location_id': place.id, 'case_id': case.id,
            'date_start': '2026-12-10 14:30:00', 'date_end': '2026-12-10 15:30:00',
            'shift_ids': [
                Command.create({'resource_type': 'employee', 'employee_id': employee.id}),
                Command.create({'resource_type': 'employee'}),
                Command.create({'resource_type': 'vehicle'}),
            ],
        })
        summary = booking.map_summary.split('\n')
        self.assertIn('Heure : 10 décembre 2026, 9 h 30', summary)
        self.assertIn('Lieu : Hôpital test – 1 rue Test, Magog', summary)
        self.assertIn('Véhicule : 1 à combler', summary)
        self.assertIn('Équipe : Alice Test, 1 à combler', summary)
        self.assertEqual(booking.location_latitude, 45.27)

    def test_default_position_falls_back_on_our_place(self):
        self.env.company.partner_id.write({'partner_latitude': 0, 'partner_longitude': 0})
        self.env['res.partner'].search([('is_internal_location', '=', True)]).write({'is_internal_location': False})
        self.env['res.partner'].create({
            'name': 'Salon test', 'is_funeral_location': True, 'is_internal_location': True,
            'partner_latitude': 45.27, 'partner_longitude': -72.15})
        self.assertEqual(self.env.user.get_default_leaflet_position('ofunero.room.booking'),
                         {'lat': 45.27, 'lng': -72.15})
