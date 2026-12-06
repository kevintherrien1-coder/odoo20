from odoo import models


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    def _timesheet_service_generation(self):
        # A pre-arrangement is signed years before the death: its tasks are only
        # created when the case is converted to an at-need case.
        lines = self.filtered(lambda line: line.order_id.case_id.case_type != 'prearrangement')
        return super(SaleOrderLine, lines)._timesheet_service_generation()

    def _timesheet_create_project_prepare_values(self):
        values = super()._timesheet_create_project_prepare_values()
        if case := self.order_id.case_id:
            values['case_id'] = case.id
        return values

    def _timesheet_create_project(self):
        project = super()._timesheet_create_project()
        # The template name is appended by sale_project: the case is clearer.
        if case := self.order_id.case_id:
            project.name = case._get_project_name()
        return project

    def _prepare_task_template_vals(self, template, project):
        values = super()._prepare_task_template_vals(template, project)
        if project.case_id:
            # The project already names the case: keep the task title short.
            values['name'] = template.name
        return values
