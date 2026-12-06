from odoo.exceptions import UserError
from odoo.tests import tagged

from .common import PrearrangementCommon


@tagged('post_install', '-at_install')
class TestPrearrangement(PrearrangementCommon):

    def _request(self, options=None, buyer_vals=None):
        return self.env['ofunero.funeral.case']._create_prearrangement_request(
            self.template, options or self.env['sale.order.template.line'],
            self.beneficiary_vals, buyer_vals, 'Musique de Vigneault')

    def test_base_price_excludes_options(self):
        self.assertEqual(self.template.prearrangement_base_price, 1600)

    def test_request_creates_draft_case_and_quotation(self):
        order = self._request(options=self.option_line)
        case = order.case_id
        self.assertEqual(order.state, 'draft')
        self.assertTrue(order.is_prearrangement)
        self.assertTrue(order.concluded_off_premises)
        self.assertEqual(case.case_type, 'prearrangement')
        self.assertEqual(case.stage, 'prearrangement')
        self.assertEqual(case.partner_id.name, 'Huguette Prévoyante')
        self.assertEqual(case.responsible_partner_id, case.partner_id)
        self.assertEqual(order.partner_id, case.partner_id)
        self.assertEqual(case.prearrangement_wishes, 'Musique de Vigneault')
        self.assertEqual(
            order.order_line.product_id,
            self.service | self.good | self.disbursement | self.option)
        self.assertFalse(any(order.order_line.mapped('is_optional')))
        self.assertTrue(case.activity_ids)

    def test_request_without_option_and_other_buyer(self):
        order = self._request(buyer_vals={
            'first_name': 'Luc', 'last_name': 'Prévoyant', 'email': 'luc@example.com', 'phone': '1'})
        self.assertNotIn(self.option, order.order_line.product_id)
        self.assertEqual(order.partner_id.name, 'Luc Prévoyant')
        self.assertEqual(order.case_id.partner_id.name, 'Huguette Prévoyante')

    def test_request_refuses_foreign_option_and_unoffered_package(self):
        other = self.template.copy()
        with self.assertRaises(UserError):
            self._request(options=other.sale_order_template_line_ids.filtered('product_id')[:1])
        self.template.is_prearrangement_offer = False
        with self.assertRaises(UserError):
            self._request()

    def test_funeral_totals_and_trust(self):
        order = self._request()
        # Services 1000 + 10 %, goods 500 + 10 %, disbursement 100 without tax.
        self.assertAlmostEqual(order.amount_services_total, 1100)
        self.assertAlmostEqual(order.amount_goods_total, 550)
        self.assertAlmostEqual(order.amount_disbursements_total, 100)
        self.assertAlmostEqual(order.amount_trust, 1575)  # 90 % of every sum, disbursements included
        self.assertTrue(order.cancellation_free_until)

    def test_convert_to_at_need_keeps_signed_contract(self):
        order = self._request()
        order.action_confirm()
        case = order.case_id
        case.action_convert_to_at_need()
        self.assertEqual(case.case_type, 'at_need')
        self.assertEqual(case.stage, 'first_call')
        self.assertTrue(case.converted_date)
        self.assertEqual(order.case_id, case)
        self.assertTrue(order.is_prearrangement)
        attachments = self.env['ir.attachment'].search(
            [('res_model', '=', case._name), ('res_id', '=', case.id)])
        self.assertEqual(len(attachments), 1)
        with self.assertRaises(UserError):
            case.action_convert_to_at_need()

    def test_contract_of_at_need_case_is_not_prearrangement(self):
        case = self.env['ofunero.funeral.case'].create({'first_name': 'Paul', 'last_name': 'Courant'})
        order = self.env['sale.order'].create({'partner_id': case.partner_id.id, 'case_id': case.id})
        self.assertFalse(order.is_prearrangement)
        self.assertEqual(case.stage, 'first_call')
