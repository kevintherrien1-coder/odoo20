from odoo.fields import Command
from odoo.tests import tagged

from odoo.addons.funeral_prearrangement.tests.common import PrearrangementCommon


@tagged('post_install', '-at_install')
class TestFuneralProject(PrearrangementCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.project_template = cls.env['project.project'].create({
            'name': 'Dossier funéraire', 'is_template': True,
            'type_ids': [Command.create({'name': 'À faire'}), Command.create({'name': 'Fait'})],
        })
        cls.task_template = cls.env['project.task'].create({
            'name': 'Exposition', 'is_template': True, 'project_id': False,
            'booking_event_type': 'visitation',
            'user_ids': [Command.set(cls.env.user.ids)],
        })
        cls.env['project.task'].create({
            'name': 'Préparer le registre', 'is_template': True, 'parent_id': cls.task_template.id})
        cls.service.write({
            'service_tracking': 'task_in_project',
            'project_template_id': cls.project_template.id,
            'task_template_id': cls.task_template.id,
        })
        cls.partner = cls.env['res.partner'].create({'name': 'Gilles Défunt'})

    def _order(self, case_type):
        case = self.env['ofunero.funeral.case'].create({'partner_id': self.partner.id, 'case_type': case_type})
        return self.env['sale.order'].create({
            'partner_id': self.partner.id,
            'case_id': case.id,
            'order_line': [Command.create({'product_id': self.service.id}),
                           Command.create({'product_id': self.good.id})],
        })

    def test_at_need_contract_creates_case_project_and_tasks(self):
        order = self._order('at_need')
        order.action_confirm()
        case = order.case_id
        self.assertEqual(len(case.project_ids), 1)
        self.assertEqual(case.project_ids.name, f"{case.name} – Gilles Défunt")
        task = case.task_ids.filtered(lambda t: not t.parent_id)
        self.assertEqual(task.name, 'Exposition')
        self.assertEqual(task.child_ids.mapped('name'), ['Préparer le registre'])
        self.assertEqual(task.child_ids.case_id, case)
        self.assertEqual(case.open_task_count, 1)
        self.assertEqual(task.booking_event_type, 'visitation')

    def test_prearrangement_tasks_wait_for_the_death(self):
        order = self._order('prearrangement')
        order.action_confirm()
        case = order.case_id
        self.assertFalse(case.project_ids)
        self.assertFalse(case.task_ids)
        case.action_convert_to_at_need()
        self.assertEqual(len(case.project_ids), 1)
        self.assertEqual(case.task_ids.filtered(lambda t: not t.parent_id).name, 'Exposition')
        # Converting twice never duplicates the tasks.
        order.order_line._timesheet_service_generation()
        self.assertEqual(len(case.task_ids), 2)

    def test_plan_booking_from_task(self):
        order = self._order('at_need')
        order.action_confirm()
        task = order.case_id.task_ids.filtered(lambda t: not t.parent_id)
        context = task.action_plan_booking()['context']
        self.assertEqual(context['default_case_id'], order.case_id.id)
        self.assertEqual(context['default_event_type'], 'visitation')
        booking = self.env['ofunero.room.booking'].with_context(context).create({
            'date_start': '2026-12-10 18:00:00', 'date_end': '2026-12-10 21:00:00'})
        self.assertEqual(booking.task_id, task)
        self.assertEqual(booking.case_id, order.case_id)
        self.assertEqual(booking.name, 'Exposition')
        self.assertEqual(task.booking_count, 1)

    def test_new_employee_gets_project_access(self):
        employee = self.env['res.users'].create({'name': 'Nouvel employé', 'login': 'nouvel.employe.test'})
        self.assertTrue(employee.has_group('project.group_project_user'))
