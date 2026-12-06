from odoo import api, SUPERUSER_ID


def migrate(cr, version):
    # The demo items are noupdate: link them to their task templates here.
    env = api.Environment(cr, SUPERUSER_ID, {})
    env['product.template']._funeral_demo_link_task_templates()
