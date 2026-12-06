from odoo import api, fields, models


class OfuneroFuneralCase(models.Model):
    _inherit = 'ofunero.funeral.case'

    form_ids = fields.One2many('ofunero.form', 'case_id', string='Formulaires')
    form_open_count = fields.Integer(string='Formulaires à faire', compute='_compute_form_open_count')

    @api.depends('form_ids.state')
    def _compute_form_open_count(self):
        for case in self:
            case.form_open_count = len(case.form_ids.filtered(lambda form: form.state in ('todo', 'to_sign', 'ready')))

    def action_add_forms(self):
        """Add the forms of the funeral home's list that fit each case and are not there yet."""
        types = self.env['ofunero.form.type'].search([('applies_to', '!=', 'on_request')])
        values = []
        for case in self:
            present = case.form_ids.type_id
            values += [{'case_id': case.id, 'type_id': form_type.id}
                       for form_type in types - present if form_type._applies_to_case(case)]
        self.env['ofunero.form'].create(values)
        return True
