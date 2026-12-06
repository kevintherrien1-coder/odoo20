from odoo import api, fields, models


class OfuneroTrustCollectionWizard(models.TransientModel):
    _name = 'ofunero.trust.collection.wizard'
    _description = 'Enregistrer un paiement de préarrangement'

    account_id = fields.Many2one('ofunero.trust.account', string='Contrat', required=True)
    currency_id = fields.Many2one(related='account_id.currency_id')
    amount = fields.Monetary(string='Montant', required=True)
    date = fields.Date(string='Perçu le', required=True, default=fields.Date.context_today)
    journal_id = fields.Many2one(
        'account.journal', string='Journal',
        domain="[('type', 'in', ('bank', 'cash')), ('company_id', '=', company_id)]",
        help="Vide : la perception est notée au registre sans créer de paiement comptable "
             "(paiement déjà saisi ailleurs).")
    company_id = fields.Many2one(related='account_id.company_id')
    reference = fields.Char(string='Référence')
    deposit_required = fields.Monetary(compute='_compute_deposit_required', string='À déposer en fidéicommis')

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        account = self.env['ofunero.trust.account'].browse(res.get('account_id'))
        if account and 'amount' in fields_list:
            next_installment = account.installment_ids.filtered(lambda inst: inst.state != 'paid')[:1]
            res['amount'] = (next_installment.amount - next_installment.amount_paid) if next_installment \
                else account.amount_remaining
        return res

    @api.depends('account_id', 'amount')
    def _compute_deposit_required(self):
        for wizard in self:
            wizard.deposit_required = wizard.account_id._get_deposit_required(wizard.amount) \
                if wizard.account_id else 0.0

    def action_confirm(self):
        self.ensure_one()
        account = self.account_id
        account._check_can_collect(self.date)
        if self.journal_id:
            payment = self.env['account.payment'].create({
                'payment_type': 'inbound',
                'partner_type': 'customer',
                'partner_id': account.buyer_id.id,
                'amount': self.amount,
                'date': self.date,
                'journal_id': self.journal_id.id,
                'memo': self.reference or account.name,
                'trust_account_id': account.id,
            })
            payment.action_post()
        else:
            account._record_collection(self.amount, self.date, reference=self.reference)
        return {'type': 'ir.actions.act_window_close'}
