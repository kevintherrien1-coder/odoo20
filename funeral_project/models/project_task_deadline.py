from datetime import datetime, time, timedelta

import pytz

from odoo import api, fields, models

DEFAULT_TZ = 'America/Toronto'
# A deadline counted from the date of death (a date, no hour) starts at 9 h.
DEATH_DAY_HOUR = time(9, 0)


class ProjectTask(models.Model):
    _inherit = 'project.task'

    deadline_reference = fields.Selection(
        selection=[
            ('start', 'Création de la tâche'),
            ('death', 'Date du décès'),
            ('ceremony', 'Cérémonie du dossier'),
            ('own_booking', 'Opération de la tâche'),
        ],
        string='Échéance à partir de',
        help="Création de la tâche : confirmation du contrat, ou conversion au décès pour un préarrangement. "
             "Opération de la tâche : réservation planifiée depuis la tâche (ou sa tâche principale).")
    deadline_offset = fields.Integer(string='Délai', default=0)
    deadline_unit = fields.Selection(
        [('hours', 'heure(s)'), ('days', 'jour(s)')], string='Unité du délai', default='days')
    deadline_direction = fields.Selection(
        [('after', 'après'), ('before', 'avant')], string='Avant ou après', default='after')
    deadline_auto = fields.Boolean(
        string='Échéance automatique', default=True,
        help="Décochée dès qu'on change l'échéance à la main : elle n'est plus recalculée.")

    @api.model_create_multi
    def create(self, vals_list):
        tasks = super().create(vals_list)
        tasks._update_auto_deadline()
        return tasks

    def write(self, vals):
        if 'date_deadline' in vals and not self.env.context.get('funeral_auto_deadline'):
            vals = dict(vals, deadline_auto=False)
        result = super().write(vals)
        if {'deadline_reference', 'deadline_offset', 'deadline_unit', 'deadline_direction'} & set(vals) or (
                vals.get('deadline_auto')):
            self._update_auto_deadline()
        return result

    def _get_deadline_tz(self):
        tz_name = self.env.company.partner_id.tz or self.env.user.tz or DEFAULT_TZ
        try:
            return pytz.timezone(tz_name)
        except pytz.UnknownTimeZoneError:
            return pytz.timezone(DEFAULT_TZ)

    def _get_deadline_reference_date(self):
        """Naive UTC datetime the deadline is counted from, or None if not known yet."""
        self.ensure_one()
        case = self.case_id
        if self.deadline_reference == 'start':
            # Whole minutes: a deadline to the microsecond reads badly.
            return (self.create_date or fields.Datetime.now()).replace(second=0, microsecond=0)
        if self.deadline_reference == 'death':
            if not case.death_date:
                return None
            local = self._get_deadline_tz().localize(datetime.combine(case.death_date, DEATH_DAY_HOUR))
            return local.astimezone(pytz.utc).replace(tzinfo=None)
        if self.deadline_reference == 'ceremony':
            bookings = case.operation_ids.filtered(lambda b: b.state == 'confirmed' and b.event_type == 'funeral')
        else:
            bookings = (self.booking_ids or self.parent_id.booking_ids).filtered(lambda b: b.state == 'confirmed')
        return min(bookings.mapped('date_start'), default=None)

    def _compute_auto_deadline(self):
        self.ensure_one()
        reference = self._get_deadline_reference_date()
        if not reference:
            return False
        delta = timedelta(**{self.deadline_unit or 'days': self.deadline_offset})
        return reference - delta if self.deadline_direction == 'before' else reference + delta

    def _update_auto_deadline(self):
        tasks = self.filtered(lambda t: t.deadline_reference and t.deadline_auto and t.case_id and not t.is_template)
        for task in tasks:
            deadline = task._compute_auto_deadline()
            if deadline != task.date_deadline:
                task.with_context(funeral_auto_deadline=True).date_deadline = deadline

    @api.model
    def _update_case_deadlines(self, cases, references):
        """Recompute the automatic deadlines of ``cases`` counted from ``references``."""
        if not cases:
            return
        self.sudo().search([
            ('case_id', 'in', cases.ids),
            ('deadline_reference', 'in', references),
            ('deadline_auto', '=', True),
            ('is_template', '=', False),
        ])._update_auto_deadline()
