from odoo import models


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    def _timesheet_create_task(self, project):
        """A task of the advisor role goes to the advisor of the case."""
        task = super()._timesheet_create_task(project)
        advisor = self.order_id.case_id.user_id
        if (advisor and not task.user_ids
                and task.staff_role_id == self.env.ref('funeral_staffing.role_counselor', raise_if_not_found=False)):
            task.user_ids = advisor
        return task
