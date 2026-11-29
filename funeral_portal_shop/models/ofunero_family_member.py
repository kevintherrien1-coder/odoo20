from odoo import models


class OfuneroFamilyMember(models.Model):
    _inherit = 'ofunero.family.member'

    def _get_received_flowers(self):
        """Return the paid flower orders for the gatherings of the manager's
        deceased, newest first. Only the family manager gets any.
        """
        self.ensure_one()
        Order = self.env['sale.order']
        if self.portal_role != 'manager':
            return Order
        # sudo: portal users cannot read the orders of other buyers; the manager
        # reads those of their own deceased, and only the sender, card, flowers
        # and gathering are shown.
        return Order.sudo().search([
            ('funeral_booking_id.deceased_id', '=', self.deceased_id.id),
            ('state', '=', 'sale'),
        ], order='date_order desc, id desc')

    def _get_digest_news(self, since):
        news = super()._get_digest_news(since)
        flowers = self._get_received_flowers().filtered(lambda order: order.date_order > since)
        if flowers:
            news.append(self.env._("Nouvelles commandes de fleurs : %s", len(flowers)))
        return news
