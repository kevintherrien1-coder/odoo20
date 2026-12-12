from odoo import api, fields, models


class ProjectTask(models.Model):
    _inherit = 'project.task'

    # Events of modules that funeral_staffing does not depend on.
    auto_close = fields.Selection(
        selection_add=[
            ('declaration', 'La déclaration de décès est validée'),
            ('forms', 'Les formulaires sont remis'),
        ],
        ondelete={'declaration': 'set null', 'forms': 'set null'})


class OfuneroDeathDeclaration(models.Model):
    _inherit = 'ofunero.death.declaration'

    def write(self, vals):
        result = super().write(vals)
        if vals.get('state') == 'validated':
            self.env['project.task']._ofunero_auto_close('declaration', self.case_id)
        return result


class OfuneroForm(models.Model):
    _inherit = 'ofunero.form'

    @api.model_create_multi
    def create(self, vals_list):
        forms = super().create(vals_list)
        forms._ofunero_close_form_tasks()
        return forms

    def write(self, vals):
        result = super().write(vals)
        self._ofunero_close_form_tasks()
        return result

    def _ofunero_close_form_tasks(self):
        """Close the task when every form of the case is handed over or not needed."""
        done = self.case_id.filtered(lambda case: case.form_ids and all(
            form.state in ('done', 'not_needed') for form in case.form_ids))
        if done:
            self.env['project.task']._ofunero_auto_close('forms', done)
