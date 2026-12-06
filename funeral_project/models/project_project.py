from odoo import fields, models


class ProjectProject(models.Model):
    _inherit = 'project.project'

    case_id = fields.Many2one(
        'ofunero.funeral.case', string='Dossier funéraire', index='btree_not_null', ondelete='set null',
        copy=False)
