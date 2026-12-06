from odoo import fields, models


class OfuneroStaffRole(models.Model):
    _name = 'ofunero.staff.role'
    _description = 'Rôle du personnel'
    _order = 'sequence, name, id'

    name = fields.Char(string='Rôle', required=True, translate=True)
    sequence = fields.Integer(string='Séquence', default=10)
    active = fields.Boolean(string='Actif', default=True)
    color = fields.Integer(string='Couleur')
    employee_ids = fields.Many2many(
        'hr.employee', 'hr_employee_ofunero_staff_role_rel', 'role_id', 'employee_id', string='Employés')
