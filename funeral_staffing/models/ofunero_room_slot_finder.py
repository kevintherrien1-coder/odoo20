from odoo import api, fields, models
from odoo.fields import Domain


class OfuneroRoomSlotFinder(models.TransientModel):
    _inherit = 'ofunero.room.slot.finder'

    role_ids = fields.Many2many(
        'ofunero.staff.role', string='Personnel à prévoir',
        help="Pour chaque moment libre, la liste dit combien d'employés de ces rôles n'ont pas déjà un poste.")


class OfuneroRoomSlotFinderLine(models.TransientModel):
    _inherit = 'ofunero.room.slot.finder.line'

    staff_label = fields.Char(string='Personnel libre', compute='_compute_staff')
    staff_missing = fields.Boolean(compute='_compute_staff')

    @api.depends('date_start', 'date_end', 'finder_id.role_ids')
    def _compute_staff(self):
        for line in self:
            roles = line.finder_id.role_ids
            if not roles or not line.date_start or not line.date_end:
                line.staff_label, line.staff_missing = False, False
                continue
            free = line._get_free_employees(roles)
            line.staff_label = ' · '.join(
                f"{role.name} : {len(free[role])}" for role in roles)
            line.staff_missing = any(not free[role] for role in roles)

    def _get_free_employees(self, roles):
        """Return {role: employees of the role without a shift during the line's hours}."""
        self.ensure_one()
        # hr.employee.public: anyone who plans a ceremony may see who fills which role.
        employees = self.env['hr.employee.public'].search([('funeral_role_ids', 'in', roles.ids)])
        busy = self.env['ofunero.shift'].search(
            Domain('employee_id', 'in', employees.ids)
            & Domain('booking_id.state', 'in', ('confirmed', 'in_progress'))
            & Domain('date_start', '<', self.date_end)
            & Domain('date_end', '>', self.date_start)
        ).employee_id.ids
        return {
            role: employees.filtered(lambda e: role in e.funeral_role_ids and e.id not in busy)
            for role in roles
        }
