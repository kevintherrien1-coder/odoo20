from odoo import fields, models
from odoo.exceptions import UserError


class AccountPayment(models.Model):
    _inherit = 'account.payment'

    trust_account_id = fields.Many2one(
        'ofunero.trust.account', string='Contrat de préarrangement', index='btree_not_null',
        domain="[('buyer_id', '=', partner_id), ('state', 'in', ('active', 'default', 'executed'))]",
        help="Paiement perçu en vertu d'un contrat de préarrangement : sa part à déposer en "
             "fidéicommis est due dans les 45 jours.")
    trust_movement_ids = fields.One2many('ofunero.trust.movement', 'payment_id', string='Perception')

    def action_post(self):
        trust_payments = self.filtered(
            lambda pay: pay.trust_account_id and pay.payment_type == 'inbound' and not pay.trust_movement_ids)
        for payment in trust_payments:
            payment.trust_account_id._check_can_collect(payment.date)
        res = super().action_post()
        for payment in trust_payments:
            payment.trust_account_id._record_collection(payment.amount, payment.date, payment=payment)
        return res

    def _unlink_trust_collection(self):
        movements = self.trust_movement_ids
        if movements.filtered('deposit_ids'):
            raise UserError(self.env._(
                "Ce paiement est déjà déposé en fidéicommis : faites plutôt un remboursement."))
        # sudo: the collection of a payment follows its payment. Whoever may
        # reset or cancel the payment removes its record, never deposited
        # (checked above); trust users cannot delete movements themselves.
        movements.sudo().unlink()

    def action_draft(self):
        self._unlink_trust_collection()
        return super().action_draft()

    def action_cancel(self):
        self._unlink_trust_collection()
        return super().action_cancel()
