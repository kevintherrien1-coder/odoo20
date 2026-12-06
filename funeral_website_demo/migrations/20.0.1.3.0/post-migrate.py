from odoo import api, SUPERUSER_ID


def migrate(cr, version):
    # The demo items are noupdate: give them their shift needs here.
    env = api.Environment(cr, SUPERUSER_ID, {})
    env['product.template']._funeral_demo_set_staff_needs()
