from datetime import date, datetime, timedelta

from odoo.fields import Command
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestTaskDeadlines(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env.company.partner_id.tz = 'America/Toronto'
        project_template = cls.env['project.project'].create({'name': 'Dossier test', 'is_template': True})
        Task = cls.env['project.task']
        cls.visitation_template = Task.create({
            'name': 'Exposition', 'is_template': True, 'booking_event_type': 'visitation',
            'deadline_reference': 'start', 'deadline_offset': 2, 'deadline_unit': 'hours',
        })
        Task.create({
            'name': 'Installer le registre', 'is_template': True, 'parent_id': cls.visitation_template.id,
            'deadline_reference': 'own_booking', 'deadline_offset': 1, 'deadline_unit': 'hours',
            'deadline_direction': 'before',
        })
        cls.notice_template = Task.create({
            'name': 'Avis au journal', 'is_template': True,
            'deadline_reference': 'ceremony', 'deadline_offset': 2, 'deadline_direction': 'before',
        })
        cls.copies_template = Task.create({
            'name': "Copies de l'acte", 'is_template': True,
            'deadline_reference': 'death', 'deadline_offset': 7,
        })

        def product(name, template):
            return cls.env['product.product'].create({
                'name': name, 'type': 'service', 'service_tracking': 'task_in_project',
                'project_template_id': project_template.id, 'task_template_id': template.id})

        partner = cls.env['res.partner'].create({'name': 'Gilles Défunt'})
        cls.case = cls.env['ofunero.funeral.case'].create({'partner_id': partner.id})
        order = cls.env['sale.order'].create({
            'partner_id': partner.id, 'case_id': cls.case.id,
            'order_line': [Command.create({'product_id': product(name, template).id}) for name, template in (
                ('Exposition test', cls.visitation_template),
                ('Avis test', cls.notice_template),
                ('Copies test', cls.copies_template))],
        })
        order.action_confirm()
        tasks = cls.case.task_ids
        cls.visitation = tasks.filtered(lambda t: t.name == 'Exposition')
        cls.register = tasks.filtered(lambda t: t.name == 'Installer le registre')
        cls.notice = tasks.filtered(lambda t: t.name == 'Avis au journal')
        cls.copies = tasks.filtered(lambda t: t.name == "Copies de l'acte")

    def _book(self, event_type, start, task=None):
        return self.env['ofunero.room.booking'].create({
            'name': 'Opération', 'case_id': self.case.id, 'event_type': event_type, 'task_id': task.id if task else False,
            'date_start': start, 'date_end': start + timedelta(hours=2)})

    def test_deadline_from_task_creation(self):
        self.assertEqual(self.visitation.date_deadline, self.visitation.create_date.replace(second=0, microsecond=0) + timedelta(hours=2))
        self.assertTrue(self.visitation.deadline_auto)

    def test_no_reference_yet_means_no_deadline(self):
        self.assertFalse(self.notice.date_deadline)
        self.assertFalse(self.copies.date_deadline)
        self.assertFalse(self.register.date_deadline)

    def test_deadline_follows_the_ceremony(self):
        ceremony = self._book('funeral', datetime(2026, 12, 12, 15, 0))
        self.assertEqual(self.notice.date_deadline, datetime(2026, 12, 10, 15, 0))
        ceremony.date_start = datetime(2026, 12, 13, 15, 0)
        self.assertEqual(self.notice.date_deadline, datetime(2026, 12, 11, 15, 0))
        ceremony.action_cancel()
        self.assertFalse(self.notice.date_deadline)

    def test_subtask_counts_from_the_operation_of_its_task(self):
        self._book('visitation', datetime(2026, 12, 11, 23, 0), task=self.visitation)
        self.assertEqual(self.register.date_deadline, datetime(2026, 12, 11, 22, 0))

    def test_deadline_from_death_date(self):
        self.case.death_date = date(2026, 12, 5)
        # 9 h in Québec (UTC-5 in December), plus 7 days.
        self.assertEqual(self.copies.date_deadline, datetime(2026, 12, 12, 14, 0))

    def test_manual_deadline_is_kept(self):
        self.notice.date_deadline = datetime(2026, 12, 1, 12, 0)
        self.assertFalse(self.notice.deadline_auto)
        self._book('funeral', datetime(2026, 12, 12, 15, 0))
        self.assertEqual(self.notice.date_deadline, datetime(2026, 12, 1, 12, 0))
