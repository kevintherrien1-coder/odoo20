from odoo import api, fields, models
from odoo.tools import format_date


class OfuneroTrustDepositary(models.Model):
    """Financial institution that holds the trust funds (art. 20 of the act)."""
    _name = 'ofunero.trust.depositary'
    _description = 'Dépositaire des fonds en fidéicommis'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'name'

    name = fields.Char(string='Nom', required=True, tracking=True)
    active = fields.Boolean(default=True)
    company_id = fields.Many2one(
        'res.company', string='Société', required=True, default=lambda self: self.env.company)
    currency_id = fields.Many2one(related='company_id.currency_id')
    partner_id = fields.Many2one(
        'res.partner', string='Institution', help="Adresse de l'établissement où les fonds sont déposés.")
    account_number = fields.Char(string='Compte en fidéicommis', tracking=True)
    engagement_date = fields.Date(
        string="Engagement signé le", tracking=True,
        help="Engagement de l'institution à assumer les devoirs du dépositaire, conforme à "
             "l'annexe 2 de la loi, exigé avant le premier dépôt (art. 20).")
    engagement_file = fields.Binary(string='Engagement (annexe 2)', attachment=True)
    engagement_filename = fields.Char()
    journal_id = fields.Many2one(
        'account.journal', string='Journal du compte en fidéicommis',
        domain="[('type', '=', 'bank'), ('company_id', '=', company_id)]",
        help="Avec le journal d'origine, chaque bordereau confirmé passe l'écriture du dépôt ou du "
             "retrait entre le compte d'exploitation et le compte en fidéicommis.")
    source_journal_id = fields.Many2one(
        'account.journal', string="Journal d'origine des fonds",
        domain="[('type', 'in', ('bank', 'cash')), ('company_id', '=', company_id)]",
        help="Compte d'exploitation où les paiements des acheteurs sont encaissés.")
    revenue_ids = fields.One2many('ofunero.trust.revenue', 'depositary_id', string='Revenus annuels')
    account_ids = fields.One2many('ofunero.trust.account', 'depositary_id', string='Contrats')
    account_count = fields.Integer(compute='_compute_balances', string='Nombre de contrats')
    balance_principal = fields.Monetary(compute='_compute_balances', string='Capital en fidéicommis')
    balance_revenue = fields.Monetary(compute='_compute_balances', string='Revenus retenus')
    balance_total = fields.Monetary(compute='_compute_balances', string='Fonds en fidéicommis')
    amount_to_deposit = fields.Monetary(compute='_compute_balances', string='À déposer')
    statement_date = fields.Date(string='Date du dernier relevé', tracking=True)
    statement_balance = fields.Monetary(
        string='Solde selon le relevé', tracking=True,
        help="Solde des fonds en fidéicommis selon le dernier relevé du dépositaire, pour le "
             "rapprochement.")
    statement_difference = fields.Monetary(
        compute='_compute_statement_difference', string='Écart avec le relevé')

    @api.depends('account_ids.balance_principal', 'account_ids.balance_revenue',
                 'account_ids.amount_to_deposit')
    def _compute_balances(self):
        for depositary in self:
            accounts = depositary.account_ids
            depositary.account_count = len(accounts)
            depositary.balance_principal = sum(accounts.mapped('balance_principal'))
            depositary.balance_revenue = sum(accounts.mapped('balance_revenue'))
            depositary.balance_total = depositary.balance_principal + depositary.balance_revenue
            depositary.amount_to_deposit = sum(accounts.mapped('amount_to_deposit'))

    @api.depends('statement_date', 'statement_balance', 'account_ids.movement_ids.state')
    def _compute_statement_difference(self):
        for depositary in self:
            if not depositary.statement_date:
                depositary.statement_difference = 0.0
                continue
            balance = depositary.account_ids._get_balance_at(depositary.statement_date)
            depositary.statement_difference = depositary.statement_balance - balance

    def action_view_accounts(self):
        self.ensure_one()
        return self.account_ids._get_records_action(name=self.env._("Contrats en fidéicommis"))

    def action_change_depositary(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._("Changer de dépositaire"),
            'res_model': 'ofunero.trust.depositary.change.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_depositary_id': self.id},
        }

    def _deposit_reminder_summary(self):
        return self.env._("Bordereau de dépôt à préparer")

    def _schedule_deposit_reminder(self, accounts):
        """Keep one open reminder with the total to deposit and the nearest deadline."""
        self.ensure_one()
        deadline = min(accounts.mapped('next_deposit_due'))
        note = self.env._(
            "%(amount)s à déposer pour %(count)s contrat(s), au plus tard le %(date)s "
            "(45 jours après chaque perception, art. 21). Bouton « Bordereau de dépôt » du dépositaire.",
            amount=self.currency_id.format(sum(accounts.mapped('amount_to_deposit'))),
            count=len(accounts), date=format_date(self.env, deadline))
        reminder = self.activity_ids.filtered(lambda act: act.summary == self._deposit_reminder_summary())
        if reminder:
            reminder.write({'date_deadline': min(deadline, min(reminder.mapped('date_deadline'))), 'note': note})
            return
        self.activity_schedule(
            'mail.mail_activity_data_todo', date_deadline=deadline,
            summary=self._deposit_reminder_summary(), note=note,
            user_id=accounts.sorted('next_deposit_due')[:1]._get_money_user().id)

    def action_create_deposit_batch(self):
        self.ensure_one()
        batch = self.env['ofunero.trust.batch']._create_deposit_batch(self)
        # The slip is prepared: the reminder is done (the cron brings it back for new collections).
        self.activity_ids.filtered(lambda act: act.summary == self._deposit_reminder_summary()).action_feedback(
            feedback=self.env._("Bordereau %s créé.", batch.name))
        return batch._get_records_action()

    def action_create_withdrawal_batch(self):
        self.ensure_one()
        batch = self.env['ofunero.trust.batch']._create_withdrawal_batch(self)
        return batch._get_records_action()
