from odoo import api, fields, models


class ResPartner(models.Model):
    _inherit = 'res.partner'

    funeral_location_type = fields.Selection(
        selection_add=[
            ('hospital', 'Hôpital'),
            ('residence', 'Résidence / CHSLD'),
            ('home', 'Domicile'),
        ],
        ondelete={'hospital': 'set null', 'residence': 'set null', 'home': 'set null'},
    )

    @api.model_create_multi
    def create(self, vals_list):
        partners = super().create(vals_list)
        partners._request_funeral_geolocation()
        return partners

    def write(self, vals):
        res = super().write(vals)
        if vals.keys() & (set(self._display_address_depends()) | {'is_funeral_location'}):
            self._request_funeral_geolocation()
        return res

    def _request_funeral_geolocation(self):
        """Places of the operations (transfer pickup, church, cemetery) are put on
        the map: their GPS position is asked to the geocoder (OpenStreetMap by
        default) by the cron of base_geolocalize, in the background. Other contacts
        are left alone: their address is never sent.
        """
        partners = self.filtered(lambda p: (
            p.is_funeral_location and (p.street or p.city) and not p.should_be_geolocalized
            and not (p.partner_latitude or p.partner_longitude)
        ))
        if not partners:
            return
        partners.should_be_geolocalized = True
        cron = self.env.ref('base_geolocalize.ir_cron_geolocalize_required_partners', raise_if_not_found=False)
        if cron:
            cron.sudo()._trigger()
