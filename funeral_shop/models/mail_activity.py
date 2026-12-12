from odoo import models


class MailActivity(models.Model):
    _inherit = 'mail.activity'

    def action_open_document(self):
        """The late flower delivery alert opens the delivery to validate, not the sale."""
        self.ensure_one()
        if self.res_model == 'sale.order':
            order = self.env['sale.order'].browse(self.res_id)
            if order.has_access('read') and self.summary == order._funeral_delivery_alert_summary():
                deliveries = order._funeral_open_dropships()
                if deliveries and deliveries.has_access('write'):
                    return order._get_action_view_picking(deliveries)
        return super().action_open_document()
