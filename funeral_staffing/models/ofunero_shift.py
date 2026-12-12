from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import ValidationError
from odoo.fields import Domain
from odoo.tools import SQL, format_datetime

from .ofunero_staff_need import RESOURCE_TYPES


class OfuneroShift(models.Model):
    _name = 'ofunero.shift'
    _description = 'Poste du personnel ou véhicule'
    _order = 'date_start, booking_id, resource_type, role_id, id'

    booking_id = fields.Many2one(
        'ofunero.room.booking', string='Opération', required=True, index=True, ondelete='cascade')
    booking_state = fields.Selection(related='booking_id.state', string="État de l'opération")
    case_id = fields.Many2one(related='booking_id.case_id', store=True, index='btree_not_null')
    case_deceased_name = fields.Char(related='booking_id.case_deceased_name')
    location_id = fields.Many2one(related='booking_id.location_id', store=True)
    room_id = fields.Many2one(related='booking_id.room_id')
    resource_type = fields.Selection(RESOURCE_TYPES, string='Ressource', required=True, default='employee')
    role_id = fields.Many2one('ofunero.staff.role', string='Rôle', index=True, ondelete='restrict')
    vehicle_category_id = fields.Many2one(
        'fleet.vehicle.model.category', string='Catégorie de véhicule', ondelete='restrict')
    employee_id = fields.Many2one('hr.employee', string='Employé', index='btree_not_null', ondelete='restrict')
    vehicle_id = fields.Many2one('fleet.vehicle', string='Véhicule', index='btree_not_null', ondelete='restrict')
    user_id = fields.Many2one(related='employee_id.user_id', store=True, string='Utilisateur')
    minutes_before = fields.Integer(string='Arrivée avant (min)', default=0)
    minutes_after = fields.Integer(string='Départ après (min)', default=0)
    date_start = fields.Datetime(
        string='Début', compute='_compute_dates', store=True, readonly=False, precompute=True, required=True)
    date_end = fields.Datetime(
        string='Fin', compute='_compute_dates', store=True, readonly=False, precompute=True, required=True)
    state = fields.Selection(
        [('open', 'À combler'), ('assigned', 'Assigné')], string='État',
        compute='_compute_state', store=True)
    name = fields.Char(string='Poste', compute='_compute_name')
    notes = fields.Char(string='Consignes')

    _date_end_after_start = models.Constraint(
        'CHECK (date_end > date_start)', "La fin d'un poste doit suivre son début.")

    @api.depends('booking_id.date_start', 'booking_id.date_end', 'minutes_before', 'minutes_after')
    def _compute_dates(self):
        # A shift follows its operation; an operation without end lasts one hour.
        for shift in self:
            booking = shift.booking_id
            if not booking.date_start:
                continue
            end = booking.date_end or booking.date_start + timedelta(hours=1)
            shift.date_start = booking.date_start - timedelta(minutes=shift.minutes_before)
            shift.date_end = end + timedelta(minutes=shift.minutes_after)

    @api.depends('resource_type', 'employee_id', 'vehicle_id')
    def _compute_state(self):
        for shift in self:
            resource = shift.employee_id if shift.resource_type == 'employee' else shift.vehicle_id
            shift.state = 'assigned' if resource else 'open'

    @api.depends('resource_type', 'role_id', 'vehicle_category_id', 'employee_id', 'vehicle_id', 'booking_id.name')
    def _compute_name(self):
        for shift in self:
            if shift.resource_type == 'employee':
                what = shift.role_id.name or self.env._("Employé")
                who = shift.employee_id.name
            else:
                what = shift.vehicle_category_id.name or self.env._("Véhicule")
                who = shift.vehicle_id.name
            label = f"{what} : {who}" if who else self.env._("%s (à combler)", what)
            shift.name = f"{label} – {shift.booking_id.name}" if shift.booking_id.name else label

    @api.onchange('resource_type')
    def _onchange_resource_type(self):
        if self.resource_type == 'employee':
            self.vehicle_id = self.vehicle_category_id = False
        else:
            self.employee_id = self.role_id = False

    @api.constrains('resource_type', 'employee_id', 'vehicle_id')
    def _check_resource_type(self):
        for shift in self:
            if shift.resource_type == 'employee' and shift.vehicle_id or (
                    shift.resource_type == 'vehicle' and shift.employee_id):
                raise ValidationError(self.env._("Un poste reçoit soit un employé, soit un véhicule."))

    @api.constrains('employee_id', 'vehicle_id', 'date_start', 'date_end')
    def _check_availability(self):
        shifts = self.filtered(lambda s: s.booking_id.state in ('confirmed', 'in_progress') and (s.employee_id or s.vehicle_id))
        if not shifts:
            return
        # Serialize the shifts of a person or vehicle, as for the rooms.
        if employees := shifts.employee_id:
            self.env.execute_query(SQL(
                "SELECT id FROM hr_employee WHERE id IN %s FOR UPDATE", tuple(employees.ids)))
        if vehicles := shifts.vehicle_id:
            self.env.execute_query(SQL(
                "SELECT id FROM fleet_vehicle WHERE id IN %s FOR UPDATE", tuple(vehicles.ids)))
        for shift, other in shifts._get_conflicting_shifts().items():
            raise ValidationError(self.env._(
                "%(resource)s est déjà pris du %(start)s au %(end)s (%(name)s).",
                resource=(shift.employee_id or shift.vehicle_id).name,
                start=format_datetime(self.env, other.date_start, dt_format='short'),
                end=format_datetime(self.env, other.date_end, dt_format='short'),
                name=other.booking_id.display_name,
            ))

    def _get_conflicting_shifts(self):
        """Return {shift: first other shift of the same employee or vehicle that overlaps it}.

        Shifts of a cancelled operation never conflict.
        """
        shifts = self.filtered(lambda s: (s.employee_id or s.vehicle_id) and s.date_start and s.date_end)
        if not shifts:
            return {}
        domain = Domain('booking_id.state', 'in', ('confirmed', 'in_progress')) & Domain.OR(
            (Domain('employee_id', '=', shift.employee_id.id) if shift.employee_id
             else Domain('vehicle_id', '=', shift.vehicle_id.id))
            & Domain('date_start', '<', shift.date_end)
            & Domain('date_end', '>', shift.date_start)
            for shift in shifts
        )
        candidates = self.search(domain)
        conflicts = {}
        for shift in shifts:
            others = candidates.filtered(
                lambda o: o.id != shift._origin.id
                and (o.employee_id == shift.employee_id if shift.employee_id else o.vehicle_id == shift.vehicle_id)
                and o.date_start < shift.date_end and o.date_end > shift.date_start
            )
            if others:
                conflicts[shift] = others[0]
        return conflicts

    def action_open_booking(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'ofunero.room.booking',
            'res_id': self.booking_id.id,
            'views': [(False, 'form')],
        }
