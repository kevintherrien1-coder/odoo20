import hashlib
import re
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools import email_normalize

from odoo.addons.funeral_prearrangement.models.sale_order import OFF_PREMISES_CANCELLATION_DAYS

# Changes that make the contract signed by the funeral home another contract:
# the seller signs again before the buyer may sign (LPC art. 27).
CONTRACT_FIELDS = {
    'order_line', 'partner_id', 'partner_invoice_id', 'payment_term_id', 'note', 'pricelist_id',
    'currency_id', 'company_id', 'case_id', 'is_prearrangement', 'concluded_off_premises',
    'signature_place', 'copy_recipient_id', 'copy_waived', 'validity_date',
}
# Fields the buyer fills in while signing: they do not undo the seller's signature.
BUYER_FIELDS = {'copy_recipient_id', 'copy_waived'}
# A stipulation behind a link is not shown to the buyer (LPC art. 28).
LINK_RE = re.compile(r'<a\s[^>]*href', re.IGNORECASE)
CORRECTION_MAX_LENGTH = 2000
RESOLUTION_MAX_LENGTH = 2000

SIGN_STATES = [
    ('none', 'Pas un contrat du dossier'),
    ('seller', 'À signer par le salon'),
    ('buyer', "À signer par l'acheteur"),
    ('paper', 'Sur papier, au choix de l’acheteur'),
    ('signed', 'Signé'),
    ('refused', 'Refusé'),
    ('resolved', 'Résolu par l’acheteur'),
]


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    # Signature of the funeral home, before the buyer's (LPC art. 27 and 31)
    seller_signature = fields.Image(
        string='Signature du salon', copy=False, attachment=True, max_width=1024, max_height=1024)
    seller_signed_by = fields.Char(string='Signé pour le salon par', copy=False)
    seller_signed_on = fields.Datetime(string='Signé par le salon le', copy=False)
    # The buyer's choices before signing
    electronic_consent_date = fields.Datetime(
        string='Format électronique accepté le', copy=False,
        help="Le contrat est sur papier, sauf si l'acheteur autorise expressément le support "
             "technologique ; son double lui est alors envoyé à l'adresse qu'il fournit "
             "(Loi sur la protection du consommateur, art. 25 et 32).")
    electronic_consent_email = fields.Char(string='Double envoyé à', copy=False)
    paper_requested_date = fields.Datetime(string='Papier demandé le', copy=False)
    copy_waiver_signature = fields.Image(
        string='Signature de la renonciation à la copie', copy=False, attachment=True,
        max_width=1024, max_height=1024,
        help="Signature particulière de l'acheteur qui ne désigne personne (art. 6, al. 2).")
    # Proof of the buyer's signature
    buyer_sign_ip = fields.Char(string='Adresse IP de signature', copy=False, readonly=True)
    buyer_sign_user_agent = fields.Char(string='Navigateur de signature', copy=False, readonly=True)
    buyer_signed_on_site_by = fields.Many2one(
        'res.users', string='Signé sur place avec', copy=False, readonly=True,
        help="Employé qui a remis l'appareil du salon à l'acheteur pour qu'il signe sur place.")
    signed_attachment_id = fields.Many2one(
        'ir.attachment', string='Contrat signé (PDF)', copy=False, readonly=True)
    signed_pdf_checksum = fields.Char(
        string='Empreinte SHA-256 du PDF signé', copy=False, readonly=True,
        help="Garantit l'intégrité du document signé (Loi concernant le cadre juridique des "
             "technologies de l'information).")
    double_sent_date = fields.Datetime(
        string='Double envoyé le', copy=False, readonly=True,
        help="L'acheteur n'est tenu qu'une fois en possession de son double (LPC art. 33) ; le "
             "délai de résolution de 30 jours court à compter de ce moment (art. 10).")
    # After the signature
    correction_request = fields.Text(string='Correction demandée', copy=False, readonly=True)
    resolution_notice_date = fields.Datetime(
        string='Avis de résolution envoyé le', copy=False, readonly=True,
        help="Le contrat est résolu de plein droit dès l'envoi de la formule ou d'un autre avis "
             "écrit de l'acheteur (art. 11, 14 et 15).")
    resolution_notice_text = fields.Text(string="Texte de l'avis de résolution", copy=False, readonly=True)
    contract_sign_state = fields.Selection(
        SIGN_STATES, string='Signature du contrat', compute='_compute_contract_sign_state')
    is_funeral_contract = fields.Boolean(compute='_compute_contract_sign_state')

    @api.depends('case_id', 'state', 'seller_signed_on', 'signature', 'paper_requested_date',
                 'resolution_notice_date')
    def _compute_contract_sign_state(self):
        for order in self:
            order.is_funeral_contract = bool(order.case_id)
            if not order.case_id:
                state = 'none'
            elif order.resolution_notice_date:
                state = 'resolved'
            elif order.signature or order.state == 'sale':
                state = 'signed'
            elif order.state == 'cancel':
                state = 'refused'
            elif order.paper_requested_date:
                state = 'paper'
            elif not order.seller_signed_on:
                state = 'seller'
            else:
                state = 'buyer'
            order.contract_sign_state = state

    @api.depends('double_sent_date')
    def _compute_cancellation_free_until(self):
        super()._compute_cancellation_free_until()
        for order in self.filtered(lambda order: order.cancellation_free_until and order.double_sent_date):
            # Art. 10: 30 days once each party holds a double of the contract.
            order.cancellation_free_until = (
                fields.Date.context_today(order, order.double_sent_date)
                + timedelta(days=OFF_PREMISES_CANCELLATION_DAYS))

    def _get_contract_lang(self):
        """Language of the printed contract: French for a contract of a case (LPC art. 26)."""
        self.ensure_one()
        if not self.case_id or (self.partner_id.lang or '').startswith('fr'):
            return self.partner_id.lang
        french = self.env['res.lang'].search([('code', '=like', 'fr%'), ('active', '=', True)])
        return (french.filtered(lambda lang: lang.code == 'fr_CA') or french[:1]).code or self.partner_id.lang

    def _compute_access_url(self):
        super()._compute_access_url()
        for order in self.filtered('case_id'):
            order.access_url = '/my/contrat/%d' % order.id

    # ------------------------------------------------------------------
    # Rules
    # ------------------------------------------------------------------

    def write(self, vals):
        changed = CONTRACT_FIELDS.intersection(vals) - BUYER_FIELDS
        if changed and not self.env.context.get('funeral_contract_keep_seller_signature'):
            unsigned = self.filtered(
                lambda order: order.seller_signed_on and not order.signature
                and order.state in ('draft', 'sent'))
            if unsigned:
                res = super().write(vals)
                unsigned._reset_seller_signature()
                return res
        return super().write(vals)

    def _reset_seller_signature(self):
        self.write({'seller_signature': False, 'seller_signed_by': False, 'seller_signed_on': False})
        for order in self:
            order.message_post(body=self.env._(
                "Le contrat a changé : le salon doit le signer de nouveau avant de l'envoyer."))

    def _has_to_be_signed(self):
        # The funeral home signs and hands over the contract first (LPC art. 27).
        return super()._has_to_be_signed() and (not self.case_id or bool(self.seller_signed_on))

    def _has_to_be_paid(self):
        # Pre-arrangement: no payment before the end of the cancellation period
        # (art. 12); the funeral home collects afterwards, through the trust register.
        if self.case_id and self.is_prearrangement:
            return False
        return super()._has_to_be_paid()

    def action_quotation_send(self):
        for order in self.filtered(lambda order: order.case_id and order.state in ('draft', 'sent')):
            if not order.seller_signed_on and not self.env.context.get('proforma'):
                raise UserError(self.env._(
                    "Signez le contrat %s pour le salon avant de l'envoyer : le commerçant signe en "
                    "premier (Loi sur la protection du consommateur, art. 27).", order.name))
            if not order.require_signature:
                order.require_signature = True
        return super().action_quotation_send()

    def action_open_seller_sign(self):
        self.ensure_one()
        if self.state not in ('draft', 'sent') or self.signature:
            raise UserError(self.env._("Ce contrat est déjà conclu."))
        return {
            'name': self.env._("Signer pour le salon"),
            'type': 'ir.actions.act_window',
            'res_model': 'ofunero.contract.seller.sign',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_order_id': self.id, 'default_name': self.env.user.name},
        }

    def _sign_as_seller(self, name, signature):
        self.ensure_one()
        if self.state not in ('draft', 'sent') or self.signature:
            raise UserError(self.env._("Ce contrat est déjà conclu."))
        if not name or not signature:
            raise UserError(self.env._("Le nom et la signature sont obligatoires."))
        if any(LINK_RE.search(str(note or '')) for note in (self.note, self.payment_term_id.note)):
            raise UserError(self.env._(
                "Les conditions du contrat renvoient à un lien. L'acheteur doit voir toutes les "
                "stipulations sans suivre de lien (Loi sur la protection du consommateur, art. 28) : "
                "écrivez le texte des conditions dans le contrat."))
        values = {
            'seller_signature': signature,
            'seller_signed_by': name,
            'seller_signed_on': fields.Datetime.now(),
            'require_signature': True,
        }
        if self.is_prearrangement:
            # Signed online: concluded elsewhere than at the establishment (art. 5 and 10).
            values['concluded_off_premises'] = True
        self.with_context(funeral_contract_keep_seller_signature=True).write(values)
        self.message_post(body=self.env._("Contrat signé pour le salon par %s.", name))

    def action_open_onsite_sign(self):
        """Open the buyer's signing screens on this device, for the buyer to sign
        on the spot (a tablet during the meeting): the same screens and steps as
        from the emailed link."""
        self.ensure_one()
        if self.contract_sign_state == 'seller':
            raise UserError(self.env._(
                "Signez le contrat pour le salon avant de le faire signer : le commerçant signe en "
                "premier (Loi sur la protection du consommateur, art. 27)."))
        if self.contract_sign_state != 'buyer':
            raise UserError(self.env._("Ce contrat ne peut pas être signé en ce moment."))
        self._portal_ensure_token()
        return {
            'type': 'ir.actions.act_url',
            'url': '/my/contrat/%d/sur-place' % self.id,
            'target': 'self',
        }

    # ------------------------------------------------------------------
    # The buyer, from the portal (the record is sudo-ed by the controller)
    # ------------------------------------------------------------------

    def _check_buyer_can_act(self):
        self.ensure_one()
        if self.contract_sign_state != 'buyer' or not self._has_to_be_signed():
            raise UserError(self.env._("Ce contrat ne peut pas être signé en ce moment."))

    def _record_electronic_consent(self, email):
        self._check_buyer_can_act()
        email = email_normalize(email or '')
        if not email:
            raise UserError(self.env._("Entrez une adresse courriel valide."))
        self.with_context(funeral_contract_keep_seller_signature=True).write({
            'electronic_consent_date': fields.Datetime.now(),
            'electronic_consent_email': email,
        })

    def _record_paper_request(self):
        self._check_buyer_can_act()
        self.paper_requested_date = fields.Datetime.now()
        self.activity_schedule(
            'mail.mail_activity_data_todo', user_id=self.user_id.id or self.env.ref('base.user_admin').id,
            summary=self.env._("Contrat à signer sur papier"),
            note=self.env._("%s préfère signer le contrat sur papier. Communiquez avec lui ou elle.",
                            self.partner_id.name))
        self.message_post(body=self.env._("L'acheteur préfère signer le contrat sur papier."))

    def _record_copy_choice(self, recipient_values=None):
        """Art. 6: the person who gets a copy, or nobody (signed apart, see
        ``_record_copy_waiver``)."""
        self._check_buyer_can_act()
        if recipient_values:
            recipient = self.env['res.partner'].create(recipient_values)
            self.write({'copy_recipient_id': recipient.id, 'copy_waived': False,
                        'copy_waiver_signature': False})
        else:
            self.write({'copy_recipient_id': False, 'copy_waived': True})

    def _record_copy_waiver(self, signature):
        self._check_buyer_can_act()
        if not self.copy_waived:
            raise UserError(self.env._("Aucune renonciation à signer."))
        self.copy_waiver_signature = signature

    def _get_buyer_missing_step(self):
        """The step the buyer still has to go through before signing, or ''."""
        self.ensure_one()
        if not self.electronic_consent_date:
            return 'format'
        if self.is_prearrangement and not self.copy_recipient_id and not self.copy_waived:
            return 'copie'
        if self.is_prearrangement and self.copy_waived and not self.copy_waiver_signature:
            return 'renonciation'
        return ''

    def _sign_as_buyer(self, name, signature, ip=None, user_agent=None, on_site_user=None):
        """Sign, conclude the contract (LPC art. 30) and send its double (art. 32).

        :param on_site_user: the employee who handed the funeral home's device to
            the buyer, when the buyer signs on the spot
        """
        self._check_buyer_can_act()
        if self._get_buyer_missing_step():
            raise UserError(self.env._("Il reste une étape avant de signer."))
        if not name or not signature:
            raise UserError(self.env._("Le nom et la signature sont obligatoires."))
        self.with_context(funeral_contract_keep_seller_signature=True).write({
            'signature': signature,
            'signed_by': name,
            'signed_on': fields.Datetime.now(),
            'buyer_sign_ip': (ip or '')[:64],
            'buyer_sign_user_agent': (user_agent or '')[:255],
            'buyer_signed_on_site_by': on_site_user.id if on_site_user else False,
        })
        if on_site_user:
            self.message_post(body=self.env._(
                "L'acheteur a signé sur place, sur l'appareil remis par %s.", on_site_user.name))
        self.action_confirm()
        self._send_signed_double()

    def _render_signed_contract(self):
        self.ensure_one()
        content, _report_type = self.env['ir.actions.report'].with_context(
            sale_include_signature=True)._render_qweb_pdf('sale.action_report_saleorder', self.ids)
        return content

    def _send_signed_double(self):
        """Give the buyer a double of the signed contract, easy to keep and print (art. 32)."""
        self.ensure_one()
        content = self._render_signed_contract()
        attachment = self.env['ir.attachment'].create({
            'name': self.env._("Contrat %s signé.pdf", self.name),
            'raw': content,
            'res_model': self._name,
            'res_id': self.id,
            'mimetype': 'application/pdf',
        })
        now = fields.Datetime.now()
        self.write({
            'signed_attachment_id': attachment.id,
            'signed_pdf_checksum': hashlib.sha256(content).hexdigest(),
            'double_sent_date': now,
        })
        template = self.env.ref('funeral_contract_sign.mail_template_contract_double')
        template.send_mail(self.id, email_values={'attachment_ids': [attachment.id]})
        self.message_post(body=self.env._(
            "Contrat signé par %(name)s ; double envoyé à %(email)s (empreinte SHA-256 %(checksum)s).",
            name=self.signed_by, email=self.electronic_consent_email, checksum=self.signed_pdf_checksum))
        if self.is_prearrangement and self.trust_account_ids:
            # The cancellation period runs from the double (art. 10).
            self.trust_account_ids.write({
                'copy_received_date': fields.Date.context_today(self, now),
            })
            self.trust_account_ids._check_cooling_off_state()

    def _record_correction_request(self, text):
        """LPC art. 54.5: the buyer may have errors corrected before concluding."""
        self._check_buyer_can_act()
        text = (text or '').strip()[:CORRECTION_MAX_LENGTH]
        if not text:
            raise UserError(self.env._("Écrivez ce qu'il faut corriger."))
        self.correction_request = text
        self.activity_schedule(
            'mail.mail_activity_data_todo', user_id=self.user_id.id or self.env.ref('base.user_admin').id,
            summary=self.env._("Correction demandée au contrat"), note=text)
        self.message_post(body=self.env._("Correction demandée par l'acheteur : %s", text))

    def _record_refusal(self, reason=''):
        """LPC art. 54.5: the buyer may refuse the offer."""
        self._check_buyer_can_act()
        reason = (reason or '').strip()[:CORRECTION_MAX_LENGTH]
        self._action_cancel()
        # Cached in sudo for the flush of the monetary fields (see sale's portal_quote_decline).
        self.order_line.currency_id  # noqa: B018
        self.message_post(body=self.env._("Contrat refusé par l'acheteur. %s", reason))

    def _can_send_resolution_notice(self):
        self.ensure_one()
        return bool(self.is_prearrangement and self.state == 'sale' and not self.resolution_notice_date
                    and self.trust_account_ids.filtered(
                        lambda account: account.state not in ('resolved', 'executed', 'closed')))

    def _get_resolution_preview(self):
        """Refund and penalty if the buyer sends the notice today (art. 10, 13, 17)."""
        self.ensure_one()
        account = self.trust_account_ids[:1]
        values = account._get_resolution_values(fields.Date.context_today(self))
        return {
            'is_free': values['resolution_type'] == 'free',
            'refund_amount': values['refund_amount'],
            'retained_by_seller': values['retained_by_seller'],
            'free_until': account.cooling_off_end,
        }

    def _send_resolution_notice(self, text=''):
        """The buyer ends the contract by a written notice (art. 11 and 14).

        The contract is resolved as soon as the notice is sent (art. 11 and 15):
        the notice is kept as a PDF, the funeral home and the buyer get it by
        email and the trust register records the resolution; when it cannot
        (a deposit to confirm), the funeral home gets an activity to finish it.
        """
        self.ensure_one()
        if not self._can_send_resolution_notice():
            raise UserError(self.env._("Ce contrat ne peut pas être annulé en ligne."))
        now = fields.Datetime.now()
        self.write({
            'resolution_notice_date': now,
            'resolution_notice_text': (text or '').strip()[:RESOLUTION_MAX_LENGTH] or False,
        })
        content, _report_type = self.env['ir.actions.report']._render_qweb_pdf(
            'funeral_contract_sign.action_report_resolution_notice', self.ids)
        account = self.trust_account_ids.filtered(
            lambda acc: acc.state not in ('resolved', 'executed', 'closed'))[:1]
        attachment = self.env['ir.attachment'].create({
            'name': self.env._("Avis de résolution %s.pdf", self.name),
            'raw': content,
            'res_model': account._name,
            'res_id': account.id,
            'mimetype': 'application/pdf',
        })
        template = self.env.ref('funeral_contract_sign.mail_template_resolution_notice')
        template.send_mail(self.id, email_values={'attachment_ids': [attachment.id]})
        self.message_post(body=self.env._("Avis de résolution envoyé par l'acheteur en ligne."))
        try:
            with self.env.cr.savepoint():
                account._resolve(fields.Date.context_today(self, now), 'buyer', attachments=attachment)
        except UserError as error:
            account.activity_schedule(
                'mail.mail_activity_data_todo',
                user_id=self.user_id.id or self.env.ref('base.user_admin').id,
                summary=self.env._("Avis de résolution reçu en ligne : à terminer"),
                note=self.env._("Le contrat est résolu depuis l'envoi de l'avis (art. 11 et 15). "
                                "Terminez la résolution du registre : %s", error.args[0]))
