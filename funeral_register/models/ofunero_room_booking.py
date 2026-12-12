from odoo import api, fields, models


class OfuneroRoomBooking(models.Model):
    _inherit = 'ofunero.room.booking'

    carrier_partner_id = fields.Many2one(
        'res.partner', string='Transporteur sous contrat', ondelete='restrict',
        domain=[('is_company', '=', True)],
        help="Entreprise qui a fait le transport pour le salon, s'il y a lieu (registre, art. 33).")
    carrier_driver_name = fields.Char(
        string='Personne qui a fait le transport',
        help="Pour un transporteur sous contrat : le nom de son employé. Sinon, le personnel "
             "assigné à l'onglet « Personnel et véhicules » est repris.")
    register_duration = fields.Float(string='Durée (h)', compute='_compute_register_duration')
    register_transport_names = fields.Char(
        string='Fait par', compute='_compute_register_transport_names')

    @api.depends('date_start', 'date_end')
    def _compute_register_duration(self):
        for booking in self:
            if booking.date_start and booking.date_end and booking.date_end > booking.date_start:
                booking.register_duration = (booking.date_end - booking.date_start).total_seconds() / 3600
            else:
                booking.register_duration = 0.0

    @api.depends('carrier_driver_name', 'shift_ids.employee_id', 'shift_ids.resource_type')
    def _compute_register_transport_names(self):
        for booking in self:
            # sudo: the name of the assigned employee only, as the shift list already shows it.
            employees = booking.sudo().shift_ids.filtered(lambda s: s.resource_type == 'employee').employee_id
            names = [booking.carrier_driver_name] if booking.carrier_driver_name else employees.mapped('name')
            booking.register_transport_names = ', '.join(names)
