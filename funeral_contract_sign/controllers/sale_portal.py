from odoo import http
from odoo.exceptions import AccessError, MissingError
from odoo.http import request

from odoo.addons.sale.controllers.portal import CustomerPortal


class FuneralContractSalePortal(CustomerPortal):
    """A contract of a funeral case is signed only on the screens of
    ``/my/contrat``, which follow the law; the standard page leads there."""

    def _get_funeral_contract(self, order_id, access_token):
        try:
            order_sudo = self._document_check_access('sale.order', order_id, access_token=access_token)
        except (AccessError, MissingError):
            return None
        return order_sudo if order_sudo.case_id else None

    @http.route()
    def portal_order_page(self, order_id, report_type=None, access_token=None, **kw):
        order_sudo = None if report_type else self._get_funeral_contract(order_id, access_token)
        if order_sudo:
            return request.redirect(order_sudo.get_portal_url())
        return super().portal_order_page(order_id, report_type=report_type, access_token=access_token, **kw)

    @http.route()
    def portal_quote_accept(self, order_id, access_token=None, name=None, signature=None):
        access_token = access_token or request.httprequest.args.get('access_token')
        if self._get_funeral_contract(order_id, access_token):
            return {'error': request.env._("Signez ce contrat à partir du lien reçu par courriel.")}
        return super().portal_quote_accept(order_id, access_token=access_token, name=name, signature=signature)

    @http.route()
    def portal_quote_decline(self, order_id, access_token=None, decline_message=None, **kwargs):
        order_sudo = self._get_funeral_contract(order_id, access_token)
        if order_sudo:
            return request.redirect(order_sudo.get_portal_url())
        return super().portal_quote_decline(
            order_id, access_token=access_token, decline_message=decline_message, **kwargs)
