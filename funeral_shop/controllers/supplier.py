from odoo import http
from odoo.http import request
from odoo.tools import consteq

PRIVATE_HEADERS = {
    'Cache-Control': 'no-store',
    'Referrer-Policy': 'no-referrer',
    'X-Robots-Tag': 'noindex, nofollow',
}


class FlowerSupplierController(http.Controller):

    def _get_funeral_purchase(self, order_id, access_token):
        # sudo: the supplier has no account; the secret token of this order,
        # received by email, is the only way in, and only flower orders match.
        order = request.env['purchase.order'].sudo().browse(order_id).exists()
        if (
            not order
            or not order.funeral_booking_id
            or not order.access_token
            or not access_token
            or not consteq(order.access_token, access_token)
        ):
            return None
        return order

    # Opening the link changes nothing: email scanners follow links. Only the
    # button of the page, sent with POST, confirms the order.
    @http.route('/fleuriste/commande/<int:order_id>', type='http', auth='public', website=True,
                methods=['GET'], sitemap=False)
    def funeral_purchase(self, order_id, access_token=None):
        order = self._get_funeral_purchase(order_id, access_token)
        if not order:
            return request.not_found()
        response = request.render('funeral_shop.supplier_order_page', {
            'order': order,
            'access_token': access_token,
            # The token is in the address: no third-party code on this page.
            'funeral_private_page': True,
        })
        response.headers.update(PRIVATE_HEADERS)
        return response

    @http.route('/fleuriste/commande/<int:order_id>/confirmer', type='http', auth='public', website=True,
                methods=['POST'], sitemap=False)
    def funeral_purchase_confirm(self, order_id, access_token=None):
        order = self._get_funeral_purchase(order_id, access_token)
        if not order:
            return request.not_found()
        if order.state == 'purchase' and not order.acknowledged:
            order.action_acknowledge()
        return request.redirect('/fleuriste/commande/%d?access_token=%s' % (order.id, order.access_token))
