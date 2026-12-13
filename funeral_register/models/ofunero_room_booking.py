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

    # Transfer and visitation data shown in the register: their changes go to the case history.
    _REGISTER_TRACKED = ('location_id', 'room_id', 'date_start', 'date_end', 'done_date', 'state',
                         'carrier_partner_id', 'carrier_driver_name')

    def _get_register_label(self):
        self.ensure_one()
        if self.event_type == 'transfer':
            return self.env._("Transfert « %s »", self.name)
        return self.env._("Exposition « %s »", self.name)

    def _register_tracked(self):
        return self.filtered(lambda b: b.case_id and b.event_type in ('transfer', 'visitation'))

    def _register_values(self):
        self.ensure_one()
        values = {}
        for name in self._REGISTER_TRACKED:
            field = self._fields[name]
            value = self[name]
            if field.type == 'many2one':
                value = value.display_name or ''
            elif field.type == 'selection':
                value = dict(field._description_selection(self.env)).get(value, '')
            elif field.type == 'datetime' and value:
                value = fields.Datetime.context_timestamp(self, value).strftime('%d/%m/%Y %H:%M')
            values[name] = value or ''
        return values

    @api.model_create_multi
    def create(self, vals_list):
        bookings = super().create(vals_list)
        for booking in bookings._register_tracked():
            booking.case_id._post_register_note(self.env._("%s ajouté au dossier.", booking._get_register_label()), [])
        return bookings

    def write(self, vals):
        tracked = self._register_tracked() if set(vals) & set(self._REGISTER_TRACKED) else self.browse()
        before = {booking.id: booking._register_values() for booking in tracked}
        result = super().write(vals)
        for booking in tracked:
            after = booking._register_values()
            changes = [
                '%s : %s → %s' % (self._fields[name]._description_string(self.env), before[booking.id][name] or '—',
                                  after[name] or '—')
                for name in self._REGISTER_TRACKED if before[booking.id][name] != after[name]
            ]
            if changes:
                booking.case_id._post_register_note(
                    self.env._("%s modifié :", booking._get_register_label()), changes)
        return result

    @api.ondelete(at_uninstall=False)
    def _unlink_except_register_transfer(self):
        transfers = self.filtered(lambda b: b.case_id and b.event_type == 'transfer' and b.state != 'cancelled')
        for transfer in transfers:
            transfer.case_id._check_register_retention(self.env._("le transfert « %s »", transfer.name))

    def unlink(self):
        for booking in self._register_tracked():
            booking.case_id._post_register_note(self.env._("%s supprimé.", booking._get_register_label()), [])
        return super().unlink()
