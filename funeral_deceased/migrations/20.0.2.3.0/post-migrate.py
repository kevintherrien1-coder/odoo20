from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    # Existing contacts keep their language: only the new ones become French.
    # dev/fix_partner_lang.py switches existing contacts, after a look.
    env = api.Environment(cr, SUPERUSER_ID, {})
    env['res.partner']._ofunero_set_default_lang()
