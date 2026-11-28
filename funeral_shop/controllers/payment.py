from odoo.exceptions import ValidationError
from odoo.http import request

from odoo.addons.website_sale.controllers.payment import PaymentPortal


class FlowerPaymentPortal(PaymentPortal):

    def _validate_transaction_for_order(self, transaction, sale_order):
        super()._validate_transaction_for_order(transaction, sale_order)
        if sale_order._get_funeral_flower_lines():
            # Raising rolls the transaction back.
            if error := sale_order._get_funeral_cart_error():
                raise ValidationError(error)
            # sudo: the buyer cannot read the provider settings.
            if not transaction.sudo().provider_id._is_immediate_payment():
                raise ValidationError(request.env._("Les fleurs se paient en ligne, au moment de la commande."))
