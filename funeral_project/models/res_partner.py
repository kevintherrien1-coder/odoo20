from odoo import models


class ResPartner(models.Model):
    _inherit = 'res.partner'

    def write(self, vals):
        result = super().write(vals)
        if 'death_date' in vals:
            self.env['project.task']._update_case_deadlines(self.funeral_case_ids, ['death'])
        return result
