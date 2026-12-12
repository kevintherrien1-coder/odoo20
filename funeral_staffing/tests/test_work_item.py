from odoo.fields import Command
from odoo.tests import TransactionCase, new_test_user, tagged


@tagged('post_install', '-at_install')
class TestWorkItem(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.ann = new_test_user(cls.env, login='board_ann', groups='project.group_project_user')
        cls.ben = new_test_user(cls.env, login='board_ben', groups='project.group_project_user')
        cls.driver_role = cls.env['ofunero.staff.role'].create({'name': 'Chauffeur tableau'})
        cls.driver = cls.env['hr.employee'].create({
            'name': 'Chauffeur tableau', 'user_id': cls.ben.id, 'funeral_role_ids': [Command.set(cls.driver_role.ids)]})
        partner = cls.env['res.partner'].create({'name': 'Défunt tableau'})
        cls.case = cls.env['ofunero.funeral.case'].create({'partner_id': partner.id})
        project = cls.env['project.project'].create({'name': 'Dossier tableau', 'case_id': cls.case.id})
        Task = cls.env['project.task']
        cls.task_two = Task.create({
            'name': 'Deux assignés', 'project_id': project.id, 'user_ids': [Command.set((cls.ann | cls.ben).ids)],
            'date_deadline': '2026-12-12 15:00:00'})
        cls.task_none = Task.create({'name': 'Sans assigné', 'project_id': project.id, 'user_ids': False})
        cls.task_done = Task.create({'name': 'Fermée', 'project_id': project.id, 'state': '1_done'})
        cls.place = cls.env['res.partner'].create({
            'name': 'Hôpital tableau', 'is_funeral_location': True, 'funeral_location_type': 'hospital'})
        Booking = cls.env['ofunero.room.booking']
        cls.transfer = Booking.create({
            'name': 'Transfert tableau', 'event_type': 'transfer', 'case_id': cls.case.id,
            'location_id': cls.place.id, 'date_start': '2026-12-12 14:00:00', 'date_end': '2026-12-12 15:00:00',
            'shift_ids': [
                Command.create({'role_id': cls.driver_role.id, 'employee_id': cls.driver.id}),
                Command.create({'role_id': cls.driver_role.id}),
            ]})
        cls.ceremony = Booking.create({
            'name': 'Cérémonie tableau', 'event_type': 'funeral', 'case_id': cls.case.id, 'user_id': cls.ann.id,
            'location_id': cls.place.id, 'date_start': '2026-12-13 14:00:00'})
        cls.cancelled = Booking.create({
            'name': 'Annulée tableau', 'event_type': 'funeral', 'case_id': cls.case.id,
            'location_id': cls.place.id, 'date_start': '2026-12-13 16:00:00'})
        cls.cancelled.state = 'cancelled'
        cls.env.flush_all()
        cls.items = cls.env['ofunero.work.item'].search([('case_id', '=', cls.case.id)])

    def test_task_lines(self):
        two = self.items.filtered(lambda i: i.task_id == self.task_two)
        self.assertEqual(two.user_id, self.ann | self.ben)
        self.assertEqual(len(two), 2)
        self.assertTrue(all(i.item_type == 'task' for i in two))
        none = self.items.filtered(lambda i: i.task_id == self.task_none)
        self.assertEqual(len(none), 1)
        self.assertFalse(none.user_id)
        self.assertNotIn(self.task_done, self.items.task_id)

    def test_operation_lines(self):
        transfer = self.items.filtered(lambda i: i.booking_id == self.transfer)
        self.assertEqual(len(transfer), 2)
        self.assertEqual(set(transfer.mapped('item_type')), {'transfer'})
        filled = transfer.filtered('employee_id')
        self.assertEqual(filled.user_id, self.ben)
        self.assertFalse(filled.open_slot)
        empty = transfer - filled
        self.assertTrue(empty.open_slot)
        self.assertFalse(empty.user_id)
        ceremony = self.items.filtered(lambda i: i.booking_id == self.ceremony)
        self.assertEqual(len(ceremony), 1)
        self.assertEqual(ceremony.item_type, 'operation')
        self.assertEqual(ceremony.user_id, self.ann)
        self.assertNotIn(self.cancelled, self.items.booking_id)
        self.assertEqual(len(self.items), 6)
        self.assertEqual(len(set(self.items.ids)), 6)

    def test_open_source(self):
        task_line = self.items.filtered(lambda i: i.task_id == self.task_none)
        action = task_line.action_open_source()
        self.assertEqual((action['res_model'], action['res_id']), ('project.task', self.task_none.id))
        shift_line = self.items.filtered(lambda i: i.booking_id == self.transfer)[0]
        action = shift_line.action_open_source()
        self.assertEqual((action['res_model'], action['res_id']), ('ofunero.room.booking', self.transfer.id))

    def test_project_user_can_read(self):
        items = self.env['ofunero.work.item'].with_user(self.ann).search([('case_id', '=', self.case.id)])
        self.assertEqual(len(items), 6)
        items.read(['name', 'user_id', 'is_late'])
