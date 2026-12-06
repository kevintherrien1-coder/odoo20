from odoo import api, fields, models
from odoo.exceptions import UserError


class OfuneroTrustBatch(models.Model):
    """List sent to the depositary with each deposit or withdrawal (art. 24).

    It gives, for each buyer, the name, the address, the contract number and the
    sum deposited or withdrawn, and the language of the contract at the first
    deposit made for it.
    """
    _name = 'ofunero.trust.batch'
    _description = 'Bordereau de dépôt ou de retrait'
    _inherit = ['mail.thread']
    _order = 'date desc, id desc'

    name = fields.Char(string='Numéro', required=True, readonly=True, copy=False, default='/')
    depositary_id = fields.Many2one(
        'ofunero.trust.depositary', string='Dépositaire', required=True, ondelete='restrict')
    company_id = fields.Many2one(related='depositary_id.company_id', store=True)
    currency_id = fields.Many2one(related='depositary_id.currency_id')
    batch_type = fields.Selection(
        [('deposit', 'Dépôt'), ('withdrawal', 'Retrait')], string='Type', required=True)
    date = fields.Date(string='Date', required=True, default=fields.Date.context_today, tracking=True)
    state = fields.Selection(
        [('draft', 'Brouillon'), ('sent', 'Transmis'), ('done', 'Confirmé')],
        string='État', default='draft', required=True, tracking=True)
    movement_ids = fields.One2many('ofunero.trust.movement', 'batch_id', string='Mouvements')
    move_id = fields.Many2one('account.move', string='Écriture comptable', readonly=True, copy=False)
    amount_total = fields.Monetary(compute='_compute_amount_total', string='Capital')
    revenue_total = fields.Monetary(compute='_compute_amount_total', string='Revenus libérés')
    line_count = fields.Integer(compute='_compute_amount_total', string='Lignes')

    @api.depends('movement_ids.amount', 'movement_ids.revenue_amount')
    def _compute_amount_total(self):
        for batch in self:
            batch.amount_total = sum(batch.movement_ids.mapped('amount'))
            batch.revenue_total = sum(batch.movement_ids.mapped('revenue_amount'))
            batch.line_count = len(batch.movement_ids)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', '/') == '/':
                code = 'ofunero.trust.batch.withdrawal' if vals.get('batch_type') == 'withdrawal' \
                    else 'ofunero.trust.batch.deposit'
                vals['name'] = self.env['ir.sequence'].next_by_code(code) or '/'
        return super().create(vals_list)

    @api.model
    def _create_deposit_batch(self, depositary):
        """Gather every collection of the depositary whose deposit is due."""
        accounts = self.env['ofunero.trust.account'].search([
            ('depositary_id', '=', depositary.id),
            ('state', 'in', ('active', 'default', 'cooling_off')),
        ])
        collections = accounts.movement_ids.filtered(
            lambda move: move.movement_type == 'collection' and move.state == 'done' and move.deposit_pending)
        if not collections:
            raise UserError(self.env._("Aucune somme à déposer chez %s.", depositary.name))
        batch = self.create({'depositary_id': depositary.id, 'batch_type': 'deposit'})
        self.env['ofunero.trust.movement'].create([{
            'account_id': collection.account_id.id,
            'movement_type': 'deposit',
            'collection_id': collection.id,
            'date': batch.date,
            'amount': collection.deposit_remaining,
            'name': self.env._("Dépôt de %s", collection.name),
            'batch_id': batch.id,
            'state': 'draft',
        } for collection in collections.sorted('deposit_due_date')])
        return batch

    @api.model
    def _create_withdrawal_batch(self, depositary):
        withdrawals = self.env['ofunero.trust.movement'].search([
            ('depositary_id', '=', depositary.id),
            ('movement_type', '=', 'withdrawal'),
            ('state', '=', 'draft'),
            ('batch_id', '=', False),
        ])
        if not withdrawals:
            raise UserError(self.env._("Aucun retrait à demander à %s.", depositary.name))
        batch = self.create({'depositary_id': depositary.id, 'batch_type': 'withdrawal'})
        withdrawals.batch_id = batch
        return batch

    def _get_first_deposit_accounts(self):
        """Accounts whose first deposit is in this batch: give the language (art. 24, al. 2)."""
        self.ensure_one()
        if self.batch_type != 'deposit':
            return self.env['ofunero.trust.account']
        accounts = self.movement_ids.account_id
        return accounts.filtered(lambda account: not account.movement_ids.filtered(
            lambda move: move.movement_type == 'deposit' and move.state == 'done' and move.batch_id != self))

    def _check_before_confirm(self):
        for batch in self:
            if not batch.movement_ids:
                raise UserError(self.env._("Le bordereau %s est vide.", batch.name))
            if batch.batch_type == 'deposit' and not batch.depositary_id.engagement_date:
                raise UserError(self.env._(
                    "Le dépositaire %s n'a pas signé l'engagement de l'annexe 2 : aucun dépôt avant "
                    "cet engagement (art. 20).", batch.depositary_id.name))
            if batch.batch_type == 'withdrawal':
                for move in batch.movement_ids:
                    if move.withdrawal_reason == 'resolution' and not move.account_id.refund_paid_date:
                        raise UserError(self.env._(
                            "Contrat %s : le retrait après résolution exige le reçu signé de l'acheteur "
                            "attestant le remboursement (art. 31, 1°).", move.account_id.name))
                    if move.withdrawal_reason in ('furnished', 'death', 'judgment', 'modification') \
                            and not move.attachment_ids:
                        raise UserError(self.env._(
                            "Contrat %s : joignez les pièces exigées pour ce retrait (art. 31).",
                            move.account_id.name))

    def action_send(self):
        self.filtered(lambda batch: batch.state == 'draft').state = 'sent'

    def action_confirm(self):
        """The depositary confirmed the deposit or the withdrawal."""
        self._check_before_confirm()
        for batch in self.filtered(lambda batch: batch.state != 'done'):
            batch.movement_ids.write({'state': 'done', 'date': batch.date})
            batch.state = 'done'
            batch._post_confirm_hook()

    def _post_confirm_hook(self):
        """Called once the depositary confirmed the batch: book the transfer of funds."""
        self.ensure_one()
        depositary = self.depositary_id
        trust_account = depositary.journal_id.default_account_id
        source_account = depositary.source_journal_id.default_account_id
        amount = self.amount_total + self.revenue_total
        if not (trust_account and source_account) or self.currency_id.is_zero(amount):
            return
        debit, credit = (trust_account, source_account) if self.batch_type == 'deposit'             else (source_account, trust_account)
        label = self.env._("Bordereau %s", self.name)
        self.move_id = self.env['account.move'].create({
            'move_type': 'entry',
            'journal_id': depositary.journal_id.id,
            'date': self.date,
            'ref': label,
            'line_ids': [
                (0, 0, {'name': label, 'account_id': debit.id, 'debit': amount, 'credit': 0.0}),
                (0, 0, {'name': label, 'account_id': credit.id, 'debit': 0.0, 'credit': amount}),
            ],
        })
        self.move_id.action_post()

    def action_cancel(self):
        for batch in self:
            if batch.state == 'done':
                raise UserError(self.env._("Un bordereau confirmé ne peut pas être annulé."))
            if batch.batch_type == 'deposit':
                batch.movement_ids.unlink()
            else:
                batch.movement_ids.batch_id = False
        self.unlink()
        return self.env['ir.actions.act_window']._for_xml_id('funeral_trust.ofunero_trust_batch_action')
