import logging

from odoo import models

_logger = logging.getLogger(__name__)

CA_CHART = 'ca_2023'

# 4 digits. 1 assets, 2 liabilities, 3 equity, 4 income, 5 cost of sales, 6 expenses:
# a year-end closing selects the profit and loss accounts with 4%, 5% and 6%.
ACCOUNT_CODES = {
    # 1000 Assets
    'l10n_ca_cash': '1000',
    'l10n_ca_bank': '1010',
    'l10n_ca_bank_suspense_account': '1030',
    'account_journal_payment_debit_account_id': '1040',
    'account_journal_payment_credit_account_id': '1045',
    'l10n_ca_funds_in_transfers': '1050',
    'l10n_ca_accounts_receivable': '1100',
    'l10n_ca_accounts_receivable_pos': '1110',
    'ca_group_tax_receivable': '1150',
    'l10n_ca_gst_receivable': '1151',
    'l10n_ca_qst_receivable': '1152',
    'l10n_ca_pst_receivable': '1153',
    'l10n_ca_hst_receivable': '1154',
    'l10n_ca_gsthst_receivable': '1155',
    'ca_group_tax_paid': '1160',
    'l10n_ca_gst_paid': '1161',
    'l10n_ca_qst_paid': '1162',
    'l10n_ca_pst_paid': '1163',
    'l10n_ca_hst_paid': '1164',
    'l10n_ca_inventory_valuation': '1200',
    'l10n_ca_inventory_variation': '1210',
    'l10n_ca_work_in_progress': '1220',
    'l10n_ca_prepaid_expenses': '1300',
    'l10n_ca_prepayments': '1310',
    'l10n_ca_noncurrent_assets': '1400',
    'ca_group_property_plant_and_equipment': '1500',
    'l10n_ca_land': '1510',
    'l10n_ca_buildings': '1520',
    'l10n_ca_leasehold_improvements': '1530',
    'l10n_ca_furniture_and_fixtures': '1540',
    'l10n_ca_machines_and_tools': '1550',
    'l10n_ca_computer_equipment': '1560',
    'l10n_ca_vehicles': '1570',
    'l10n_ca_misc_fixed_assets': '1580',
    # Same last two digits as the asset
    'ca_group_accumulated_amortization': '1600',
    'l10n_ca_accumulated_amortization_buildings': '1620',
    'l10n_ca_accumulated_amortization_leasehold_improvements': '1630',
    'l10n_ca_accumulated_amortization_furniture_and_fixtures': '1640',
    'l10n_ca_accumulated_amortization_machines_and_tools': '1650',
    'l10n_ca_accumulated_amortization_computer_equipment': '1660',
    'l10n_ca_accumulated_amortization_vehicles': '1670',
    'l10n_ca_accumulated_amortization_misc_fixed_assets': '1680',
    # 2000 Liabilities
    'l10n_ca_accounts_payable': '2000',
    'l10n_ca_credit_card': '2050',
    'l10n_ca_credit_card_payable': '2060',
    'ca_group_tax_received': '2100',
    'l10n_ca_gst_received': '2110',
    'l10n_ca_qst_received': '2120',
    'l10n_ca_pst_received': '2130',
    'l10n_ca_hst_received': '2140',
    'ca_group_tax_payable': '2200',
    'l10n_ca_gst_payable': '2210',
    'l10n_ca_qst_payable': '2220',
    'l10n_ca_pst_payable': '2230',
    'l10n_ca_hst_payable': '2240',
    'l10n_ca_gsthst_payable': '2250',
    'ca_group_accrued_liabilities': '2300',
    'l10n_ca_accrued_payroll': '2310',
    'l10n_ca_salary_payable': '2320',
    'l10n_ca_vacation_pay_payable': '2330',
    'l10n_ca_bonuses_payable': '2340',
    'l10n_ca_das_federal_payable': '2350',
    'l10n_ca_das_provincial_payable': '2360',
    'l10n_ca_cnesst_payable': '2370',
    'l10n_ca_customer_deposits': '2400',
    'l10n_ca_deferred_revenue': '2450',
    'l10n_ca_noncurrent_liabilities': '2500',
    # 3000 Equity
    'l10n_ca_common_shares': '3100',
    'l10n_ca_retained_earnings': '3200',
    'l10n_ca_dividends': '3300',
    'l10n_ca_undistributed_profits_losses': '3900',
    # 4000 Income
    'l10n_ca_sales_revenue': '4000',
    'l10n_ca_discounts_given': '4100',
    'l10n_ca_other_income': '4800',
    'l10n_ca_cash_difference_gain': '4910',
    'l10n_ca_cash_discount_gain': '4920',
    'l10n_ca_foreign_exchange_gain': '4930',
    # 5000 Cost of sales
    'l10n_ca_cost_of_goods_sold': '5000',
    'l10n_ca_raw_materials': '5100',
    'l10n_ca_shipping_and_handling': '5200',
    'l10n_ca_purchase_price_variance': '5300',
    'l10n_ca_purchase_expenses': '5400',
    # 6000 Expenses
    'ca_group_payroll_expense': '6000',
    'l10n_ca_salaries_and_wages': '6010',
    'l10n_ca_commissions': '6020',
    'l10n_ca_payroll_tax': '6030',
    'l10n_ca_social_security': '6040',
    'l10n_ca_pension': '6050',
    'l10n_ca_healthcare_benefits': '6060',
    'l10n_ca_other_employees_benefits': '6070',
    'l10n_ca_workers_compensation_insurance': '6080',
    'ca_group_professional_fees': '6100',
    'l10n_ca_accounting_fees': '6110',
    'l10n_ca_legal_fees': '6120',
    'l10n_ca_administration_fees': '6130',
    'l10n_ca_general_subcontracting': '6140',
    'l10n_ca_training_and_documentation': '6150',
    'l10n_ca_audit_fees': '6160',
    'l10n_ca_occupancy_costs': '6200',
    'ca_group_utilities': '6250',
    'l10n_ca_disposal_fees': '6260',
    'l10n_ca_telephone_and_internet': '6270',
    'ca_group_office_expenses': '6300',
    'l10n_ca_office_rent': '6310',
    'l10n_ca_office_supplies': '6320',
    'l10n_ca_computers': '6330',
    'l10n_ca_software': '6340',
    'l10n_ca_office_maintenance': '6350',
    'l10n_ca_office_services': '6360',
    'l10n_ca_postage_and_delivery': '6370',
    'l10n_ca_printing_and_reproduction': '6380',
    'l10n_ca_equipment_and_furniture': '6390',
    'ca_group_insurance_expenses': '6400',
    'l10n_ca_disability_insurance': '6410',
    'l10n_ca_professional_insurance': '6420',
    'l10n_ca_professional_liability_insurance': '6430',
    'l10n_ca_unemployment_insurance': '6440',
    'l10n_ca_advertising_and_marketing': '6500',
    'l10n_ca_meals_and_entertainment': '6510',
    'l10n_ca_food_catering_and_delivery': '6520',
    'ca_group_travel_expenses': '6550',
    'l10n_ca_airfare': '6560',
    'l10n_ca_hotels': '6570',
    'l10n_ca_ground_transportation': '6580',
    'l10n_ca_public_transportation': '6590',
    'ca_group_vehicle_expenses': '6600',
    'l10n_ca_vehicles_expenses': '6610',
    'l10n_ca_vehicle_rent': '6620',
    'l10n_ca_fuel': '6630',
    'l10n_ca_auto_insurance': '6640',
    'l10n_ca_bank_services': '6700',
    'l10n_ca_bank_fees': '6710',
    'l10n_ca_interest_expense': '6720',
    'l10n_ca_loan_interest_expense': '6730',
    # Same last two digits as the asset
    'ca_group_depreciation_expense': '6800',
    'l10n_ca_depreciation_expense_buildings': '6820',
    'l10n_ca_depreciation_expense_leasehold_improvements': '6830',
    'l10n_ca_depreciation_expense_furniture_and_fixtures': '6840',
    'l10n_ca_depreciation_expense_machines_and_tools': '6850',
    'l10n_ca_depreciation_expense_computer_equipment': '6860',
    'l10n_ca_depreciation_expense_vehicles': '6870',
    'l10n_ca_depreciation_expense_misc_fixed_assets': '6880',
    'l10n_ca_licenses_and_permits': '6900',
    'l10n_ca_import_fees': '6910',
    'l10n_ca_bad_debts': '6920',
    'l10n_ca_miscellaneous_expenses': '6930',
    'l10n_ca_cash_difference_loss': '6940',
    'l10n_ca_cash_discount_loss': '6950',
    'l10n_ca_foreign_exchange_loss': '6960',
}
# The new bank and cash journals number their accounts from these prefixes.
CODE_PREFIXES = {
    'bank_account_code_prefix': '101',
    'cash_account_code_prefix': '100',
    'transfer_account_code_prefix': '105',
}


class AccountChartTemplate(models.AbstractModel):
    _inherit = 'account.chart.template'

    def _post_load_data(self, template_code, company, template_data):
        """Number the chart right after it is loaded, while the company has no entry.

        Not done with `@template` data: installing a module that has some makes
        Odoo force it on every existing company, which would renumber the
        accounts of a funeral home already in use.
        """
        super()._post_load_data(template_code, company, template_data)
        company = company or self.env.company
        if template_code == CA_CHART and not company.parent_id and not company._existing_accounting():
            self._ofunero_fill_missing_codes(company)

    def _ofunero_fill_missing_codes(self, company):
        """Number the accounts of a Canadian chart loaded without codes.

        Only the accounts of the chart that have no code are written; a code
        already used by another account is skipped. Return the numbered accounts.
        """
        Account = self.env['account.account'].with_company(company).with_context(active_test=False)
        Chart = self.with_company(company)
        used = set(Account.search(Account._check_company_domain(company)).mapped('code'))
        done = Account
        for xmlid, code in ACCOUNT_CODES.items():
            account = Chart.ref(xmlid, raise_if_not_found=False)
            if not account or account.code:
                continue
            if code in used:
                _logger.warning("Code %s is already used in %s: account %s not numbered.",
                                code, company.name, account.name)
                continue
            account.with_company(company).code = code
            done |= account
        for field, prefix in CODE_PREFIXES.items():
            if not company[field]:
                company[field] = prefix
        return done
