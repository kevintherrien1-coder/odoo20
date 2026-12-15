from datetime import timedelta

from odoo import fields
from odoo.fields import Command
from odoo.tests import TransactionCase, new_test_user, tagged
from odoo.tools.safe_eval import safe_eval


@tagged('post_install', '-at_install')
class TestWorkItem(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.ann = new_test_user(cls.env, login='board_ann', groups='project.group_project_user', tz='America/Toronto')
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
        # Upcoming operations, relative to now: a past one leaves the board.
        tomorrow = fields.Datetime.now().replace(minute=0, second=0, microsecond=0) + timedelta(days=1)
        cls.place = cls.env['res.partner'].create({
            'name': 'Hôpital tableau', 'is_funeral_location': True, 'funeral_location_type': 'hospital'})
        Booking = cls.env['ofunero.room.booking']
        cls.transfer = Booking.create({
            'name': 'Transfert tableau', 'event_type': 'transfer', 'case_id': cls.case.id,
            'location_id': cls.place.id, 'date_start': tomorrow, 'date_end': tomorrow + timedelta(hours=1),
            'shift_ids': [
                Command.create({'role_id': cls.driver_role.id, 'employee_id': cls.driver.id}),
                Command.create({'role_id': cls.driver_role.id}),
            ]})
        cls.ceremony = Booking.create({
            'name': 'Cérémonie tableau', 'event_type': 'funeral', 'case_id': cls.case.id, 'user_id': cls.ann.id,
            'location_id': cls.place.id, 'date_start': tomorrow + timedelta(hours=2)})
        cls.cancelled = Booking.create({
            'name': 'Annulée tableau', 'event_type': 'funeral', 'case_id': cls.case.id,
            'location_id': cls.place.id, 'date_start': tomorrow + timedelta(hours=4)})
        cls.cancelled.state = 'cancelled'
        cls.case_reminder = cls.case.activity_schedule(
            'mail.mail_activity_data_todo', summary='Rappel du dossier', user_id=cls.ann.id)
        order = cls.env['sale.order'].create({'partner_id': partner.id, 'case_id': cls.case.id})
        cls.order_reminder = order.activity_schedule(
            'mail.mail_activity_data_todo', summary='Rappel du contrat', user_id=cls.ben.id)
        cls.other_reminder = partner.activity_schedule(
            'mail.mail_activity_data_todo', summary='Rappel hors dossier', user_id=cls.ann.id)
        cls.env.flush_all()
        all_items = cls.env['ofunero.work.item'].search([('case_id', '=', cls.case.id)])
        cls.items = all_items.filtered(lambda i: i.item_type != 'activity')
        cls.reminders = all_items.filtered(lambda i: i.item_type == 'activity')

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

    def test_past_operation_leaves_the_board(self):
        """An exposition of a past day is not late, it is gone; a forgotten transfer stays, late."""
        Booking = self.env['ofunero.room.booking']
        past = Booking.create({
            'name': 'Exposition passée', 'event_type': 'visitation', 'case_id': self.case.id,
            'location_id': self.place.id, 'date_start': '2020-01-01 18:00:00', 'date_end': '2020-01-01 21:00:00'})
        old_transfer = Booking.create({
            'name': 'Transfert oublié', 'event_type': 'transfer', 'case_id': self.case.id,
            'location_id': self.place.id, 'date_start': '2020-01-01 10:00:00', 'date_end': '2020-01-01 11:00:00'})
        self.env.flush_all()
        items = self.env['ofunero.work.item'].search([('case_id', '=', self.case.id)])
        self.assertNotIn(past, items.booking_id)
        self.assertTrue(items.filtered(lambda i: i.booking_id == old_transfer).is_late)
        self.assertFalse(items.filtered(lambda i: i.booking_id == self.ceremony).is_late)

    def test_case_advisor_answers_for_operations(self):
        partner = self.env['res.partner'].create({'name': 'Défunt conseiller'})
        case = self.env['ofunero.funeral.case'].create({'partner_id': partner.id, 'user_id': self.ann.id})
        booking = self.env['ofunero.room.booking'].create({
            'name': 'Exposition', 'event_type': 'visitation', 'case_id': case.id, 'location_id': self.place.id,
            'date_start': '2030-01-01 18:00:00', 'date_end': '2030-01-01 21:00:00'})
        self.assertEqual(booking.user_id, self.ann)
        # A line created by OdooBot (cron, import) falls to the advisor on the board.
        booking.user_id = self.env.ref('base.user_root')
        self.env.flush_all()
        line = self.env['ofunero.work.item'].search([('booking_id', '=', booking.id)])
        self.assertEqual(line.user_id, self.ann)

    def test_when_label(self):
        reminder = self.reminders.filtered(lambda i: i.activity_id == self.order_reminder)
        self.assertNotIn(' h ', reminder.with_context(tz='America/Toronto').when, "A reminder has no hour.")
        transfer = self.items.filtered(lambda i: i.booking_id == self.transfer)[0]
        self.assertIn(' h ', transfer.with_context(tz='America/Toronto').when)

    def test_open_source(self):
        task_line = self.items.filtered(lambda i: i.task_id == self.task_none)
        action = task_line.action_open_source()
        self.assertEqual((action['res_model'], action['res_id']), ('project.task', self.task_none.id))
        shift_line = self.items.filtered(lambda i: i.booking_id == self.transfer)[0]
        action = shift_line.action_open_source()
        self.assertEqual((action['res_model'], action['res_id']), ('ofunero.room.booking', self.transfer.id))

    def test_project_user_can_read(self):
        items = self.env['ofunero.work.item'].with_user(self.ann).search(
            [('case_id', '=', self.case.id), ('item_type', '!=', 'activity')])
        self.assertEqual(len(items), 6)
        items.read(['name', 'user_id', 'is_late'])

    def test_reminders(self):
        case_line = self.reminders.filtered(lambda i: i.activity_id == self.case_reminder)
        self.assertEqual((case_line.name, case_line.user_id), ('Rappel du dossier', self.ann))
        self.assertFalse(case_line.is_late, "a reminder due today is not late yet")
        # Midnight of the due date for its user (Toronto), not midnight UTC shown the day before.
        self.assertEqual(case_line.date.hour, 5)
        order_line = self.reminders.filtered(lambda i: i.activity_id == self.order_reminder)
        self.assertEqual(order_line.user_id, self.ben)
        self.assertEqual(order_line.case_id, self.case)
        self.assertNotIn(self.other_reminder, self.reminders.activity_id)
        # A reminder outside the cases is on the board of its user only.
        WorkItem = self.env['ofunero.work.item']
        own = [('activity_id', '=', self.other_reminder.id)]
        self.assertEqual(WorkItem.with_user(self.ann).search(own).user_id, self.ann)
        self.assertFalse(WorkItem.with_user(self.ben).search(own))
        action = order_line.action_open_source()
        self.assertEqual((action['res_model'], action['res_id']), ('sale.order', self.order_reminder.res_id))
        self.case_reminder.date_deadline = '2026-01-01'
        self.env.flush_all()
        self.env.invalidate_all()
        self.assertTrue(self.env['ofunero.work.item'].browse(case_line.id).is_late)
        case_line.with_user(self.ann).action_activity_done()
        self.env.flush_all()
        remaining = self.env['ofunero.work.item'].search([('case_id', '=', self.case.id), ('item_type', '=', 'activity')])
        self.assertNotIn(self.case_reminder, remaining.activity_id)

    def test_board_actions(self):
        """My board opens on my late or today items; the other one shows everyone by owner."""
        mine = self.env['ir.actions.actions']._for_xml_id('funeral_staffing.ofunero_work_item_action')
        context = safe_eval(mine['context'])
        self.assertTrue(context['search_default_filter_mine'])
        self.assertTrue(context['search_default_filter_late'] and context['search_default_filter_today'])
        everyone = self.env['ir.actions.actions']._for_xml_id('funeral_staffing.ofunero_work_item_action_all')
        context = safe_eval(everyone['context'])
        self.assertNotIn('search_default_filter_mine', context)
        self.assertTrue(context['search_default_groupby_user'])
