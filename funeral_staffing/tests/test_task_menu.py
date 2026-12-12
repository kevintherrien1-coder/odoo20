from odoo.tests import TransactionCase, tagged
from odoo.tools.safe_eval import safe_eval

ACTIONS = (
    'funeral_staffing.project_task_action_funeral_mine',
    'funeral_staffing.project_task_action_funeral_all',
    'funeral_staffing.project_task_action_funeral_unassigned',
)


@tagged('post_install', '-at_install')
class TestTaskMenu(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        partner = cls.env['res.partner'].create({'name': 'Défunt menu tâches'})
        case = cls.env['ofunero.funeral.case'].create({'partner_id': partner.id})
        case_project = cls.env['project.project'].create({'name': 'Dossier menu', 'case_id': case.id})
        other_project = cls.env['project.project'].create({'name': 'Projet sans dossier'})
        cls.case_task = cls.env['project.task'].create({'name': 'Tâche du dossier', 'project_id': case_project.id})
        cls.other_task = cls.env['project.task'].create({'name': 'Tâche hors dossier', 'project_id': other_project.id})
        cls.template_task = cls.env['project.task'].create({
            'name': 'Modèle dans le dossier', 'project_id': case_project.id, 'is_template': True})

    def test_actions_only_show_case_tasks(self):
        for xmlid in ACTIONS:
            action = self.env['ir.actions.actions']._for_xml_id(xmlid)
            self.assertEqual(action['res_model'], 'project.task')
            self.assertEqual(
                {mode for _view, mode in action['views']}, {'kanban', 'list', 'calendar', 'form'}, xmlid)
            context = safe_eval(action['context'], {'uid': self.env.uid})
            self.assertTrue(context.get('search_default_open_tasks'), xmlid)
            tasks = self.env['project.task'].search(safe_eval(action['domain'], {'uid': self.env.uid}))
            self.assertIn(self.case_task, tasks, xmlid)
            self.assertNotIn(self.other_task, tasks, xmlid)
            self.assertNotIn(self.template_task, tasks, xmlid)

    def test_views_load(self):
        Task = self.env['project.task']
        for xmlid in ('project_task_view_kanban_staffing', 'project_task_view_list_staffing',
                      'project_task_view_calendar_staffing'):
            view = self.env.ref(f'funeral_staffing.{xmlid}')
            arch = Task.get_views([(view.id, view.type)])['views'][view.type]['arch']
            self.assertIn('case_id', arch, xmlid)
