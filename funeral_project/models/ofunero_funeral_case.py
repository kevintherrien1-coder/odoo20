from odoo import api, fields, models


class OfuneroFuneralCase(models.Model):
    _inherit = 'ofunero.funeral.case'

    project_ids = fields.One2many('project.project', 'case_id', string='Projets')
    task_ids = fields.One2many('project.task', 'case_id', string='Tâches')
    open_task_count = fields.Integer(string='Tâches à faire', compute='_compute_open_task_count')

    @api.depends('task_ids.state', 'task_ids.parent_id')
    def _compute_open_task_count(self):
        counts = dict(self.env['project.task']._read_group(
            domain=[('case_id', 'in', self.ids), ('parent_id', '=', False), ('is_closed', '=', False)],
            groupby=['case_id'],
            aggregates=['__count'],
        ))
        for case in self:
            case.open_task_count = counts.get(case, 0)

    def _get_project_name(self):
        self.ensure_one()
        return f"{self.name} – {self.deceased_name}" if self.deceased_name else self.name

    def action_view_tasks(self):
        self.ensure_one()
        if len(self.project_ids) == 1:
            return self.project_ids.action_view_tasks()
        action = self.env['ir.actions.actions']._for_xml_id('project.action_view_all_task')
        action.update({
            'display_name': self.env._("Tâches de %s", self.display_name),
            'domain': [('case_id', '=', self.id), ('has_template_ancestor', '=', False)],
            'context': {'search_default_open_tasks': 1},
        })
        return action

    def action_convert_to_at_need(self):
        prearrangements = self.filtered(lambda case: case.case_type == 'prearrangement')
        result = super().action_convert_to_at_need()
        for case in prearrangements:
            contracts = case.sudo().sale_order_ids.filtered(lambda order: order.state == 'sale')
            for contract in contracts:
                contract.order_line.with_company(contract.company_id)._timesheet_service_generation()
            if case.task_ids:
                case.message_post(body=self.env._(
                    "Tâches du contrat créées au décès : %s.", len(case.task_ids.filtered(lambda t: not t.parent_id))))
        return result
