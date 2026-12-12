from odoo import SUPERUSER_ID, api

XMLIDS = ('mail_template_family_invitation_meeting', 'mail_template_family_invitation_documents')


def migrate(cr, version):
    # The templates now hold only the message (funeral_portal adds the
    # greeting and the access button): reload them from the file.
    env = api.Environment(cr, SUPERUSER_ID, {})
    for xmlid in XMLIDS:
        env.ref('funeral_meeting_portal.%s' % xmlid).reset_template()
    cr.execute("""
        UPDATE ir_model_data SET noupdate = TRUE
         WHERE module = 'funeral_meeting_portal' AND name IN %s
    """, [XMLIDS])
