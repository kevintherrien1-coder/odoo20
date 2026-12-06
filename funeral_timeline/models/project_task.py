# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from datetime import timedelta

from odoo import api, models

# A task without deadline is drawn as a one-hour bar.
DEFAULT_LENGTH = timedelta(hours=1)


class ProjectTask(models.Model):
    _inherit = 'project.task'

    @api.model_create_multi
    def create(self, vals_list):
        tasks = super().create(vals_list)
        for task in tasks.filtered(lambda t: t.case_id and not t.is_template and not t.planned_date_start):
            start = (task.create_date or task.date_deadline).replace(second=0, microsecond=0)
            end = task.date_deadline if task.date_deadline and task.date_deadline > start else start + DEFAULT_LENGTH
            task.write({'planned_date_start': start, 'planned_date_end': end})
        return tasks

    def write(self, vals):
        if 'date_deadline' not in vals:
            return super().write(vals)
        # The planned end follows the deadline while nobody moved it.
        following = self.filtered(
            lambda t: t.case_id and (not t.planned_date_end or t.planned_date_end == t.date_deadline
                                     or t.planned_date_end == (t.planned_date_start or t.planned_date_end) + DEFAULT_LENGTH))
        result = super().write(vals)
        for task in following:
            deadline = task.date_deadline
            if not deadline:
                continue
            values = {'planned_date_end': deadline}
            if task.planned_date_start and task.planned_date_start > deadline:
                values['planned_date_start'] = deadline - DEFAULT_LENGTH
            super(ProjectTask, task).write(values)
        return result
