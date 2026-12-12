from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    # The invitation template now holds only the message: the layout adds the
    # greeting and the access button. It is noupdate, so reload it from the
    # file (a copy changed by the funeral home is not touched).
    env = api.Environment(cr, SUPERUSER_ID, {})
    env.ref('funeral_portal.mail_template_family_invitation').reset_template()
    cr.execute("""
        UPDATE ir_model_data SET noupdate = TRUE
         WHERE module = 'funeral_portal' AND name = 'mail_template_family_invitation'
    """)
