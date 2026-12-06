from odoo import Command, SUPERUSER_ID, api


def migrate(cr, version):
    # base.default_user_group is noupdate: the XML only reaches new installs.
    env = api.Environment(cr, SUPERUSER_ID, {})
    env.ref('base.default_user_group').implied_ids = [Command.link(env.ref('project.group_project_user').id)]
