from odoo import models


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    def _action_done(self):
        """A validated flower delivery closes its « non validée » alert."""
        result = super()._action_done()
        # sudo: whoever validates the delivery may not read the purchase and the sale; only
        # the late delivery alert of the sale is closed, once all its deliveries are done.
        sales = self.sudo().filtered('is_dropship').purchase_id.funeral_sale_order_id
        for sale in sales.filtered(lambda order: not order._funeral_open_dropships()):
            sale.activity_ids.filtered(
                lambda activity: activity.summary == sale._funeral_delivery_alert_summary()
            ).action_feedback(feedback=self.env._("Livraison validée."))
        return result
