from odoo import fields, models


class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    funeral_role_ids = fields.Many2many(
        'ofunero.staff.role', 'hr_employee_ofunero_staff_role_rel', 'employee_id', 'role_id',
        string='Rôles au salon', help="Postes que l'employé peut combler (Accueil, Porteur, Chauffeur...).")


class HrEmployeePublic(models.Model):
    _inherit = 'hr.employee.public'

    # Same table as on hr.employee: every employee can see who fills which role
    # (needed to pick an employee for a shift without HR rights).
    funeral_role_ids = fields.Many2many(
        'ofunero.staff.role', 'hr_employee_ofunero_staff_role_rel', 'employee_id', 'role_id',
        string='Rôles au salon', readonly=True)
