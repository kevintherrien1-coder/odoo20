from dateutil.relativedelta import relativedelta

from odoo import api, fields, models
from odoo.exceptions import UserError

INTERVALS = {'month': relativedelta(months=1), 'quarter': relativedelta(months=3), 'year': relativedelta(years=1)}


class OfuneroTrustInstallmentWizard(models.TransientModel):
    _name = 'ofunero.trust.installment.wizard'
    _description = 'Planifier les versements'

    account_id = fields.Many2one('ofunero.trust.account', string='Contrat', required=True)
    currency_id = fields.Many2one(related='account_id.currency_id')
    amount_total = fields.Monetary(string='Montant à étaler', required=True)
    count = fields.Integer(string='Nombre de versements', required=True, default=12)
    interval = fields.Selection(
        [('month', 'Mensuel'), ('quarter', 'Trimestriel'), ('year', 'Annuel')],
        string='Fréquence', required=True, default='month')
    first_date = fields.Date(string='Premier versement le', required=True)

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        account = self.env['ofunero.trust.account'].browse(res.get('account_id'))
        if account:
            res.setdefault('amount_total', account.contract_total)
            first = fields.Date.context_today(self)
            if account.cooling_off_end and account.cooling_off_end >= first:
                first = account.cooling_off_end + relativedelta(days=1)  # art. 12
            res.setdefault('first_date', first)
        return res

    def action_confirm(self):
        self.ensure_one()
        if self.count < 1:
            raise UserError(self.env._("Il faut au moins un versement."))
        account = self.account_id
        if account._is_in_cooling_off(self.first_date):
            raise UserError(self.env._(
                "Aucun versement ne peut être exigé avant la fin du délai de résolution, le %s (art. 12).",
                account.cooling_off_end))
        currency = account.currency_id
        amount = currency.round(self.amount_total / self.count)
        values = []
        for index in range(self.count):
            last = index == self.count - 1
            values.append({
                'account_id': account.id,
                'date_due': self.first_date + INTERVALS[self.interval] * index,
                'amount': currency.round(self.amount_total - amount * index) if last else amount,
            })
        # sudo: a new schedule replaces the one of this contract only; trust
        # users cannot delete installments one by one.
        account.installment_ids.sudo().unlink()
        self.env['ofunero.trust.installment'].create(values)
        account.message_post(body=self.env._(
            "%(count)s versements planifiés à partir du %(date)s.", count=self.count, date=self.first_date))
        return {'type': 'ir.actions.act_window_close'}
