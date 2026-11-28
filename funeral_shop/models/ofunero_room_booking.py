from datetime import timedelta

from odoo import fields, models
from odoo.fields import Domain


class OfuneroRoomBooking(models.Model):
    _inherit = 'ofunero.room.booking'

    def _get_flower_services(self):
        """Return the delivery services that can still deliver to this gathering."""
        self.ensure_one()
        now = fields.Datetime.now()
        if self.state != 'confirmed' or not self.show_on_obituary or self.date_start <= now:
            return self.env['ofunero.delivery.service']
        return self.location_id.delivery_service_ids.filtered(
            lambda service: service.active
            and self.date_start - timedelta(hours=service.notice_hours) >= now
        )

    def _get_flower_offer(self, website):
        """Return (services, products) that can be offered for this gathering.

        Only the suppliers having a published product are kept: without any
        product, both recordsets are empty.
        """
        Product = self.env['product.template']
        services = self._get_flower_services()
        if not services:
            return services, Product
        products = Product.search(Domain.AND([
            website.sale_product_domain(),
            Domain('is_published', '=', True),
            Domain('seller_ids.partner_id', 'in', services.supplier_id.ids),
        ]))
        services = services.filtered(lambda s: s.supplier_id in products.seller_ids.partner_id)
        return services, products
