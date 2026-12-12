from odoo.fields import Command
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestDispositionWarning(TransactionCase):

    def test_item_of_another_disposition_is_flagged(self):
        cremation = self.env['product.product'].create({
            'name': 'Crémation test', 'type': 'service', 'funeral_disposition_type': 'cremation'})
        partner = self.env['res.partner'].create({'name': 'Défunt disposition'})
        case = self.env['ofunero.funeral.case'].create({'partner_id': partner.id, 'disposition_type': 'burial'})
        order = self.env['sale.order'].create({
            'partner_id': partner.id, 'case_id': case.id,
            'order_line': [Command.create({'product_id': cremation.id})],
        })
        self.assertIn('Crémation test', order.disposition_warning)
        self.assertIn('Crémation test', case.disposition_warning)
        case.disposition_type = 'cremation'
        self.assertFalse(order.disposition_warning)
        self.assertFalse(case.disposition_warning)

    def test_contract_opens_its_case(self):
        partner = self.env['res.partner'].create({'name': 'Défunt bouton'})
        case = self.env['ofunero.funeral.case'].create({'partner_id': partner.id})
        order = self.env['sale.order'].create({'partner_id': partner.id, 'case_id': case.id})
        action = order.action_open_case()
        self.assertEqual((action['res_model'], action['res_id']), ('ofunero.funeral.case', case.id))
