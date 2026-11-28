from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.fields import Domain

# Flowers are requested this long before the gathering starts.
DELIVERY_MARGIN = timedelta(hours=2)
# A change to one of these affects the flowers already ordered.
ORDER_FIELDS = ('date_start', 'room_id', 'location_id', 'deceased_id', 'state')


class OfuneroRoomBooking(models.Model):
    _inherit = 'ofunero.room.booking'

    flower_order_ids = fields.One2many('sale.order', 'funeral_booking_id', string='Commandes de fleurs')

    def write(self, vals):
        watched = [name for name in ORDER_FIELDS if name in vals]
        before = {booking: [booking[name] for name in watched] for booking in self} if watched else {}
        res = super().write(vals)
        for booking, values in before.items():
            if values != [booking[name] for name in watched]:
                booking._alert_flower_orders()
        return res

    @api.ondelete(at_uninstall=False)
    def _unlink_except_flower_orders(self):
        # sudo: who manages bookings may not be allowed to read sales orders.
        if self.sudo().flower_order_ids.filtered(lambda order: order.state == 'sale'):
            raise UserError(self.env._(
                "Des fleurs ont été commandées pour ce rassemblement : annulez la réservation au lieu de la supprimer."
            ))

    def _alert_flower_orders(self):
        # sudo: who manages bookings may not be allowed to read sales orders.
        for order in self.sudo().flower_order_ids.filtered(lambda order: order.state == 'sale'):
            order._funeral_alert(
                self.env._("Rassemblement modifié : aviser le fleuriste"),
                self.env._("La réservation « %s » a changé après la commande de fleurs.", order.funeral_booking_id.name),
            )

    def _get_flower_deadline(self, service):
        """Return the last moment to order from the supplier of ``service``."""
        self.ensure_one()
        return self.date_start - max(timedelta(hours=service.notice_hours), DELIVERY_MARGIN)

    def _get_flower_services(self):
        """Return the delivery services that can still deliver to this gathering."""
        self.ensure_one()
        if self.state != 'confirmed' or not self.show_on_obituary:
            return self.env['ofunero.delivery.service']
        now = fields.Datetime.now()
        return self.location_id.delivery_service_ids.filtered(
            lambda service: service.active and self._get_flower_deadline(service) >= now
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
            Domain('is_funeral_flower', '=', True),
            Domain('seller_ids.partner_id', 'in', services.supplier_id.ids),
        ]))
        services = services.filtered(lambda s: s.supplier_id in products.seller_ids.partner_id)
        return services, products
