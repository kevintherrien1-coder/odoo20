from odoo import api, SUPERUSER_ID


def migrate(cr, version):
    # The demo task templates are noupdate: give them their deadlines here.
    env = api.Environment(cr, SUPERUSER_ID, {})
    env['project.task']._funeral_demo_set_task_deadlines()
