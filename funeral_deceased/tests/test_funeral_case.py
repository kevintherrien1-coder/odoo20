from odoo.tests import Form, TransactionCase, new_test_user, tagged
from odoo.tools import mute_logger

from .common import EMPLOYEE_ROLE, staff_groups


@tagged('post_install', '-at_install')
class TestFuneralCase(TransactionCase):

    def test_case_before_death(self):
        # A case opened at the end of life: the person is alive.
        case = self.env['ofunero.funeral.case'].create({
            'first_name': 'Paul',
            'last_name': 'Tremblay',
            'birth_date': '1940-05-10',
            'stage': 'end_of_life',
        })
        self.assertTrue(case.name.startswith('DF-'))
        self.assertEqual(case.partner_id.name, 'Paul Tremblay')
        self.assertFalse(case.partner_id.is_deceased)
        self.assertGreater(case.age, 80)

        case.death_date = '2026-11-30'
        self.assertTrue(case.partner_id.is_deceased)
        self.assertEqual(case.age, 86)

    def test_case_form_creates_the_person(self):
        with Form(self.env['ofunero.funeral.case']) as form:
            form.first_name = 'Paul'
            form.last_name = 'Tremblay'
            form.usual_name = 'Ti-Paul'
            form.stage = 'end_of_life'
        case = form.record
        self.assertEqual(case.partner_id.name, 'Paul Tremblay')
        self.assertEqual(case.partner_id.usual_name, 'Ti-Paul')
        self.assertEqual(case.stage, 'end_of_life')

    def test_one_case_per_person(self):
        partner = self.env['res.partner'].create({'name': 'Rita Gagnon'})
        self.env['ofunero.funeral.case'].create({'partner_id': partner.id})
        with mute_logger('odoo.sql_db'), self.assertRaises(Exception):
            with self.env.cr.savepoint():
                self.env['ofunero.funeral.case'].create({'partner_id': partner.id})

    def test_name_from_parts(self):
        partner = self.env['res.partner'].create({'first_name': 'Paul', 'last_name': 'Roy'})
        self.assertEqual(partner.name, 'Paul Roy')
        partner.usual_name = 'Ti-Paul'
        self.assertEqual(partner._get_obituary_name(), 'Paul (Ti-Paul) Roy')
        # One part alone does not drop the other one from the name.
        partner.first_name = False
        self.assertEqual(partner.name, 'Paul Roy')

    def test_case_form_renames_the_person(self):
        case = self.env['ofunero.funeral.case'].create({'first_name': 'Luc', 'last_name': 'Fortin'})
        with Form(case) as form:
            form.first_name = 'Lucien'
        self.assertEqual(case.partner_id.name, 'Lucien Fortin')

    def test_deceased_is_blacklisted(self):
        partner = self.env['res.partner'].create({'name': 'Luc Roy', 'email': 'luc.roy@example.test'})
        Blacklist = self.env['mail.blacklist']
        self.assertFalse(Blacklist.search([('email', '=', 'luc.roy@example.test')]))
        partner.death_date = '2026-11-30'
        self.assertTrue(Blacklist.search([('email', '=', 'luc.roy@example.test')]))

    def test_contract_status(self):
        respondent = self.env['res.partner'].create({'name': 'Marie Roy'})
        case = self.env['ofunero.funeral.case'].create({
            'first_name': 'Luc', 'last_name': 'Roy', 'responsible_partner_id': respondent.id,
        })
        self.assertEqual(case.contract_status, 'none')
        product = self.env['product.product'].create({'name': 'Service funéraire', 'list_price': 1000})
        order_form = Form(self.env['sale.order'].with_context(default_case_id=case.id))
        self.assertEqual(order_form.partner_id, respondent)
        with order_form.order_line.new() as line:
            line.product_id = product
        order = order_form.save()
        self.assertEqual(case.contract_status, 'quotation')
        order.action_confirm()
        self.assertEqual(case.contract_status, 'signed')
        self.assertEqual(case.contract_amount, order.amount_total)

    def test_employee_without_sales_opens_the_case(self):
        # With ofunero_roles, the Employé role reads the cases without changing them.
        employee = new_test_user(
            self.env, login='funeral_employee', groups=staff_groups(self.env, 'base.group_user', EMPLOYEE_ROLE))
        case = self.env['ofunero.funeral.case'].create({'first_name': 'Luc', 'last_name': 'Roy'})
        form = Form(case.with_user(employee))
        self.assertEqual(form.first_name, 'Luc')

    def test_supplier_form_has_nothing_funeral(self):
        supplier = self.env['res.partner'].create({'name': 'Fleuriste', 'is_company': True})
        arch = self.env['res.partner'].get_view(view_type='form')['arch']
        self.assertNotIn('Informations funéraires', arch)
        self.assertIn('action_open_funeral_case', arch)  # hidden without a case
        self.assertFalse(supplier.funeral_case_ids)
