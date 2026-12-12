from odoo import fields, models


class OfuneroWorkItem(models.Model):
    _inherit = 'ofunero.work.item'

    next_step = fields.Char(related='task_id.assist_next_label', string='Prochaine étape')
