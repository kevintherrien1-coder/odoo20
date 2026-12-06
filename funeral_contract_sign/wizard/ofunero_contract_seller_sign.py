from odoo import fields, models


class OfuneroContractSellerSign(models.TransientModel):
    _name = 'ofunero.contract.seller.sign'
    _description = 'Signature du contrat par le salon'

    order_id = fields.Many2one('sale.order', string='Contrat', required=True, readonly=True)
    name = fields.Char(string='Nom du signataire', required=True)
    signature = fields.Image(string='Signature', required=True, max_width=1024, max_height=1024)

    def action_sign(self):
        self.ensure_one()
        self.order_id._sign_as_seller(self.name, self.signature)
        return {'type': 'ir.actions.act_window_close'}
