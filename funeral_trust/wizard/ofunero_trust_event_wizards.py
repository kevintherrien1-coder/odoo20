from odoo import api, fields, models
from odoo.exceptions import UserError


class OfuneroTrustEventWizardMixin(models.AbstractModel):
    _name = 'ofunero.trust.event.wizard.mixin'
    _description = 'Événement de contrat de préarrangement'

    account_id = fields.Many2one('ofunero.trust.account', string='Contrat', required=True)
    currency_id = fields.Many2one(related='account_id.currency_id')
    date = fields.Date(string='Date', required=True, default=fields.Date.context_today)
    attachment_ids = fields.Many2many('ir.attachment', string='Pièces justificatives')

    def _get_attachments(self):
        """Keep the proofs on the contract register (they are uploaded on the wizard)."""
        self.ensure_one()
        self.attachment_ids.write({'res_model': 'ofunero.trust.account', 'res_id': self.account_id.id})
        return self.attachment_ids


class OfuneroTrustResolutionWizard(models.TransientModel):
    _name = 'ofunero.trust.resolution.wizard'
    _inherit = ['ofunero.trust.event.wizard.mixin']
    _description = 'Résoudre un contrat de préarrangement'

    date = fields.Date(string="Avis de résolution envoyé le")
    reason = fields.Selection(
        [('buyer', "Demande de l'acheteur"),
         ('heirs', 'Héritiers, successibles ou liquidateur'),
         ('default', 'Défaut de paiement'),
         ('transfer', 'Transfert vers une autre entreprise')],
        string='Motif', required=True, default='buyer')
    transfer_company = fields.Char(string='Entreprise qui reprend le contrat')
    resolution_type = fields.Selection(
        [('free', 'Sans frais ni pénalité (art. 10)'), ('penalty', 'Avec pénalité (art. 13)')],
        compute='_compute_preview', string='Type')
    refund_amount = fields.Monetary(compute='_compute_preview', string="À rembourser à l'acheteur")
    retained_by_seller = fields.Monetary(compute='_compute_preview', string='Gardé par le vendeur')

    @api.depends('account_id', 'date')
    def _compute_preview(self):
        for wizard in self:
            if not wizard.account_id or not wizard.date:
                wizard.resolution_type = False
                wizard.refund_amount = wizard.retained_by_seller = 0.0
                continue
            values = wizard.account_id._get_resolution_values(wizard.date)
            wizard.resolution_type = values['resolution_type']
            wizard.refund_amount = values['refund_amount']
            wizard.retained_by_seller = values['retained_by_seller']

    def action_confirm(self):
        self.ensure_one()
        if not self.attachment_ids:
            raise UserError(self.env._("Joignez l'avis écrit ou la formule de résolution de l'acheteur."))
        if self.reason == 'transfer' and not self.transfer_company:
            raise UserError(self.env._("Indiquez l'entreprise qui reprend le contrat."))
        self.account_id._resolve(self.date, self.reason, self.transfer_company, self._get_attachments())
        return {'type': 'ir.actions.act_window_close'}


class OfuneroTrustModificationWizard(models.TransientModel):
    _name = 'ofunero.trust.modification.wizard'
    _inherit = ['ofunero.trust.event.wizard.mixin']
    _description = 'Modifier le prix d’un contrat de préarrangement'

    date = fields.Date(string='Modification signée le')
    old_total = fields.Monetary(related='account_id.contract_total', string='Prix actuel')
    new_total = fields.Monetary(string='Nouveau prix total', required=True)

    def action_confirm(self):
        self.ensure_one()
        if not self.attachment_ids:
            raise UserError(self.env._("Joignez l'écrit qui modifie le contrat (art. 4 et 7)."))
        if self.new_total < 0:
            raise UserError(self.env._("Le prix ne peut pas être négatif."))
        self.account_id._modify(self.new_total, self.date, self._get_attachments())
        return {'type': 'ir.actions.act_window_close'}


class OfuneroTrustFurnishedWizard(models.TransientModel):
    _name = 'ofunero.trust.furnished.wizard'
    _inherit = ['ofunero.trust.event.wizard.mixin']
    _description = 'Bien ou service fourni avant le décès'

    date = fields.Date(string='Fourni le')
    description = fields.Char(string='Bien ou service', required=True)
    price = fields.Monetary(string='Prix au contrat', required=True)
    delivery_mode = fields.Selection(
        [('possession', "Remis à l'acheteur (accusé de réception signé)"),
         ('reserved', "Identifié et réservé pour l'acheteur (avis)"),
         ('service', 'Service rendu (avis)')],
        string='Mode', required=True, default='possession')
    location = fields.Char(string='Identification et endroit')

    def action_confirm(self):
        self.ensure_one()
        if self.price <= 0:
            raise UserError(self.env._("Le prix doit être positif."))
        furnished = self.account_id._record_furnished(
            self.description, self.price, self.date, self.delivery_mode, self._get_attachments())
        furnished.location = self.location
        return self.env.ref('funeral_trust.action_report_trust_furnished').report_action(furnished)


class OfuneroTrustExecutionWizard(models.TransientModel):
    _name = 'ofunero.trust.execution.wizard'
    _inherit = ['ofunero.trust.event.wizard.mixin']
    _description = 'Exécution au décès'

    date = fields.Date(string='Biens et services fournis le')
    attestation_number = fields.Char(string="N° d'attestation du bulletin de décès", required=True)
    declaration_mode = fields.Selection(
        [('sworn', 'Déclaration assermentée du vendeur'),
         ('liquidator', 'Écrit signé du liquidateur ou du proche (r. 1, art. 12)')],
        string='Forme de la déclaration', required=True, default='liquidator')
    signer = fields.Char(string='Liquidateur ou proche qui signe')
    description = fields.Text(string='Biens et services fournis', required=True)
    claimed = fields.Monetary(string='Montant réclamé au dépositaire', required=True)
    balance_principal = fields.Monetary(related='account_id.balance_principal')
    estate_balance = fields.Monetary(related='account_id.amount_remaining', string='Solde impayé du contrat')

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        account = self.env['ofunero.trust.account'].browse(res.get('account_id'))
        if account:
            res.setdefault('claimed', account.balance_principal)
            res.setdefault('description', '\n'.join(
                account.order_id.order_line.filtered(lambda line: not line.display_type).mapped('name')))
        return res

    def action_confirm(self):
        self.ensure_one()
        self.account_id._execute(
            self.date, self.attestation_number, self.declaration_mode, self.description, self.claimed,
            signer=self.signer, attachments=self._get_attachments())
        return self.env.ref('funeral_trust.action_report_trust_death_declaration').report_action(self.account_id)


class OfuneroTrustJudgmentWizard(models.TransientModel):
    _name = 'ofunero.trust.judgment.wizard'
    _inherit = ['ofunero.trust.event.wizard.mixin']
    _description = 'Retrait ordonné par jugement'

    date = fields.Date(string='Jugement rendu le')
    reference = fields.Char(string='Référence du jugement', required=True)
    amount = fields.Monetary(string='Somme à libérer', required=True)

    def action_confirm(self):
        self.ensure_one()
        if not self.attachment_ids:
            raise UserError(self.env._("Joignez une copie conforme du jugement (art. 31, 7°)."))
        self.account_id._add_withdrawal(
            'judgment', self.amount, self.env._("Jugement %s", self.reference),
            attachments=self._get_attachments())
        return {'type': 'ir.actions.act_window_close'}


class OfuneroTrustDepositaryChangeWizard(models.TransientModel):
    """Transfer of all trust funds to another depositary (art. 35; r. 1, art. 8 to 10)."""
    _name = 'ofunero.trust.depositary.change.wizard'
    _description = 'Changer de dépositaire'

    depositary_id = fields.Many2one('ofunero.trust.depositary', string='Dépositaire actuel', required=True)
    new_depositary_id = fields.Many2one(
        'ofunero.trust.depositary', string='Nouveau dépositaire', required=True,
        domain="[('id', '!=', depositary_id), ('company_id', '=', company_id)]")
    company_id = fields.Many2one(related='depositary_id.company_id')
    date = fields.Date(string='Transfert le', required=True, default=fields.Date.context_today)

    def action_confirm(self):
        self.ensure_one()
        old, new = self.depositary_id, self.new_depositary_id
        if not new.engagement_date:
            raise UserError(self.env._(
                "Le nouveau dépositaire doit d'abord signer l'engagement de l'annexe 2 (r. 1, art. 8)."))
        if self.env['ofunero.trust.batch'].search_count([('depositary_id', '=', old.id), ('state', '!=', 'done')]):
            raise UserError(self.env._("Confirmez ou annulez d'abord les bordereaux en cours de %s.", old.name))
        accounts = self.env['ofunero.trust.account'].search([('depositary_id', '=', old.id)])
        balance = sum(accounts.mapped('balance_total'))
        accounts.write({'depositary_id': new.id})
        if old.company_id.trust_depositary_id == old:
            old.company_id.trust_depositary_id = new
        body = self.env._(
            "Transfert de la totalité des fonds en fidéicommis (%(amount)s, %(count)s contrats) de %(old)s à "
            "%(new)s le %(date)s.", amount=balance, count=len(accounts), old=old.name, new=new.name, date=self.date)
        old.message_post(body=body)
        new.message_post(body=body)
        return {'type': 'ir.actions.act_window_close'}
