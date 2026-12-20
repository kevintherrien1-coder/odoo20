import base64
import logging

from odoo import api, models
from odoo.fields import Command
from odoo.tools import file_open

_logger = logging.getLogger(__name__)

CA_CHART = 'ca_2023'
# Hand-made taxes of versions < 20.0.1.8.0, replaced by the l10n_ca ones.
OLD_DEMO_TAXES = ('funeral_website_demo.tax_gst_sale', 'funeral_website_demo.tax_qst_sale')


class ResCompany(models.Model):
    _inherit = 'res.company'

    @api.model
    def _funeral_demo_setup_screens(self):
        """Give the idle screens a message, unless the company has its own."""
        company = self.env.ref('base.main_company')
        if not company.screen_welcome_message:
            company.screen_welcome_message = "Bienvenue. Notre équipe est là pour vous."

    @api.model
    def _funeral_demo_setup_logo(self):
        """Logo of the demo funeral home on the company (backend, documents,
        screens) and the website, and its favicon."""
        def image(name):
            with file_open('funeral_website_demo/static/src/img/' + name, 'rb') as f:
                return base64.b64encode(f.read()).decode()

        logo = image('company_logo.png')
        self.env.ref('base.main_company').logo = logo
        website = self.env.ref('base.default_website', raise_if_not_found=False)
        if website:
            website.write({'logo': logo, 'favicon': image('favicon.png')})

    @api.model
    def _funeral_demo_setup_ca_accounting(self, company=None, products=None):
        """Load the Canadian chart (l10n_ca) on the demo company and put the
        Québec taxes (GST + QST) on the demo items.

        The chart is loaded only while the company has no journal item: on a
        database already used with another chart, nothing changes and a
        warning says what to do.
        """
        company = company or self.env.ref('base.main_company')
        if company.chart_template != CA_CHART:
            if company.root_id._existing_accounting():
                _logger.warning(
                    "Ofunero demo: company %s already has journal items with the chart %r; "
                    "the Canadian chart (l10n_ca) was NOT loaded and the demo items keep their "
                    "old taxes. Use a new database with the Canadian chart.",
                    company.name, company.chart_template)
                return False
            # The demo funeral home is in Québec: GST + QST become the default taxes.
            if not company.country_id:
                company.country_id = self.env.ref('base.ca')
            if company.country_id.code == 'CA' and not company.state_id:
                company.state_id = self.env.ref('base.state_ca_qc')
            self.env['account.chart.template'].try_loading(CA_CHART, company)

        Chart = self.env['account.chart.template'].with_company(company)
        sale_tax = Chart.ref('gstqst_sale_tax_14975', raise_if_not_found=False)
        purchase_tax = Chart.ref('gstqst_purchase_tax_14975', raise_if_not_found=False)
        if not sale_tax or not purchase_tax:
            _logger.warning("Ofunero demo: GST + QST taxes of l10n_ca not found for %s.", company.name)
            return False

        if products is None:
            products = self._funeral_demo_products()
        # Disbursements are paid on behalf of the family: no tax, on either side.
        disbursements = products.filtered(lambda p: p.funeral_item_type == 'disbursement')
        disbursements.write({'taxes_id': [Command.clear()], 'supplier_taxes_id': [Command.clear()]})
        taxed = products - disbursements
        taxed.write({'taxes_id': [Command.set(sale_tax.ids)]})
        taxed.filtered('purchase_ok').write({'supplier_taxes_id': [Command.set(purchase_tax.ids)]})

        # Odoo 20 charts create a bank journal only; the funeral home also takes cash.
        Journal = self.env['account.journal']
        cash_account = Chart.ref('l10n_ca_cash', raise_if_not_found=False)
        if cash_account and not Journal.search_count([('company_id', '=', company.id), ('type', '=', 'cash')], limit=1):
            Journal.create({
                'name': 'Petite caisse',
                'code': 'CSH',
                'type': 'cash',
                'company_id': company.id,
                'default_account_id': cash_account.id,
            })

        # Old hand-made taxes may be on confirmed documents: archive, never delete.
        for xmlid in OLD_DEMO_TAXES:
            old_tax = self.env.ref(xmlid, raise_if_not_found=False)
            if old_tax and old_tax.active:
                old_tax.active = False
        return True

    @api.model
    def _funeral_demo_products(self):
        ids = self.env['ir.model.data'].search([
            ('module', '=', 'funeral_website_demo'),
            ('model', '=', 'product.product'),
        ]).mapped('res_id')
        return self.env['product.product'].browse(ids).exists().product_tmpl_id
