from odoo.exceptions import ValidationError
from odoo.fields import Command
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestFuneralStaffing(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.bearer = cls.env['ofunero.staff.role'].create({'name': 'Porteur test'})
        cls.reception = cls.env['ofunero.staff.role'].create({'name': 'Accueil test'})
        cls.alice = cls.env['hr.employee'].create({'name': 'Alice Test', 'funeral_role_ids': [Command.set(cls.reception.ids)]})
        cls.bob = cls.env['hr.employee'].create({'name': 'Bob Test', 'funeral_role_ids': [Command.set(cls.bearer.ids)]})
        brand = cls.env['fleet.vehicle.model.brand'].create({'name': 'Marque test'})
        cls.hearse_category = cls.env['fleet.vehicle.model.category'].create({'name': 'Corbillard test'})
        model = cls.env['fleet.vehicle.model'].create({
            'name': 'Modèle test', 'brand_id': brand.id, 'category_id': cls.hearse_category.id})
        cls.hearse = cls.env['fleet.vehicle'].create({'model_id': model.id, 'license_plate': 'TEST 001'})

        task_template = cls.env['project.task'].create({
            'name': 'Cérémonie', 'is_template': True, 'booking_event_type': 'funeral'})
        project_template = cls.env['project.project'].create({'name': 'Dossier test', 'is_template': True})
        cls.product = cls.env['product.product'].create({
            'name': 'Cérémonie test', 'type': 'service', 'list_price': 100,
            'service_tracking': 'task_in_project',
            'project_template_id': project_template.id,
            'task_template_id': task_template.id,
            'staff_need_ids': [
                Command.create({'role_id': cls.bearer.id, 'quantity': 2, 'minutes_before': 30}),
                Command.create({'resource_type': 'vehicle', 'vehicle_category_id': cls.hearse_category.id,
                                'minutes_before': 60, 'minutes_after': 30}),
            ],
        })
        partner = cls.env['res.partner'].create({'name': 'Gilles Défunt'})
        case = cls.env['ofunero.funeral.case'].create({'partner_id': partner.id})
        order = cls.env['sale.order'].create({
            'partner_id': partner.id, 'case_id': case.id,
            'order_line': [Command.create({'product_id': cls.product.id})],
        })
        order.action_confirm()
        cls.case = case
        cls.task = case.task_ids.filtered(lambda t: not t.parent_id)

    def _plan(self, start='2026-12-10 14:00:00', end='2026-12-10 15:00:00'):
        context = self.task.action_plan_booking()['context']
        return self.env['ofunero.room.booking'].with_context(context).create({'date_start': start, 'date_end': end})

    def test_booking_from_task_creates_open_shifts(self):
        booking = self._plan()
        self.assertEqual(len(booking.shift_ids), 3)
        self.assertEqual(booking.open_shift_count, 3)
        bearers = booking.shift_ids.filtered(lambda s: s.role_id == self.bearer)
        self.assertEqual(len(bearers), 2)
        self.assertEqual(str(bearers[0].date_start), '2026-12-10 13:30:00')
        vehicle = booking.shift_ids.filtered(lambda s: s.resource_type == 'vehicle')
        self.assertEqual(str(vehicle.date_start), '2026-12-10 13:00:00')
        self.assertEqual(str(vehicle.date_end), '2026-12-10 15:30:00')
        self.assertEqual(vehicle.case_id, self.case)

    def test_shifts_follow_the_booking(self):
        booking = self._plan()
        booking.write({'date_start': '2026-12-11 10:00:00', 'date_end': '2026-12-11 11:00:00'})
        bearer = booking.shift_ids.filtered(lambda s: s.role_id == self.bearer)[0]
        self.assertEqual(str(bearer.date_start), '2026-12-11 09:30:00')

    def test_assign_and_refuse_double_booking(self):
        first = self._plan()
        shift = first.shift_ids.filtered(lambda s: s.role_id == self.bearer)[0]
        shift.employee_id = self.bob
        self.assertEqual(shift.state, 'assigned')
        first.shift_ids.filtered(lambda s: s.resource_type == 'vehicle').vehicle_id = self.hearse
        # Same employee twice on the same operation, or on an overlapping one: refused.
        with self.assertRaises(ValidationError):
            first.shift_ids.filtered(lambda s: s.role_id == self.bearer)[1].employee_id = self.bob
        second = self._plan('2026-12-10 15:15:00', '2026-12-10 16:00:00')
        with self.assertRaises(ValidationError):
            second.shift_ids.filtered(lambda s: s.resource_type == 'vehicle').vehicle_id = self.hearse
        with self.assertRaises(ValidationError):
            # The bearers arrive at 14:45, Bob is busy until 15:00.
            second.shift_ids.filtered(lambda s: s.role_id == self.bearer)[0].employee_id = self.bob
        # A cancelled operation frees its people and vehicles.
        first.action_cancel()
        second.shift_ids.filtered(lambda s: s.resource_type == 'vehicle').vehicle_id = self.hearse
        self.assertEqual(second.shift_ids.filtered(lambda s: s.resource_type == 'vehicle').state, 'assigned')

    def test_shift_needs_one_kind_of_resource(self):
        booking = self._plan()
        shift = booking.shift_ids.filtered(lambda s: s.role_id == self.bearer)[0]
        with self.assertRaises(ValidationError):
            shift.write({'vehicle_id': self.hearse.id})

    def test_manual_booking_has_no_shifts(self):
        booking = self.env['ofunero.room.booking'].create({
            'name': 'Réunion de famille', 'case_id': self.case.id, 'date_start': '2026-12-12 10:00:00', 'date_end': '2026-12-12 11:00:00'})
        self.assertFalse(booking.shift_ids)
        booking.shift_ids = [Command.create({'role_id': self.reception.id, 'employee_id': self.alice.id})]
        self.assertEqual(booking.shift_ids.state, 'assigned')
        self.assertEqual(booking.shift_ids.user_id, self.alice.user_id)
