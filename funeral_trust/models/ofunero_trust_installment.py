from odoo import api, fields, models
from odoo.tools import float_compare, float_is_zero


class OfuneroTrustInstallment(models.Model):
    """Planned payment of a contract paid by installments.

    The sums collected are allocated to the installments in order of due date.
    """
    _name = 'ofunero.trust.installment'
    _description = 'Versement prévu'
    _order = 'date_due, id'

    account_id = fields.Many2one(
        'ofunero.trust.account', string='Contrat', required=True, ondelete='cascade', index=True)
    currency_id = fields.Many2one(related='account_id.currency_id')
    date_due = fields.Date(string='Échéance', required=True)
    amount = fields.Monetary(string='Montant', required=True)
    amount_paid = fields.Monetary(compute='_compute_paid', string='Payé')
    state = fields.Selection(
        [('due', 'À venir'), ('partial', 'Payé en partie'), ('paid', 'Payé'), ('late', 'En retard')],
        compute='_compute_paid', string='État')

    @api.depends('amount', 'date_due', 'account_id.amount_collected', 'account_id.amount_refunded',
                 'account_id.installment_ids.amount')
    def _compute_paid(self):
        today = fields.Date.context_today(self)
        for account in self.account_id:
            available = account.amount_collected - account.amount_refunded
            for installment in account.installment_ids.sorted(lambda inst: (inst.date_due, inst.id)):
                paid = min(max(available, 0.0), installment.amount)
                available -= paid
                installment.amount_paid = paid
                rounding = account.currency_id.rounding
                if float_compare(paid, installment.amount, precision_rounding=rounding) >= 0:
                    installment.state = 'paid'
                elif installment.date_due < today:
                    installment.state = 'late'
                elif not float_is_zero(paid, precision_rounding=rounding):
                    installment.state = 'partial'
                else:
                    installment.state = 'due'
        for installment in self.filtered(lambda inst: not inst.account_id):
            installment.amount_paid = 0.0
            installment.state = 'due'
