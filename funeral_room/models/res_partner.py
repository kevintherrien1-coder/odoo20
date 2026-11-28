from odoo import api, fields, models


class ResPartner(models.Model):
    _inherit = 'res.partner'

    is_funeral_location = fields.Boolean(string='Lieu de rassemblement')
    funeral_location_type = fields.Selection(
        selection=[
            ('funeral_home', 'Salon funéraire'),
            ('church', 'Église'),
            ('cemetery', 'Cimetière'),
            ('other', 'Autre'),
        ],
        string='Type de lieu',
    )
    is_internal_location = fields.Boolean(string='Établissement interne')
    room_ids = fields.One2many('ofunero.room', 'location_id', string='Salles')
    delivery_service_ids = fields.One2many('ofunero.delivery.service', 'location_id', string='Dessertes')
    room_booking_ids = fields.One2many('ofunero.room.booking', 'deceased_id', string='Réservations de salle')
    room_booking_count = fields.Integer(
        string='Nombre de réservations de salle',
        compute='_compute_room_booking_count',
    )

    @api.depends('room_booking_ids.state')
    def _compute_room_booking_count(self):
        count_per_partner = dict(self.env['ofunero.room.booking']._read_group(
            domain=[('deceased_id', 'in', self.ids), ('state', '=', 'confirmed')],
            groupby=['deceased_id'],
            aggregates=['__count'],
        ))
        for partner in self:
            partner.room_booking_count = count_per_partner.get(partner, 0)

    def action_view_room_calendar(self):
        # No domain: every booking is shown, to see which rooms are free.
        self.ensure_one()
        action = self.env['ir.actions.actions']._for_xml_id('funeral_room.ofunero_room_booking_action')
        action['context'] = {'search_default_filter_confirmed': 1, 'default_deceased_id': self.id}
        return action
