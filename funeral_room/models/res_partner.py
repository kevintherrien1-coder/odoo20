from odoo import fields, models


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
