from odoo.tests import TransactionCase, tagged

from odoo.addons.ofunero_l10n_ca.models.account_chart_template import ACCOUNT_CODES


@tagged('post_install', '-at_install')
class TestAccountCodes(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env['res.company'].create({
            'name': 'Salon test numéros',
            'country_id': cls.env.ref('base.ca').id,
            'state_id': cls.env.ref('base.state_ca_qc').id,
        })
        cls.Chart = cls.env['account.chart.template'].with_company(cls.company)
        cls.Chart.try_loading('ca_2023', cls.company)
        cls.Account = cls.env['account.account'].with_company(cls.company).with_context(active_test=False)

    def _accounts(self):
        return self.Account.search(self.Account._check_company_domain(self.company))

    def test_every_account_has_its_own_code(self):
        accounts = self._accounts()
        self.assertGreater(len(accounts), 100)
        self.assertFalse(accounts.filtered(lambda a: not a.code).mapped('name'))
        codes = accounts.mapped('code')
        self.assertEqual(len(set(codes)), len(codes))
        self.assertEqual({len(code) for code in codes}, {4})

    def test_map_covers_the_chart(self):
        """An account added to l10n_ca later must get a code here."""
        chart = self.Chart._parse_csv('ca_2023', 'account.account')
        self.assertFalse(set(chart) - set(ACCOUNT_CODES))

    def test_code_class_follows_the_account_type(self):
        classes = {'asset': '1', 'liability': '2', 'equity': '3', 'income': '4', 'expense': '56'}
        for account in self._accounts():
            self.assertIn(account.code[0], classes[account.internal_group], f'{account.code} {account.name}')
        # A closing sends 4%, 5% and 6% here.
        self.assertEqual(self.Chart.ref('l10n_ca_retained_earnings').code, '3200')

    def test_new_journals_get_the_next_code(self):
        Journal = self.env['account.journal'].with_company(self.company)
        trust = Journal.create({'name': 'Fidéicommis', 'type': 'bank', 'code': 'FID', 'company_id': self.company.id})
        self.assertEqual(trust.default_account_id.code, '1011')
        cash = Journal.create({'name': 'Caisse 2', 'type': 'cash', 'code': 'CS2', 'company_id': self.company.id})
        self.assertEqual(cash.default_account_id.code, '1001')

    def test_fill_only_the_missing_codes(self):
        self._accounts().code = False
        sales = self.Chart.ref('l10n_ca_sales_revenue')
        sales.code = '4321'
        # Taken by an account of the salon: skipped, never moved.
        self.Account.create({
            'name': 'Compte du salon', 'code': '6710', 'account_type': 'expense',
            'company_ids': [(6, 0, self.company.ids)],
        })
        done = self.Chart._ofunero_fill_missing_codes(self.company)
        self.assertNotIn(sales, done)
        self.assertEqual(sales.code, '4321')
        self.assertEqual(self.Chart.ref('l10n_ca_vehicles').code, '1570')
        self.assertFalse(self.Chart.ref('l10n_ca_bank_fees').code)
        self.assertFalse(self.Chart._ofunero_fill_missing_codes(self.company))

    def test_company_in_use_is_left_alone(self):
        """Installing or updating modules, or reloading the chart, changes no number."""
        accounts = self._accounts()
        sales, bank = self.Chart.ref('l10n_ca_sales_revenue'), self.Chart.ref('l10n_ca_bank')
        accounts.code = False
        sales.code = '6000'  # the number of another account in our chart
        self.env['account.move'].with_company(self.company).create({
            'move_type': 'entry',
            'line_ids': [
                (0, 0, {'account_id': bank.id, 'debit': 10}),
                (0, 0, {'account_id': sales.id, 'credit': 10}),
            ],
        })
        self.Chart.try_loading('ca_2023', self.company)
        self.assertEqual(self.Chart.ref('l10n_ca_sales_revenue'), sales)
        self.assertEqual(accounts.filtered('code'), sales)
        # What Odoo does when a module with chart data is installed: ours has none.
        data = self.Chart._get_chart_template_data('ca_2023', False, 'ofunero_l10n_ca')
        data.pop('template_data', None)
        self.assertFalse(data)
