# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from odoo import api, models


class ResUsers(models.Model):
    _inherit = 'res.users'

    @api.model
    def get_default_leaflet_position(self, model_name):
        """Without a position for the company, center the map on our own place."""
        position = super().get_default_leaflet_position(model_name)
        if position['lat'] or position['lng']:
            return position
        location = self.env['res.partner'].search([
            ('is_funeral_location', '=', True), ('is_internal_location', '=', True),
            '|', ('partner_latitude', '!=', 0), ('partner_longitude', '!=', 0),
        ], limit=1)
        return {'lat': location.partner_latitude, 'lng': location.partner_longitude} if location else position
