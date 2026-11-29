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
