from odoo import http
from odoo.http import request

from odoo.addons.funeral_deceased.controllers.obituary import format_date_fr, format_time_fr
from odoo.addons.funeral_room.controllers.obituary import RoomBookingObituaryController

CARD_MESSAGE_MAX_LENGTH = 500
SENDER_MAX_LENGTH = 100


class FlowerObituaryController(RoomBookingObituaryController):

    def _prepare_obituary_booking_values(self, booking):
        values = super()._prepare_obituary_booking_values(booking)
        _services, products = booking._get_flower_offer(request.env.website)
        values['flowers_url'] = products and '%s/fleurs/%d' % (
            booking.deceased_id.get_obituary_url(), booking.id)
        return values

    def _get_flower_context(self, slug, booking_id):
        """Return (partner, booking, services, products), or None for the partner
        when the obituary is not public."""
        partner = self._get_obituary_partner(slug)
        if not partner:
            return None, None, None, None
        # sudo: the public user cannot read bookings, delivery services or
        # vendor prices; the booking is limited to this published obituary and
        # only public values are rendered or added to the visitor's own cart.
        booking = request.env['ofunero.room.booking'].sudo().search([
            ('id', '=', booking_id),
            ('deceased_id', '=', partner.id),
        ])
        if not booking:
            return partner, booking, None, None
        services, products = booking._get_flower_offer(request.env.website)
        return partner, booking, services, products

    def _render_flowers(self, partner, booking, services, products, **extra):
        # Browsed again without sudo: the page renders them with public rights.
        public_products = request.env['product.template'].browse(products.ids)
        prices = public_products._get_sales_prices(
            request.pricelist, request.fiscal_position, request.env.website)
        deadline = self._to_local(max(booking._get_flower_deadline(service) for service in services))
        return request.render('funeral_shop.obituary_flowers_page', {
            'name': partner.name,
            'obituary_url': partner.get_obituary_url(),
            'cart_url': '%s/fleurs/%d/panier' % (partner.get_obituary_url(), booking.id),
            'event': self._prepare_obituary_booking_values(booking),
            'deadline': '%s à %s' % (format_date_fr(deadline), format_time_fr(deadline)),
            'delivery_fee': min(services.mapped('delivery_fee')),
            'fee_currency': request.env.website.sudo().company_id.currency_id,
            'several_services': len(services) > 1,
            'products': public_products,
            'prices': prices,
            'price_currency': request.env.website.currency_id,
            'card_message': '',
            'sender': '',
            'conflict_product_id': False,
            **extra,
        })

    @http.route('/avis-de-deces/<string:slug>/fleurs/<int:booking_id>', type='http', auth='public',
                website=True, sitemap=False)
    def obituary_flowers(self, slug, booking_id, **kwargs):
        partner, booking, services, products = self._get_flower_context(slug, booking_id)
        if not partner:
            return request.not_found()
        if not products:
            return request.redirect(partner.get_obituary_url())
        return self._render_flowers(partner, booking, services, products)

    @http.route('/avis-de-deces/<string:slug>/fleurs/<int:booking_id>/panier', type='http', auth='public',
                website=True, methods=['POST'], sitemap=False)
    def obituary_flowers_add(self, slug, booking_id, product_id=None, card_message='', sender='',
                             replace=None, **kwargs):
        partner, booking, services, products = self._get_flower_context(slug, booking_id)
        if not partner:
            return request.not_found()
        if not products:
            return request.redirect(partner.get_obituary_url())
        variant = products.product_variant_ids.filtered(lambda p: str(p.id) == product_id)
        if not variant:
            return request.redirect('%s/fleurs/%d' % (partner.get_obituary_url(), booking.id))
        card_message = (card_message or '').strip()[:CARD_MESSAGE_MAX_LENGTH]
        sender = (sender or '').strip()[:SENDER_MAX_LENGTH]
        supplier = variant.product_tmpl_id.seller_ids.partner_id

        cart = request.cart
        if cart and cart.order_line and (
            cart.funeral_booking_id != booking or cart.funeral_supplier_id != supplier
        ):
            if not replace:
                return self._render_flowers(
                    partner, booking, services, products,
                    card_message=card_message, sender=sender, conflict_product_id=variant.id)
            cart.order_line.unlink()
        cart = cart or request.env.website._create_cart()
        cart.write({
            'funeral_booking_id': booking.id,
            'funeral_supplier_id': supplier.id,
            'funeral_card_message': card_message,
            'funeral_sender': sender,
        })
        cart._cart_add(variant.id, 1)
        return request.redirect('/shop/cart')
