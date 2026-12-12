from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    """Fill the funeral date and place of existing cases from their ceremony."""
    env = api.Environment(cr, SUPERUSER_ID, {})
    Case = env['ofunero.funeral.case']
    cases = Case.search([('operation_ids.event_type', '=', 'funeral')])
    env.add_to_compute(Case._fields['funeral_date'], cases)
    env.add_to_compute(Case._fields['funeral_place'], cases)
    cases.flush_recordset()
