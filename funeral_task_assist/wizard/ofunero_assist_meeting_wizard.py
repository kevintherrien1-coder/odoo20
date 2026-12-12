from odoo import api, fields, models


class OfuneroAssistMeetingWizard(models.TransientModel):
    _name = 'ofunero.assist.meeting.wizard'
    _description = 'Fixer la rencontre avec la famille'

    case_id = fields.Many2one('ofunero.funeral.case', string='Dossier', required=True)
    meeting_datetime = fields.Datetime(string='Date et heure', required=True)
    user_id = fields.Many2one('res.users', string='Avec', required=True,
                              default=lambda self: self.env.user, domain=[('share', '=', False)])

    @api.model
    def default_get(self, fields_list):
        values = super().default_get(fields_list)
        case = self.env['ofunero.funeral.case'].browse(values.get('case_id'))
        if case.user_id and 'user_id' in fields_list:
            values['user_id'] = case.user_id.id
        return values

    def action_confirm(self):
        """Note the meeting on the case and put it on the advisor's daily board."""
        self.ensure_one()
        local = fields.Datetime.context_timestamp(self, self.meeting_datetime)
        self.case_id.write({
            'meeting_date': local.date(),
            'meeting_time': local.hour + local.minute / 60,
        })
        self.case_id.activity_schedule(
            'mail.mail_activity_data_meeting',
            date_deadline=local.date(),
            summary=self.env._("Rencontre avec la famille à %s", '%d h %02d' % (local.hour, local.minute)),
            user_id=self.user_id.id,
        )
        self.env['project.task']._assist_refresh_cases(self.case_id)
        return {'type': 'ir.actions.client', 'tag': 'soft_reload'}
