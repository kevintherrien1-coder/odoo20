from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestDemoCaAccounting(TransactionCase):

    def test_ca_chart_and_taxes_on_demo_items(self):
        company = self.env['res.company'].create({
            'name': 'Salon test Québec',
            'country_id': self.env.ref('base.ca').id,
            'state_id': self.env.ref('base.state_ca_qc').id,
        })
        Product = self.env['product.template'].with_company(company)
        common = {'type': 'service', 'company_id': company.id, 'purchase_ok': True}
        service = Product.create({**common, 'name': 'Exposition test', 'funeral_item_type': 'service'})
        disbursement = Product.create({**common, 'name': 'Certificat test', 'funeral_item_type': 'disbursement'})

        done = self.env['res.company']._funeral_demo_setup_ca_accounting(company, service | disbursement)

        self.assertTrue(done)
        self.assertEqual(company.chart_template, 'ca_2023')
        sale_tax = service.taxes_id
        self.assertEqual(sale_tax, company.account_sale_tax_id, "GST + QST is the Québec default")
        self.assertEqual(sale_tax.amount_type, 'group')
        self.assertEqual(sorted(sale_tax.children_tax_ids.mapped('amount')), [5.0, 9.975])
        for tax in sale_tax.children_tax_ids:
            account = tax.invoice_repartition_line_ids.filtered(lambda l: l.repartition_type == 'tax').account_id
            self.assertTrue(account.account_type.startswith('liability'), tax.name)
        purchase_tax = service.supplier_taxes_id
        self.assertEqual(purchase_tax, company.account_purchase_tax_id)
        for tax in purchase_tax.children_tax_ids:
            account = tax.invoice_repartition_line_ids.filtered(lambda l: l.repartition_type == 'tax').account_id
            self.assertTrue(account.account_type.startswith('asset'), tax.name)
        self.assertFalse(disbursement.taxes_id)
        self.assertFalse(disbursement.supplier_taxes_id)
        journal_types = set(self.env['account.journal'].search([('company_id', '=', company.id)]).mapped('type'))
        self.assertTrue({'sale', 'purchase', 'bank', 'cash'} <= journal_types)
