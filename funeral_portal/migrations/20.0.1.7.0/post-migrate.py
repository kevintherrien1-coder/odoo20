def migrate(cr, version):
    # The invitation template is noupdate: mark the existing one as an invitation.
    cr.execute("""
        UPDATE mail_template SET is_family_invitation = TRUE
         WHERE id = (SELECT res_id FROM ir_model_data
                      WHERE module = 'funeral_portal' AND name = 'mail_template_family_invitation')
    """)
