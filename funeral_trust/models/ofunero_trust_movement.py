from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools import float_compare

from .ofunero_trust_account import DEPOSIT_DAYS

MOVEMENT_TYPES = [
    ('collection', 'Perception'),
    ('deposit', 'Dépôt'),
    ('revenue', 'Revenus retenus (IPC)'),
    ('withdrawal', 'Retrait'),
    ('refund', "Remboursement à l'acheteur"),
]

# The only cases where sums deposited in trust may be withdrawn (art. 31).
WITHDRAWAL_REASONS = [
    ('resolution', 'Résolution par l’acheteur (art. 31, 1°)'),
    ('furnished', 'Bien ou service fourni avant le décès (art. 31, 2°)'),
    ('modification', 'Modification qui diminue le prix (art. 31, 5°)'),
    ('death', 'Décès du bénéficiaire (art. 31, 6°)'),
    ('judgment', 'Jugement exécutoire (art. 31, 7°)'),
]


class OfuneroTrustMovement(models.Model):
    _name = 'ofunero.trust.movement'
    _description = 'Mouvement de fidéicommis'
    _order = 'date desc, id desc'

    name = fields.Char(string='Libellé', required=True)
    account_id = fields.Many2one(
        'ofunero.trust.account', string='Contrat', required=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='account_id.company_id', store=True)
    currency_id = fields.Many2one(related='account_id.currency_id', store=True)
    depositary_id = fields.Many2one(related='account_id.depositary_id', store=True)
    buyer_id = fields.Many2one(related='account_id.buyer_id', string='Acheteur')
    movement_type = fields.Selection(MOVEMENT_TYPES, string='Type', required=True)
    withdrawal_reason = fields.Selection(WITHDRAWAL_REASONS, string='Motif du retrait')
    date = fields.Date(string='Date', required=True, default=fields.Date.context_today)
    amount = fields.Monetary(string='Montant', required=True)
    revenue_amount = fields.Monetary(
        string='Revenus libérés', help="Revenus retenus libérés avec un retrait (art. 32).")
    state = fields.Selection(
        [('draft', 'À transmettre'), ('done', 'Fait')], string='État', default='done', required=True)
    batch_id = fields.Many2one('ofunero.trust.batch', string='Bordereau', ondelete='set null', index='btree_not_null')
    payment_id = fields.Many2one('account.payment', string='Paiement', ondelete='restrict', index='btree_not_null')
    attachment_ids = fields.Many2many('ir.attachment', string='Pièces justificatives')

    # Collections only
    deposit_required = fields.Monetary(
        string='À déposer', help="Part de la perception à déposer en fidéicommis (art. 21).")
    deposit_due_date = fields.Date(compute='_compute_deposit', store=True, string='Dépôt dû le')
    deposit_ids = fields.One2many('ofunero.trust.movement', 'collection_id', string='Dépôts')
    deposit_remaining = fields.Monetary(compute='_compute_deposit', store=True, string='Reste à déposer')
    deposit_pending = fields.Boolean(compute='_compute_deposit', store=True, string='Dépôt à faire')
    # Deposits only
    collection_id = fields.Many2one(
        'ofunero.trust.movement', string='Perception déposée', ondelete='restrict', index='btree_not_null')

    @api.depends('movement_type', 'date', 'deposit_required', 'deposit_ids.amount', 'deposit_ids.state')
    def _compute_deposit(self):
        for move in self:
            if move.movement_type != 'collection':
                move.deposit_due_date = False
                move.deposit_remaining = 0.0
                move.deposit_pending = False
                continue
            move.deposit_due_date = move.date + timedelta(days=DEPOSIT_DAYS) if move.date else False
            # A deposit sent to the depositary (even not yet confirmed) is not due anymore.
            remaining = move.deposit_required - sum(move.deposit_ids.mapped('amount'))
            move.deposit_remaining = max(remaining, 0.0)
            move.deposit_pending = float_compare(
                move.deposit_remaining, 0.0, precision_rounding=move.currency_id.rounding or 0.01) > 0

    @api.ondelete(at_uninstall=False)
    def _unlink_except_done(self):
        for move in self:
            if move.state == 'done' and move.movement_type in ('deposit', 'withdrawal', 'revenue'):
                raise UserError(self.env._(
                    "Un dépôt, un retrait ou un revenu confirmé par le dépositaire ne peut pas être supprimé."))
            if move.movement_type == 'collection' and move.deposit_ids:
                raise UserError(self.env._(
                    "La perception %s est déjà déposée en fidéicommis : elle ne peut pas être supprimée.", move.name))
