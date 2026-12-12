from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools import float_compare, float_is_zero

# Delays of the Loi sur les arrangements de services funéraires et de sépulture
# (c. A-23.001) and of its regulations (r. 1 and r. 2).
COOLING_OFF_DAYS = 30          # art. 10: resolution without penalty, no payment before
DEPOSIT_DAYS = 45              # art. 21: deposit in trust after each collection
COPY_DAYS = 10                 # art. 6: copy to the person designated by the buyer
DEPOSITARY_NOTICE_DAYS = 30    # art. 36: notice of the depositary after the first deposit
REFUND_DAYS = 45               # art. 18: refund after a resolution
REGISTRY_DAYS = 45             # r. 2, art. 10, 13 and 14: inscriptions in the registry
REGISTRY_FEE_THRESHOLD = 1000  # r. 2, art. 11: fee of 10 $ under 1 000 $, 30 $ from 1 000 $
REMINDER_DAYS = 10             # reminder this many days before a deadline

STATES = [
    ('cooling_off', 'Délai de résolution'),
    ('active', 'En vigueur'),
    ('default', 'En défaut'),
    ('resolved', 'Résolu'),
    ('executed', 'Exécuté'),
    ('closed', 'Fermé'),
]


class OfuneroTrustAccount(models.Model):
    """Trust register of one pre-arrangement contract.

    Every sum collected, deposited, withdrawn or refunded for the contract is a
    movement; balances are always computed from the movements that are done.
    """
    _name = 'ofunero.trust.account'
    _description = 'Registre de fidéicommis d’un contrat'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'conclusion_date desc, id desc'
    _rec_name = 'name'

    name = fields.Char(related='order_id.name', store=True, string='Contrat')
    order_id = fields.Many2one(
        'sale.order', string='Contrat de préarrangement', required=True, ondelete='restrict',
        index=True, domain="[('is_prearrangement', '=', True)]")
    company_id = fields.Many2one(related='order_id.company_id', store=True)
    currency_id = fields.Many2one(related='order_id.currency_id', store=True)
    case_id = fields.Many2one(related='order_id.case_id', store=True, string='Dossier')
    buyer_id = fields.Many2one(related='order_id.partner_id', store=True, string='Acheteur')
    beneficiary_id = fields.Many2one(related='case_id.partner_id', store=True, string='Bénéficiaire')
    lang = fields.Selection(related='buyer_id.lang', string='Langue du contrat')
    depositary_id = fields.Many2one(
        'ofunero.trust.depositary', string='Dépositaire', tracking=True, ondelete='restrict',
        domain="[('company_id', '=', company_id)]")
    state = fields.Selection(STATES, string='État', default='active', required=True, tracking=True)
    off_premises = fields.Boolean(related='order_id.concluded_off_premises', store=True,
                                  string="Conclu hors de l'établissement")
    conclusion_date = fields.Date(string='Conclu le', required=True, tracking=True)
    contract_total = fields.Monetary(
        string='Prix total du contrat', tracking=True,
        help="Prix total du contrat, mis à jour par les modifications (avenants).")
    retention_rate = fields.Float(
        string='Part non déposée (%)',
        help="Part de chaque somme perçue gardée par le vendeur (au plus 10 %, art. 21). "
             "Reprise de la société à la création du registre.")

    # Cooling-off period (art. 10 and 12)
    copy_received_date = fields.Date(
        string='Double remis le', tracking=True,
        help="Jour où chacune des parties est en possession d'un double du contrat : le délai "
             "de résolution de 30 jours commence le lendemain (art. 10).")
    cooling_off_waived_date = fields.Date(
        string='Renonciation au délai le', tracking=True,
        help="Décès du bénéficiaire pendant le délai : l'acheteur ou les héritiers renoncent par "
             "écrit à la partie non expirée du délai (art. 10, al. 2).")
    cooling_off_end = fields.Date(
        compute='_compute_cooling_off_end', store=True, string='Fin du délai de résolution',
        help="Dernier jour du délai de 30 jours ; aucun paiement ni bien fourni avant le "
             "lendemain (art. 12).")

    # Movements and balances
    movement_ids = fields.One2many('ofunero.trust.movement', 'account_id', string='Mouvements')
    installment_ids = fields.One2many('ofunero.trust.installment', 'account_id', string='Versements prévus')
    amount_collected = fields.Monetary(compute='_compute_amounts', store=True, string='Perçu')
    amount_refunded = fields.Monetary(compute='_compute_amounts', store=True, string='Remboursé')
    amount_deposit_required = fields.Monetary(
        compute='_compute_amounts', store=True, string='À déposer (total)',
        help="Total des sommes à déposer pour les perceptions faites.")
    amount_deposited = fields.Monetary(compute='_compute_amounts', store=True, string='Déposé')
    amount_to_deposit = fields.Monetary(
        compute='_compute_amounts', store=True, string='Reste à déposer')
    next_deposit_due = fields.Date(
        compute='_compute_amounts', store=True, string='Prochain dépôt dû le')
    amount_withdrawn = fields.Monetary(compute='_compute_amounts', store=True, string='Capital retiré')
    revenue_retained = fields.Monetary(
        compute='_compute_amounts', store=True, string='Revenus retenus',
        help="Part des revenus retenue en fidéicommis chaque année (indexation à l'IPC, art. 27-29).")
    revenue_released = fields.Monetary(compute='_compute_amounts', store=True, string='Revenus libérés')
    balance_principal = fields.Monetary(compute='_compute_amounts', store=True, string='Capital en fidéicommis')
    balance_revenue = fields.Monetary(compute='_compute_amounts', store=True, string='Revenus en fidéicommis')
    balance_total = fields.Monetary(compute='_compute_amounts', store=True, string='Solde en fidéicommis')
    amount_remaining = fields.Monetary(
        compute='_compute_amounts', store=True, string='Reste à payer par l’acheteur')
    first_deposit_date = fields.Date(compute='_compute_amounts', store=True, string='Premier dépôt le')
    deposit_late = fields.Boolean(compute='_compute_amounts', store=True, string='Dépôt en retard')
    furnished_amount = fields.Monetary(
        string='Biens et services fournis avant le décès', readonly=True,
        help="Valeur au contrat des biens et services fournis avant le décès (art. 16, 37).")

    # Obligations around the contract
    copy_recipient_id = fields.Many2one(related='order_id.copy_recipient_id', readonly=False)
    copy_waived = fields.Boolean(related='order_id.copy_waived', readonly=False)
    copy_sent_date = fields.Date(string='Copie transmise le', tracking=True)
    copy_due_date = fields.Date(compute='_compute_due_dates', store=True, string='Copie due le')
    depositary_notice_date = fields.Date(
        string='Avis du dépositaire reçu le', tracking=True,
        help="Le dépositaire informe l'acheteur par écrit du premier dépôt dans les 30 jours (art. 36).")
    depositary_notice_due = fields.Date(compute='_compute_due_dates', store=True, string='Avis dû le')

    # Registry of contracts (r. 2)
    registry_consulted_date = fields.Date(related='order_id.registry_consulted_date', readonly=False)
    registry_proof = fields.Binary(related='order_id.registry_proof', readonly=False)
    registry_proof_filename = fields.Char(related='order_id.registry_proof_filename', readonly=False)
    registry_inscription_date = fields.Date(string='Inscrit au registre le', tracking=True)
    registry_reference = fields.Char(string='Référence au registre')
    registry_fee = fields.Monetary(compute='_compute_registry_fee', store=True, string="Frais d'inscription")
    registry_due_date = fields.Date(compute='_compute_due_dates', store=True, string='Inscription due le')
    registry_update_due = fields.Date(
        string='Mise à jour du registre due le', readonly=True, tracking=True,
        help="Modification, résolution ou fourniture de tous les biens et services : à inscrire "
             "dans les 45 jours (r. 2, art. 13 et 14).")
    registry_update_date = fields.Date(string='Registre mis à jour le', tracking=True)
    registry_fee_refundable = fields.Boolean(
        string="Frais d'inscription remboursables", readonly=True,
        help="Contrat résolu dans les 45 jours de sa conclusion : les frais sont remboursés au "
             "vendeur (r. 2, art. 12).")

    # Resolution, execution
    resolution_date = fields.Date(string='Résolu le', readonly=True, tracking=True)
    resolution_type = fields.Selection(
        [('free', 'Sans frais ni pénalité (art. 10)'), ('penalty', 'Avec pénalité (art. 13)')],
        string='Type de résolution', readonly=True)
    resolution_reason = fields.Selection(
        [('buyer', "Demande de l'acheteur"),
         ('heirs', 'Héritiers, successibles ou liquidateur'),
         ('default', 'Défaut de paiement'),
         ('transfer', 'Transfert vers une autre entreprise')],
        string='Motif de la résolution', readonly=True)
    transfer_company = fields.Char(string='Entreprise qui reprend le contrat', readonly=True)
    refund_amount = fields.Monetary(string='Remboursement dû', readonly=True)
    refund_due_date = fields.Date(string='Remboursement dû le', readonly=True)
    refund_paid_date = fields.Date(string='Remboursement versé le', readonly=True, tracking=True)
    refund_receipt = fields.Binary(string="Reçu signé par l'acheteur", attachment=True)
    refund_receipt_filename = fields.Char()
    retained_by_seller = fields.Monetary(
        string='Gardé par le vendeur', readonly=True,
        help="Pénalité d'une résolution : la part non déposée (au plus 10 %) ; les revenus du "
             "vendeur sont en plus (art. 17).")
    executed_date = fields.Date(string='Exécuté le', readonly=True, tracking=True)
    death_attestation_number = fields.Char(
        string="N° d'attestation du bulletin de décès", readonly=True,
        help="Loi sur la santé publique, art. 46 ; exigé pour le retrait au décès (art. 31, 6°).")
    estate_balance = fields.Monetary(
        compute='_compute_estate_balance', string='Solde à réclamer à la succession')

    furnished_ids = fields.One2many('ofunero.trust.furnished', 'account_id', string='Fournis avant le décès')
    death_declaration_mode = fields.Selection(
        [('sworn', 'Déclaration assermentée du vendeur'),
         ('liquidator', 'Écrit signé du liquidateur ou du proche (r. 1, art. 12)')],
        string='Forme de la déclaration', readonly=True)
    death_declaration_signer = fields.Char(string='Signé par', readonly=True)
    death_furnished_description = fields.Text(string='Biens et services fournis au décès', readonly=True)
    death_claimed_amount = fields.Monetary(string='Montant réclamé au décès', readonly=True)

    _order_uniq = models.UniqueIndex('(order_id)')

    # ------------------------------------------------------------------
    # Computes
    # ------------------------------------------------------------------

    @api.depends('off_premises', 'copy_received_date', 'conclusion_date', 'cooling_off_waived_date')
    def _compute_cooling_off_end(self):
        for account in self:
            if not account.off_premises:
                account.cooling_off_end = False
                continue
            start = account.copy_received_date or account.conclusion_date
            end = start + timedelta(days=COOLING_OFF_DAYS) if start else False
            if end and account.cooling_off_waived_date:
                end = min(end, account.cooling_off_waived_date)
            account.cooling_off_end = end

    @api.depends('movement_ids.state', 'movement_ids.amount', 'movement_ids.revenue_amount',
                 'movement_ids.deposit_required', 'movement_ids.deposit_remaining', 'movement_ids.date',
                 'contract_total', 'state')
    def _compute_amounts(self):
        today = fields.Date.context_today(self)
        for account in self:
            done = account.movement_ids.filtered(lambda move: move.state == 'done')

            def total(move_type, field='amount', moves=done):
                return sum(moves.filtered(lambda move: move.movement_type == move_type).mapped(field))

            collections = done.filtered(lambda move: move.movement_type == 'collection')
            deposits = done.filtered(lambda move: move.movement_type == 'deposit')
            account.amount_collected = total('collection')
            account.amount_refunded = total('refund')
            account.amount_deposit_required = sum(collections.mapped('deposit_required'))
            account.amount_deposited = sum(deposits.mapped('amount'))
            account.amount_withdrawn = total('withdrawal')
            account.revenue_retained = total('revenue')
            account.revenue_released = total('withdrawal', 'revenue_amount')
            account.balance_principal = account.amount_deposited - account.amount_withdrawn
            account.balance_revenue = account.revenue_retained - account.revenue_released
            account.balance_total = account.balance_principal + account.balance_revenue
            account.amount_remaining = max(
                account.contract_total - account.amount_collected + account.amount_refunded, 0.0)
            account.first_deposit_date = min(deposits.mapped('date')) if deposits else False
            # After a resolution or an execution nothing more goes in trust: the
            # sums are refunded (art. 18) or pay for what was furnished (art. 21, 2°).
            pending = collections.filtered('deposit_pending') if account.state not in (
                'resolved', 'executed', 'closed') else collections.browse()
            account.amount_to_deposit = sum(pending.mapped('deposit_remaining'))
            account.next_deposit_due = min(pending.mapped('deposit_due_date')) if pending else False
            account.deposit_late = bool(account.next_deposit_due and account.next_deposit_due < today)

    @api.depends('conclusion_date', 'copy_waived', 'first_deposit_date')
    def _compute_due_dates(self):
        for account in self:
            start = account.conclusion_date
            account.copy_due_date = start + timedelta(days=COPY_DAYS) if start and not account.copy_waived else False
            account.registry_due_date = start + timedelta(days=REGISTRY_DAYS) if start else False
            account.depositary_notice_due = (
                account.first_deposit_date + timedelta(days=DEPOSITARY_NOTICE_DAYS)
                if account.first_deposit_date else False)

    @api.depends('contract_total')
    def _compute_registry_fee(self):
        for account in self:
            account.registry_fee = 30.0 if account.contract_total >= REGISTRY_FEE_THRESHOLD else 10.0

    @api.depends('contract_total', 'amount_collected', 'amount_refunded', 'state')
    def _compute_estate_balance(self):
        for account in self:
            account.estate_balance = account.amount_remaining if account.state == 'executed' else 0.0

    # ------------------------------------------------------------------
    # Creation
    # ------------------------------------------------------------------

    @api.model
    def _prepare_from_order(self, order):
        company = order.company_id
        conclusion = (order.signed_on or order.date_order or fields.Datetime.now()).date()
        return {
            'order_id': order.id,
            'conclusion_date': conclusion,
            'copy_received_date': conclusion,
            'contract_total': order.amount_total,
            'retention_rate': company.trust_retention_rate,
            'depositary_id': company.trust_depositary_id.id,
            'state': 'cooling_off' if order.concluded_off_premises else 'active',
        }

    @api.model
    def _create_from_orders(self, orders):
        """Open the trust register of confirmed pre-arrangement contracts."""
        orders = orders.filtered(lambda order: order.is_prearrangement and order.state == 'sale')
        existing = self.search([('order_id', 'in', orders.ids)]).order_id
        accounts = self.create([self._prepare_from_order(order) for order in orders - existing])
        accounts._check_cooling_off_state()
        return accounts

    # ------------------------------------------------------------------
    # Rules
    # ------------------------------------------------------------------

    def _check_cooling_off_state(self):
        """Leave the cooling-off state once the period is over (art. 10)."""
        today = fields.Date.context_today(self)
        for account in self.filtered(lambda acc: acc.state == 'cooling_off'):
            if not account.cooling_off_end or account.cooling_off_end < today:
                account.state = 'active'

    def _is_in_cooling_off(self, date):
        self.ensure_one()
        return bool(self.off_premises and self.cooling_off_end and date <= self.cooling_off_end)

    def _check_can_collect(self, date):
        """No payment may be collected during the cooling-off period (art. 12)."""
        for account in self:
            if account.state in ('resolved', 'closed'):
                raise UserError(self.env._(
                    "Le contrat %s est résolu ou fermé : aucun paiement ne peut être perçu.", account.name))
            if account._is_in_cooling_off(date):
                raise UserError(self.env._(
                    "Contrat %(contract)s conclu hors de l'établissement : aucun paiement ne peut être "
                    "perçu avant la fin du délai de résolution, le %(end)s (art. 12 de la loi).",
                    contract=account.name, end=account.cooling_off_end))

    def _get_deposit_required(self, amount):
        """Part of a sum collected that must go in trust (art. 21)."""
        self.ensure_one()
        if self.state == 'executed':
            return 0.0  # paid after the death, for goods and services furnished
        return self.currency_id.round(amount * (100.0 - self.retention_rate) / 100.0)

    def _get_balance_at(self, date):
        """Funds held in trust at the end of `date`, for all accounts in self."""
        moves = self.movement_ids.filtered(lambda move: move.state == 'done' and move.date <= date)
        signs = {'deposit': 1, 'revenue': 1, 'withdrawal': -1}
        return sum(
            signs.get(move.movement_type, 0) * (move.amount + (move.revenue_amount if move.movement_type == 'withdrawal' else 0))
            for move in moves)

    def _get_revenue_release(self, principal):
        """Retained revenue released with a withdrawal of `principal` (art. 32)."""
        self.ensure_one()
        if float_is_zero(self.balance_principal, precision_rounding=self.currency_id.rounding):
            return self.balance_revenue
        if float_compare(principal, self.balance_principal, precision_rounding=self.currency_id.rounding) >= 0:
            return self.balance_revenue
        return self.currency_id.round(self.balance_revenue * principal / self.balance_principal)

    # ------------------------------------------------------------------
    # Business actions
    # ------------------------------------------------------------------

    def _record_collection(self, amount, date, payment=False, reference=False):
        """Record a sum collected from the buyer; its deposit is due in 45 days."""
        self.ensure_one()
        if float_compare(amount, 0.0, precision_rounding=self.currency_id.rounding) <= 0:
            raise UserError(self.env._("Le montant perçu doit être positif."))
        self._check_can_collect(date)
        movement = self.env['ofunero.trust.movement'].create({
            'account_id': self.id,
            'movement_type': 'collection',
            'date': date,
            'amount': amount,
            'deposit_required': self._get_deposit_required(amount),
            'payment_id': payment.id if payment else False,
            'name': reference or (payment.name if payment else self.env._("Perception")),
            'state': 'done',
        })
        if self.state == 'default' and not self._get_overdue_installments():
            self.state = 'active'
            self.message_post(body=self.env._("Paiement reçu : le contrat n'est plus en défaut."))
        return movement

    def _add_withdrawal(self, reason, principal, name, revenue=None, attachments=None):
        """Prepare a withdrawal of the trust, to send to the depositary (art. 31)."""
        self.ensure_one()
        rounding = self.currency_id.rounding
        pending = self.movement_ids.filtered(
            lambda move: move.movement_type == 'withdrawal' and move.state == 'draft')
        available = self.balance_principal - sum(pending.mapped('amount'))
        if float_compare(principal, available, precision_rounding=rounding) > 0:
            raise UserError(self.env._(
                "Le retrait (%(amount)s) dépasse le capital en fidéicommis disponible (%(available)s).",
                amount=principal, available=available))
        if revenue is None:
            revenue = self._get_revenue_release(principal)
        if float_is_zero(principal, precision_rounding=rounding) and float_is_zero(revenue, precision_rounding=rounding):
            return self.env['ofunero.trust.movement']
        return self.env['ofunero.trust.movement'].create({
            'account_id': self.id,
            'movement_type': 'withdrawal',
            'withdrawal_reason': reason,
            'date': fields.Date.context_today(self),
            'amount': principal,
            'revenue_amount': revenue,
            'name': name,
            'attachment_ids': [(6, 0, attachments.ids)] if attachments else False,
            'state': 'draft',
        })

    def _add_refund(self, amount, date, name):
        self.ensure_one()
        if float_is_zero(amount, precision_rounding=self.currency_id.rounding):
            return self.env['ofunero.trust.movement']
        return self.env['ofunero.trust.movement'].create({
            'account_id': self.id,
            'movement_type': 'refund',
            'date': date,
            'amount': amount,
            'name': name,
            'state': 'done',
        })

    def _get_overdue_installments(self, grace_days=0):
        self.ensure_one()
        limit = fields.Date.context_today(self) - timedelta(days=grace_days)
        return self.installment_ids.filtered(
            lambda inst: inst.state != 'paid' and inst.date_due < limit)

    def action_record_collection(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._("Enregistrer un paiement"),
            'res_model': 'ofunero.trust.collection.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_account_id': self.id},
        }

    def action_plan_installments(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._("Planifier les versements"),
            'res_model': 'ofunero.trust.installment.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_account_id': self.id},
        }

    def _check_no_unconfirmed_deposit(self):
        for account in self:
            drafts = account.movement_ids.filtered(
                lambda move: move.movement_type == 'deposit' and move.state == 'draft')
            if drafts:
                raise UserError(self.env._(
                    "Contrat %(contract)s : le bordereau %(batch)s n'est pas confirmé par le dépositaire. "
                    "Confirmez-le ou annulez-le d'abord.",
                    contract=account.name, batch=', '.join(drafts.batch_id.mapped('name'))))

    def _check_open(self):
        for account in self:
            if account.state in ('resolved', 'executed', 'closed'):
                raise UserError(self.env._("Le contrat %s n'est plus en vigueur.", account.name))

    def _get_resolution_values(self, date):
        """Refund and penalty of a resolution notified on `date` (art. 10, 13, 17, 18).

        Without penalty during the cooling-off period, the buyer gets back all
        sums paid. Otherwise he gets back the sums the seller had to deposit in
        trust and the revenue retained for him; the seller keeps the part he was
        allowed not to deposit and his own share of the revenue.
        """
        self.ensure_one()
        net_paid = self.amount_collected - self.amount_refunded
        furnished_withdrawn = sum(self.movement_ids.filtered(
            lambda move: move.movement_type == 'withdrawal' and move.withdrawal_reason == 'furnished'
        ).mapped('amount'))
        if self._is_in_cooling_off(date):
            refund = net_paid + self.balance_revenue
            return {'resolution_type': 'free', 'refund_amount': refund, 'retained_by_seller': 0.0}
        refund_principal = self.balance_principal + self.amount_to_deposit
        refund = refund_principal + self.balance_revenue
        retained = max(net_paid - refund_principal - furnished_withdrawn, 0.0)
        return {'resolution_type': 'penalty', 'refund_amount': refund, 'retained_by_seller': retained}

    def _resolve(self, date, reason, transfer_company=False, attachments=None):
        """Record the resolution of the contract notified by the buyer on `date`."""
        self.ensure_one()
        self._check_open()
        self._check_no_unconfirmed_deposit()
        values = self._get_resolution_values(date)
        principal, revenue = self.balance_principal, self.balance_revenue
        values.update({
            'state': 'resolved',
            'resolution_date': date,
            'resolution_reason': reason,
            'transfer_company': transfer_company or False,
            'refund_due_date': date + timedelta(days=REFUND_DAYS),
            'registry_update_due': date + timedelta(days=REGISTRY_DAYS),
            'registry_fee_refundable': bool(
                self.registry_inscription_date and date <= self.conclusion_date + timedelta(days=REGISTRY_DAYS)),
        })
        self.write(values)
        self._add_withdrawal(
            'resolution', principal, self.env._("Résolution du contrat %s", self.name),
            revenue=revenue, attachments=attachments)
        self.message_post(body=self.env._(
            "Contrat résolu le %(date)s. Remboursement de %(refund)s dû au plus tard le %(due)s ; "
            "gardé par le vendeur : %(kept)s.",
            date=date, refund=self.refund_amount, due=self.refund_due_date, kept=self.retained_by_seller))
        if float_is_zero(self.refund_amount, precision_rounding=self.currency_id.rounding):
            self.refund_paid_date = date
        return True

    def action_mark_refund_paid(self):
        for account in self:
            if account.state != 'resolved' or account.refund_paid_date:
                continue
            if not account.refund_receipt:
                raise UserError(self.env._(
                    "Joignez le reçu signé par l'acheteur attestant le remboursement (art. 31, 1°)."))
            today = fields.Date.context_today(account)
            account._add_refund(account.refund_amount, today, self.env._("Remboursement après résolution"))
            account.refund_paid_date = today
        return True

    def _modify(self, new_total, date, attachments=None):
        """Record an amendment of the contract that changes its total price (art. 7)."""
        self.ensure_one()
        self._check_open()
        old_total = self.contract_total
        self.write({
            'contract_total': new_total,
            'registry_update_due': date + timedelta(days=REGISTRY_DAYS),
        })
        decrease = old_total - new_total
        refund = 0.0
        if float_compare(decrease, 0.0, precision_rounding=self.currency_id.rounding) > 0:
            net_paid = self.amount_collected - self.amount_refunded
            refund = min(decrease, max(net_paid - new_total, 0.0))
            withdrawal = min(refund, self.balance_principal)
            self._add_withdrawal(
                'modification', withdrawal, self.env._("Modification du contrat %s", self.name),
                attachments=attachments)
            self._add_refund(refund, date, self.env._("Remboursement après modification"))
        self.message_post(body=self.env._(
            "Contrat modifié le %(date)s : prix total %(old)s → %(new)s. Remboursé à l'acheteur : %(refund)s.",
            date=date, old=old_total, new=new_total, refund=refund))
        return refund

    def _record_furnished(self, description, price, date, delivery_mode, attachments=None):
        """A good or a service of the contract furnished before the death (art. 16, 31 2°, 37)."""
        self.ensure_one()
        self._check_open()
        if self._is_in_cooling_off(date):
            raise UserError(self.env._(
                "Aucun bien ni service ne peut être fourni avant la fin du délai de résolution, le %s (art. 12).",
                self.cooling_off_end))
        furnished = self.env['ofunero.trust.furnished'].create({
            'account_id': self.id,
            'name': description,
            'price': price,
            'date': date,
            'delivery_mode': delivery_mode,
            'attachment_ids': [(6, 0, attachments.ids)] if attachments else False,
        })
        self.furnished_amount += price
        if not self.first_deposit_date:
            # Before the first deposit, the sum paid for it need not be deposited (art. 21, 2°).
            left = price
            for collection in self.movement_ids.filtered(
                    lambda move: move.movement_type == 'collection' and move.deposit_pending).sorted('date'):
                reduction = min(left, collection.deposit_remaining)
                collection.deposit_required -= reduction
                left -= reduction
                if float_is_zero(left, precision_rounding=self.currency_id.rounding):
                    break
        else:
            available = self.balance_principal - sum(self.movement_ids.filtered(
                lambda move: move.movement_type == 'withdrawal' and move.state == 'draft').mapped('amount'))
            furnished.movement_id = self._add_withdrawal(
                'furnished', min(price, max(available, 0.0)),
                self.env._("Fourni avant le décès : %s", description), attachments=attachments)
        return furnished

    def _execute(self, date, attestation_number, declaration_mode, description, claimed,
                 signer=False, attachments=None):
        """Death of the beneficiary: withdraw the sums for the goods and services furnished (art. 31, 6°)."""
        self.ensure_one()
        self._check_open()
        self._check_no_unconfirmed_deposit()
        if not attestation_number:
            raise UserError(self.env._("Le numéro d'attestation du bulletin de décès est obligatoire (art. 31, 6°)."))
        if declaration_mode == 'liquidator' and not signer:
            raise UserError(self.env._(
                "Indiquez le liquidateur ou le proche qui signe l'écrit attestant que les biens et services "
                "ont été fournis (r. 1, art. 12)."))
        self.write({
            'state': 'executed',
            'executed_date': date,
            'death_attestation_number': attestation_number,
            'death_declaration_mode': declaration_mode,
            'death_declaration_signer': signer or False,
            'death_furnished_description': description,
            'death_claimed_amount': claimed,
            'registry_update_due': date + timedelta(days=REGISTRY_DAYS),
        })
        self._add_withdrawal(
            'death', claimed, self.env._("Exécution au décès du contrat %s", self.name), attachments=attachments)
        if float_compare(self.estate_balance, 0.0, precision_rounding=self.currency_id.rounding) > 0:
            self._schedule_deadline(
                self.env._("Réclamer le solde à la succession"), date,
                self.env._("Solde impayé du contrat : %s.", self.estate_balance), money=True)
        self.message_post(body=self.env._(
            "Contrat exécuté au décès le %(date)s. Retrait demandé : %(amount)s.", date=date, amount=claimed))
        return True

    def action_mark_default(self):
        self.filtered(lambda acc: acc.state == 'active').write({'state': 'default'})

    def action_clear_default(self):
        self.filtered(lambda acc: acc.state == 'default').write({'state': 'active'})

    def action_close(self):
        for account in self:
            if account.state not in ('resolved', 'executed'):
                raise UserError(self.env._("Seul un contrat résolu ou exécuté peut être fermé."))
            if account.movement_ids.filtered(lambda move: move.state == 'draft'):
                raise UserError(self.env._("Contrat %s : des mouvements restent à transmettre au dépositaire.", account.name))
            if not float_is_zero(account.balance_total, precision_rounding=account.currency_id.rounding):
                raise UserError(self.env._("Contrat %s : il reste des sommes en fidéicommis.", account.name))
            if account.state == 'resolved' and not account.refund_paid_date:
                raise UserError(self.env._("Contrat %s : le remboursement n'est pas versé.", account.name))
            account.state = 'closed'

    def _open_wizard(self, model, name):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': name,
            'res_model': model,
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_account_id': self.id},
        }

    def action_open_resolution(self):
        return self._open_wizard('ofunero.trust.resolution.wizard', self.env._("Résoudre le contrat"))

    def action_open_modification(self):
        return self._open_wizard('ofunero.trust.modification.wizard', self.env._("Modifier le prix du contrat"))

    def action_open_furnished(self):
        return self._open_wizard('ofunero.trust.furnished.wizard', self.env._("Bien ou service fourni avant le décès"))

    def action_open_execution(self):
        return self._open_wizard('ofunero.trust.execution.wizard', self.env._("Exécution au décès"))

    def action_open_judgment(self):
        return self._open_wizard('ofunero.trust.judgment.wizard', self.env._("Retrait ordonné par jugement"))

    def action_view_order(self):
        self.ensure_one()
        return self.order_id._get_records_action()

    def action_mark_copy_sent(self):
        self.write({'copy_sent_date': fields.Date.context_today(self)})

    def action_mark_registry_updated(self):
        self.write({'registry_update_date': fields.Date.context_today(self)})

    # ------------------------------------------------------------------
    # Deadlines
    # ------------------------------------------------------------------

    def _get_money_user(self):
        """User who handles the money of the contract (deposits, refunds, unpaid sums).

        The trust manager of the company when set, else the user in charge of the case.
        """
        manager = self.company_id.trust_manager_id
        if manager and manager.active and not manager.share:
            return manager
        return self.case_id._get_alert_user(self.order_id.user_id, self.env.user)

    def _schedule_deadline(self, summary, date_deadline, note='', money=False):
        """Schedule a to-do once per summary: for the trust manager when it is about money,
        else for the user in charge of the case."""
        self.ensure_one()
        if self.activity_ids.filtered(lambda act: act.summary == summary):
            return
        user = self._get_money_user() if money else self.case_id._get_alert_user(self.order_id.user_id, self.env.user)
        self.activity_schedule(
            'mail.mail_activity_data_todo',
            date_deadline=date_deadline,
            summary=summary,
            note=note,
            user_id=user.id,
        )

    def _check_deadlines(self):
        today = fields.Date.context_today(self)
        soon = today + timedelta(days=REMINDER_DAYS)
        for account in self:
            if account.state in ('closed',):
                continue
            if account.copy_due_date and not account.copy_sent_date and account.state != 'resolved':
                account._schedule_deadline(
                    self.env._("Transmettre la copie au tiers désigné"), account.copy_due_date,
                    self.env._("Copie du contrat au tiers désigné dans les 10 jours (art. 6)."))
            if account.registry_due_date and not account.registry_inscription_date:
                account._schedule_deadline(
                    self.env._("Inscrire le contrat au registre"), account.registry_due_date,
                    self.env._("Inscription au registre des contrats dans les 45 jours (r. 2, art. 10)."))
            if account.registry_update_due and (
                    not account.registry_update_date or account.registry_update_date < account.registry_update_due - timedelta(days=REGISTRY_DAYS)):
                account._schedule_deadline(
                    self.env._("Mettre à jour le registre"), account.registry_update_due,
                    self.env._("Modification, résolution ou fourniture complète à inscrire (r. 2, art. 13-14)."))
            if account.depositary_notice_due and not account.depositary_notice_date and account.depositary_notice_due < today:
                account._schedule_deadline(
                    self.env._("Vérifier l'avis du dépositaire"), today,
                    self.env._("Le dépositaire devait aviser l'acheteur du premier dépôt dans les 30 jours (art. 36)."),
                    money=True)
            if account.refund_due_date and not account.refund_paid_date:
                account._schedule_deadline(
                    self.env._("Rembourser l'acheteur"), account.refund_due_date,
                    self.env._("Remboursement de %s dans les 45 jours de la résolution (art. 18).",
                               account.refund_amount), money=True)

    def _check_payment_default(self):
        for account in self.filtered(lambda acc: acc.state == 'active'):
            grace = account.company_id.trust_default_days
            if account._get_overdue_installments(grace):
                account.state = 'default'
                account.message_post(body=self.env._(
                    "Versement impayé depuis plus de %s jours : contrat en défaut de paiement.", grace))
                account._schedule_deadline(
                    self.env._("Contrat en défaut de paiement"), fields.Date.context_today(account),
                    self.env._("Relancer l'acheteur, puis modifier ou résoudre le contrat."), money=True)

    @api.model
    def _cron_check_deadlines(self):
        accounts = self.search([('state', '!=', 'closed')])
        accounts._check_cooling_off_state()
        accounts._check_payment_default()
        accounts._check_deadlines()
        accounts._check_deposit_reminders()

    def _check_deposit_reminders(self):
        """One reminder per depositary for the deposit slip to prepare, not one per contract.

        Every collection must be deposited within 45 days (art. 21): the reminder comes
        REMINDER_DAYS before the nearest deadline and gives the total to deposit.
        """
        soon = fields.Date.context_today(self) + timedelta(days=REMINDER_DAYS)
        due = self.filtered(lambda acc: acc.state != 'closed' and acc.depositary_id
                            and acc.next_deposit_due and acc.next_deposit_due <= soon)
        for depositary, accounts in due.grouped('depositary_id').items():
            depositary._schedule_deposit_reminder(accounts)
