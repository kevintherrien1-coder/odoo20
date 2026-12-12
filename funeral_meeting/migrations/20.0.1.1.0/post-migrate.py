from odoo import api, SUPERUSER_ID


def migrate(cr, version):
    """Keep one meeting reminder per case: older ones were added at each end of meeting."""
    env = api.Environment(cr, SUPERUSER_ID, {})
    followup_type = env.ref('funeral_meeting.mail_activity_type_meeting_followup')
    activities = env['mail.activity'].search([
        ('res_model', '=', 'ofunero.funeral.case'),
        ('activity_type_id', '=', env.ref('mail.mail_activity_data_todo').id),
        ('summary', '=like', 'Rencontre : %'),
    ], order='id desc')
    seen = set()
    for activity in activities:
        if activity.res_id in seen:
            activity.unlink()
        else:
            seen.add(activity.res_id)
            # Changing the type recomputes summary and due date: keep them.
            activity.write({
                'activity_type_id': followup_type.id,
                'summary': activity.summary,
                'date_deadline': activity.date_deadline,
            })
