from odoo import http
from odoo.http import request

from odoo.addons.funeral_deceased.controllers.obituary import format_date_fr
from odoo.addons.funeral_portal.controllers.portal import FamilyPortal
from odoo.addons.funeral_room.controllers.obituary import RoomBookingObituaryController


class FamilyFlowersPortal(FamilyPortal):

    def _prepare_family_values(self, member):
        values = super()._prepare_family_values(member)
        if values['is_manager']:
            values['flowers'] = [
                self._prepare_flower_values(order) for order in member._get_received_flowers()
            ]
        return values

    @http.route('/my/defunt/<int:case_id>/fleurs', type='http', auth='user', website=True, sitemap=False)
    def family_flowers(self, case_id, **kwargs):
        member = self._get_family_member(case_id, manager=True)
        values = self._prepare_family_screen_values(member, back_path='/autres')
        values['flowers'] = [self._prepare_flower_values(order) for order in member._get_received_flowers()]
        return self._render_screen('funeral_portal_shop.portal_family_flowers', values)

    def _prepare_flower_values(self, order):
        """Plain values of one order; ``order`` is sudo-ed. No price and nothing
        about the buyer but the sender they typed.
        """
        gatherings = RoomBookingObituaryController()
        booking = order.funeral_booking_id
        gathering = gatherings._prepare_obituary_booking_values(booking)
        return {
            'sender': order.funeral_sender or request.env._("Expéditeur non précisé"),
            'card_message': order.funeral_card_message or '',
            'flowers': [
                '%g x %s' % (line.product_uom_qty, line.product_id.name)
                for line in order._get_funeral_flower_lines()
            ],
            'ordered_on': format_date_fr(gatherings._to_local(order.date_order)),
            'gathering': '%s, %s' % (gathering['title'], gathering['when']),
        }
