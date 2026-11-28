from datetime import timedelta

from odoo import http
from odoo.http import request

from odoo.addons.funeral_deceased.controllers.obituary import format_date_fr, format_time_fr
from odoo.addons.funeral_room.controllers.obituary import RoomBookingObituaryController


class FlowerObituaryController(RoomBookingObituaryController):

    def _prepare_obituary_booking_values(self, booking):
        values = super()._prepare_obituary_booking_values(booking)
        _services, products = booking._get_flower_offer(request.env.website)
        values['flowers_url'] = products and '%s/fleurs/%d' % (
            booking.deceased_id.get_obituary_url(), booking.id)
        return values

    @http.route('/avis-de-deces/<string:slug>/fleurs/<int:booking_id>', type='http', auth='public',
                website=True, sitemap=False)
    def obituary_flowers(self, slug, booking_id, **kwargs):
        partner = self._get_obituary_partner(slug)
        if not partner:
            return request.not_found()
        # sudo: the public user cannot read bookings, delivery services or
        # vendor prices; the booking is limited to this published obituary and
        # only the values below and public products are rendered.
        booking = request.env['ofunero.room.booking'].sudo().search([
            ('id', '=', booking_id),
            ('deceased_id', '=', partner.id),
        ])
        if booking:
            services, products = booking._get_flower_offer(request.env.website)
        if not booking or not products:
            return request.redirect(partner.get_obituary_url())
        # Browsed again without sudo: the page renders them with public rights.
        products = request.env['product.template'].browse(products.ids)
        prices = products._get_sales_prices(
            request.pricelist, request.fiscal_position, request.env.website)
        deadline = self._to_local(max(
            booking.date_start - timedelta(hours=service.notice_hours) for service in services
        ))
        return request.render('funeral_shop.obituary_flowers_page', {
            'name': partner.name,
            'obituary_url': partner.get_obituary_url(),
            'event': self._prepare_obituary_booking_values(booking),
            'deadline': '%s à %s' % (format_date_fr(deadline), format_time_fr(deadline)),
            'delivery_fee': min(services.mapped('delivery_fee')),
            'fee_currency': request.env.website.sudo().company_id.currency_id,
            'several_services': len(services) > 1,
            'products': products,
            'prices': prices,
            'price_currency': request.env.website.currency_id,
        })
