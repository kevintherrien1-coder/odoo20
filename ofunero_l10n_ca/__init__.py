from . import models


def _post_init_hook(env):
    """Number the charts loaded before this module, on companies not yet in use."""
    companies = env['res.company'].search([('chart_template', '=', 'ca_2023'), ('parent_id', '=', False)])
    for company in companies:
        if not company._existing_accounting():
            env['account.chart.template']._ofunero_fill_missing_codes(company)
