from odoo import models


class PaymentProvider(models.Model):
    _inherit = 'payment.provider'

    def _find_available_providers(self, *args, sale_order_id=None, **kwargs):
        providers = super()._find_available_providers(*args, sale_order_id=sale_order_id, **kwargs)
        order = self.env['sale.order'].browse(sale_order_id).exists()
        if order and order._get_funeral_flower_lines():
            providers = providers.filtered(lambda provider: provider._is_immediate_payment())
        return providers

    def _is_immediate_payment(self):
        """Flowers are ordered from the supplier as soon as the sale is confirmed:
        no wire transfer nor authorization captured later."""
        self.ensure_one()
        return self.code != 'custom' and not self.capture_manually
