from odoo import api, models


class OfuneroDeathDeclaration(models.Model):
    _inherit = 'ofunero.death.declaration'

    def write(self, vals):
        result = super().write(vals)
        if 'state' in vals:
            self.env['project.task']._assist_refresh_cases(self.case_id)
        return result


class OfuneroForm(models.Model):
    _inherit = 'ofunero.form'

    def write(self, vals):
        result = super().write(vals)
        if 'done_date' in vals or 'not_needed' in vals:
            self.env['project.task']._assist_refresh_cases(self.case_id)
        return result


class OfuneroFamilyMember(models.Model):
    _inherit = 'ofunero.family.member'

    def write(self, vals):
        result = super().write(vals)
        if 'invitation_date' in vals:
            self.env['project.task']._assist_refresh_cases(self.case_id)
        return result
