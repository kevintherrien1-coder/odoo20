# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from datetime import datetime, timedelta

from odoo.fields import Command
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestFuneralTimeline(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        project_template = cls.env['project.project'].create({'name': 'Dossier test', 'is_template': True})
        template = cls.env['project.task'].create({
            'name': 'Avis au journal', 'is_template': True,
            'deadline_reference': 'ceremony', 'deadline_offset': 2, 'deadline_direction': 'before'})
        product = cls.env['product.product'].create({
            'name': 'Avis test', 'type': 'service', 'service_tracking': 'task_in_project',
            'project_template_id': project_template.id, 'task_template_id': template.id})
        partner = cls.env['res.partner'].create({'name': 'Gilles Défunt'})
        cls.case = cls.env['ofunero.funeral.case'].create({'partner_id': partner.id})
        order = cls.env['sale.order'].create({
            'partner_id': partner.id, 'case_id': cls.case.id,
            'order_line': [Command.create({'product_id': product.id})]})
        order.action_confirm()
        cls.task = cls.case.task_ids

    def test_planned_dates_follow_the_deadline(self):
        task = self.task
        self.assertEqual(task.planned_date_start, task.create_date.replace(second=0, microsecond=0))
        self.assertEqual(task.planned_date_end, task.planned_date_start + timedelta(hours=1))
        self.env['ofunero.room.booking'].create({
            'name': 'Cérémonie', 'case_id': self.case.id, 'event_type': 'funeral',
            'date_start': datetime(2027, 1, 12, 15, 0), 'date_end': datetime(2027, 1, 12, 16, 0)})
        self.assertEqual(task.date_deadline, datetime(2027, 1, 10, 15, 0))
        self.assertEqual(task.planned_date_end, datetime(2027, 1, 10, 15, 0))

    def test_moved_bar_is_kept(self):
        task = self.task
        task.planned_date_end = datetime(2027, 1, 5, 12, 0)
        self.env['ofunero.room.booking'].create({
            'name': 'Cérémonie', 'case_id': self.case.id, 'event_type': 'funeral',
            'date_start': datetime(2027, 1, 12, 15, 0), 'date_end': datetime(2027, 1, 12, 16, 0)})
        self.assertEqual(task.planned_date_end, datetime(2027, 1, 5, 12, 0))
