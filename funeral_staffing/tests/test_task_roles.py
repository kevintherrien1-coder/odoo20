from datetime import timedelta

from odoo import fields
from odoo.fields import Command
from odoo.tests import tagged

from odoo.addons.funeral_prearrangement.tests.common import PrearrangementCommon


@tagged('post_install', '-at_install')
class TestTaskRoles(PrearrangementCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.counselor_role = cls.env.ref('funeral_staffing.role_counselor')
        cls.driver_role = cls.env.ref('funeral_staffing.role_driver')
        project_template = cls.env['project.project'].create({'name': 'Dossier', 'is_template': True})
        cls.task_template = cls.env['project.task'].create({
            'name': 'Exposition', 'is_template': True, 'project_id': False,
            'booking_event_type': 'visitation', 'staff_role_id': cls.counselor_role.id, 'auto_close': 'booking',
        })
        cls.service.write({
            'service_tracking': 'task_in_project',
            'project_template_id': project_template.id,
            'task_template_id': cls.task_template.id,
        })
        cls.advisor = cls.env['res.users'].create({
            'name': 'Conseillère', 'login': 'conseillere.roles',
            'group_ids': [Command.set([cls.env.ref('project.group_project_user').id])],
        })
        cls.partner = cls.env['res.partner'].create({'name': 'Défunt rôles'})

    def _confirmed_case(self):
        case = self.env['ofunero.funeral.case'].create({
            'partner_id': self.partner.id, 'case_type': 'at_need', 'user_id': self.advisor.id})
        order = self.env['sale.order'].create({
            'partner_id': self.partner.id, 'case_id': case.id,
            'order_line': [Command.create({'product_id': self.service.id})],
        })
        order.action_confirm()
        return case, case.task_ids.filtered(lambda t: not t.parent_id)

    def test_advisor_task_goes_to_case_advisor(self):
        case, task = self._confirmed_case()
        self.assertEqual(task.staff_role_id, self.counselor_role)
        self.assertEqual(task.user_ids, self.advisor)

    def test_other_role_waits_to_be_taken(self):
        self.task_template.staff_role_id = self.driver_role
        case, task = self._confirmed_case()
        self.assertFalse(task.user_ids)
        self.env['hr.employee'].create({
            'name': 'Chauffeur', 'user_id': self.advisor.id, 'funeral_role_ids': [Command.set(self.driver_role.ids)]})
        self.env.flush_all()
        items = self.env['ofunero.work.item'].with_user(self.advisor).search(
            [('to_take', '=', True), ('task_id', '=', task.id)])
        self.assertEqual(len(items), 1)

    def test_task_closes_when_its_operation_ends(self):
        case, task = self._confirmed_case()
        now = fields.Datetime.now()
        booking = self.env['ofunero.room.booking'].create({
            'name': 'Exposition', 'case_id': case.id, 'event_type': 'visitation', 'task_id': task.id,
            'date_start': now - timedelta(hours=1), 'date_end': now + timedelta(hours=2),
        })
        self.env['project.task']._cron_auto_close_bookings()
        self.assertEqual(task.state, '01_in_progress')
        booking.date_end = now - timedelta(minutes=1)
        self.env['project.task']._cron_auto_close_bookings()
        self.assertEqual(task.state, '1_done')

    def test_transfer_task_closes_when_marked_done(self):
        self.task_template.write({'booking_event_type': 'transfer', 'staff_role_id': self.driver_role.id})
        case, task = self._confirmed_case()
        transfer = self.env['ofunero.room.booking'].create({
            'name': 'Transfert', 'case_id': case.id, 'event_type': 'transfer',
            'date_start': fields.Datetime.now() - timedelta(days=1),
        })
        self.env['project.task']._cron_auto_close_bookings()
        self.assertEqual(task.state, '01_in_progress', "a transfer is over only when marked done")
        transfer.action_mark_done()
        self.assertEqual(task.state, '1_done')

    def test_task_closes_when_obituary_is_published(self):
        self.task_template.write({'booking_event_type': False, 'auto_close': 'obituary'})
        case, task = self._confirmed_case()
        case.obituary_published = True
        self.assertEqual(task.state, '1_done')
