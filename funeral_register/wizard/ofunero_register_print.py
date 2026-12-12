from datetime import datetime, time, timedelta, timezone

from odoo import api, fields, models
from odoo.exceptions import UserError


class OfuneroRegisterPrint(models.TransientModel):
    """Print the register of the cases taken in charge between two dates."""
    _name = 'ofunero.register.print'
    _description = 'Impression du registre des activités funéraires'

    date_from = fields.Date(string='Du', required=True, default=lambda self: fields.Date.context_today(self).replace(day=1))
    date_to = fields.Date(string='Au', required=True, default=fields.Date.context_today)
    case_count = fields.Integer(string='Dossiers', compute='_compute_case_ids')
    case_ids = fields.Many2many('ofunero.funeral.case', string='Dossiers pris en charge', compute='_compute_case_ids')

    def _get_utc_bounds(self):
        """Naive UTC datetimes of the start of date_from and the end of date_to, local time of the user."""
        tz = self.env.tz
        start = datetime.combine(self.date_from, time.min, tzinfo=tz).astimezone(timezone.utc)
        end = datetime.combine(self.date_to + timedelta(days=1), time.min, tzinfo=tz).astimezone(timezone.utc)
        return start.replace(tzinfo=None), end.replace(tzinfo=None)

    @api.depends('date_from', 'date_to')
    def _compute_case_ids(self):
        for wizard in self:
            cases = self.env['ofunero.funeral.case']
            if wizard.date_from and wizard.date_to and wizard.date_from <= wizard.date_to:
                cases = cases._search_register_period(*wizard._get_utc_bounds())
            wizard.case_ids = cases
            wizard.case_count = len(cases)

    def action_print(self):
        self.ensure_one()
        if self.date_from > self.date_to:
            raise UserError(self.env._("La date de début doit précéder la date de fin."))
        if not self.case_ids:
            raise UserError(self.env._("Aucun dossier pris en charge pendant cette période."))
        return self.env.ref('funeral_register.action_report_funeral_register').report_action(self.case_ids)
