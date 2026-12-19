from ast import literal_eval

from lxml import etree

from odoo.fields import Command
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestOfuneroMenus(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()

        def user(login, group):
            return cls.env['res.users'].create({
                'name': login, 'login': login,
                'group_ids': [Command.set([cls.env.ref(group).id])],
            })
        cls.employee = user('ofunero_employee', 'ofunero_roles.group_employee')
        cls.advisor = user('ofunero_advisor', 'ofunero_roles.group_advisor')
        cls.manager = user('ofunero_manager', 'ofunero_roles.group_manager')

    def _roots(self, user):
        return self.env['ir.ui.menu'].with_user(user).get_user_roots()

    def test_employee_lands_on_my_day(self):
        roots = self._roots(self.employee)
        self.assertEqual(roots[:1], self.env.ref('funeral_room.ofunero_room_menu_root'),
                         "Ma journée is the first app, so the web client opens it at login")
        self.assertEqual(self.env.ref('funeral_room.ofunero_room_menu_root').name, 'Ma journée')

    def test_employee_sees_only_my_day(self):
        roots = self._roots(self.employee)
        hidden = ['ofunero_roles.menu_families_root', 'ofunero_roles.menu_settings_root',
                  'mail.menu_root_discuss', 'project.menu_main_pm', 'sale.sale_menu_root',
                  'hr.menu_hr_root', 'base.menu_management', 'funeral_trust.menu_funeral_trust_root']
        for xmlid in hidden:
            self.assertNotIn(self.env.ref(xmlid), roots, xmlid)
        visible = self.env['ir.ui.menu'].with_user(self.employee)._visible_menu_ids()
        self.assertNotIn(self.env.ref('funeral_staffing.ofunero_task_menu_root').id, visible)

    def test_advisor_sees_families(self):
        roots = self._roots(self.advisor)
        self.assertIn(self.env.ref('ofunero_roles.menu_families_root'), roots)
        self.assertIn(self.env.ref('funeral_trust.menu_funeral_trust_root'), roots)
        self.assertNotIn(self.env.ref('ofunero_roles.menu_settings_root'), roots)
        self.assertNotIn(self.env.ref('mail.menu_root_discuss'), roots)

    def test_manager_sees_settings_and_odoo_apps(self):
        roots = self._roots(self.manager)
        for xmlid in ['ofunero_roles.menu_settings_root', 'mail.menu_root_discuss', 'sale.sale_menu_root']:
            self.assertIn(self.env.ref(xmlid), roots, xmlid)
        self.assertNotIn(self.env.ref('base.menu_management'), roots)

    def test_accounting_is_for_the_direction_only(self):
        accounting = ['account.group_account_user', 'account.group_account_manager']
        for group in accounting:
            self.assertTrue(self.manager.has_group(group), group)
        for user in (self.employee, self.advisor):
            for group in accounting + ['account.group_account_invoice', 'account.group_account_readonly']:
                self.assertFalse(user.has_group(group), f'{user.name} {group}')
            self.assertNotIn(self.env.ref('account.menu_finance'), self._roots(user))
        self.assertIn(self.env.ref('account.menu_finance'), self._roots(self.manager))
        # Trusting a bank account stays a system right: protection against a forged account number.
        self.assertFalse(self.manager.has_group('account.group_validate_bank_account'))

    def test_todo_app_is_hidden(self):
        todo = self.env.ref('project_todo.menu_todo_todos', raise_if_not_found=False)
        if todo:
            self.assertFalse(todo.active)
            self.assertNotIn(todo, self._roots(self.manager))

    def test_my_day_keeps_its_submenus(self):
        my_day = self.env.ref('funeral_room.ofunero_room_menu_root')
        self.assertEqual(self.env.ref('funeral_staffing.ofunero_task_menu_root').parent_id, my_day)
        self.assertEqual(self.env.ref('funeral_trust.menu_funeral_trust_root').name, 'Fidéicommis')

    def test_families_puts_daily_work_first(self):
        families = self.env.ref('ofunero_roles.menu_families_root')
        daily = ['funeral_deceased.ofunero_funeral_case_menu', 'ofunero_roles.menu_families_contract',
                 'ofunero_roles.menu_families_rooms', 'ofunero_roles.menu_families_prearrangement',
                 'funeral_condolences.ofunero_condolence_menu', 'ofunero_roles.menu_families_archive']
        self.assertEqual(families.child_id.sorted('sequence').ids, [self.env.ref(xmlid).id for xmlid in daily])

    def test_case_smart_buttons_by_daily_use(self):
        arch = self.env['ofunero.funeral.case'].with_user(self.manager).get_view(
            self.env.ref('funeral_deceased.ofunero_funeral_case_view_form').id, 'form')['arch']
        box = etree.fromstring(arch).find(".//div[@name='button_box']")
        names = [button.get('name') for button in box.findall('button')]
        self.assertEqual(names[:5], ['action_view_sale_orders', 'action_view_room_calendar',
                                     'action_view_tasks', 'action_open_obituary', 'action_open_family_portal'])

    def test_settings_hold_configuration_lists(self):
        settings = self.env.ref('ofunero_roles.menu_settings_root')
        for xmlid in ['funeral_family.ofunero_family_step_menu', 'funeral_meeting.ofunero_meeting_item_menu',
                      'funeral_forms.ofunero_form_type_menu', 'funeral_staffing.ofunero_vehicle_menu']:
            self.assertEqual(self.env.ref(xmlid).parent_id, settings, xmlid)


@tagged('post_install', '-at_install')
class TestOfuneroContract(TransactionCase):

    def test_case_opens_the_funeral_contract_form(self):
        partner = self.env['res.partner'].create({'name': 'Défunt contrat'})
        case = self.env['ofunero.funeral.case'].create({'partner_id': partner.id})
        self.env['sale.order'].create({'partner_id': partner.id, 'case_id': case.id})
        action = case.action_view_sale_orders()
        form = self.env.ref('ofunero_roles.sale_order_view_form_contract')
        self.assertEqual(action['views'], [(form.id, 'form')])
        arch = self.env['sale.order'].get_views([(form.id, 'form')])['views']['form']['arch']
        self.assertIn('contract_sign_state', arch)


    def test_death_and_prearrangement_lists_are_split(self):
        partner = self.env['res.partner'].create({'name': 'Personne prévoyante'})
        case = self.env['ofunero.funeral.case'].create({'partner_id': partner.id, 'case_type': 'prearrangement'})
        order = self.env['sale.order'].create({'partner_id': partner.id, 'case_id': case.id})

        def listed(record, action_name):
            action = self.env['ir.actions.actions']._for_xml_id(f'ofunero_roles.{action_name}')
            return record in record.search(literal_eval(action['domain']))

        self.assertTrue(listed(case, 'ofunero_case_action_prearrangement'))
        self.assertFalse(listed(case, 'ofunero_case_action_current'))
        self.assertFalse(listed(order, 'ofunero_contract_action'))
        case.action_convert_to_at_need()
        self.assertFalse(listed(case, 'ofunero_case_action_prearrangement'))
        self.assertTrue(listed(case, 'ofunero_case_action_current'))
        self.assertTrue(order.is_prearrangement)
        self.assertTrue(listed(order, 'ofunero_contract_action'))

    def test_no_empty_stage_in_the_case_list(self):
        action = self.env['ir.actions.actions']._for_xml_id('ofunero_roles.ofunero_case_action_current')
        context = {'read_group_expand': True, **literal_eval(action['context'])}
        result = self.env['ofunero.funeral.case'].with_context(context).web_read_group(
            literal_eval(action['domain']), ['stage'], ['__count'])
        self.assertTrue(all(group['__count'] for group in result['groups']))


@tagged('post_install', '-at_install')
class TestOfuneroAutoClose(TransactionCase):

    def test_declaration_closes_its_task(self):
        partner = self.env['res.partner'].create({'name': 'Défunt déclaration'})
        case = self.env['ofunero.funeral.case'].create({'partner_id': partner.id})
        project = self.env['project.project'].create({'name': 'Dossier', 'case_id': case.id})
        task = self.env['project.task'].create({
            'name': 'Démarches', 'project_id': project.id, 'auto_close': 'declaration'})
        declaration = self.env['ofunero.death.declaration'].create({'case_id': case.id})
        declaration.state = 'validated'
        self.assertEqual(task.state, '1_done')
