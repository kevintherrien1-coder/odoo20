from odoo import models


class OfuneroFuneralCase(models.Model):
    _inherit = 'ofunero.funeral.case'

    def write(self, vals):
        result = super().write(vals)
        if vals.get('obituary_published'):
            self.env['project.task']._ofunero_auto_close('obituary', self)
        return result
