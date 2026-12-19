# Number the Canadian chart of a database loaded before ofunero_l10n_ca.
# Only the accounts without a code are written.
#   powershell -File dev/odoo.ps1 shell dev/number_ca_chart.py -Database <base>
for company in env['res.company'].search([('chart_template', '=', 'ca_2023'), ('parent_id', '=', False)]):
    done = env['account.chart.template']._ofunero_fill_missing_codes(company)
    print(company.name, ':', len(done), 'comptes numérotés')
env.cr.commit()
