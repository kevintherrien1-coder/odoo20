from odoo import SUPERUSER_ID, api, fields, models
from odoo.exceptions import UserError
from odoo.fields import Command
from odoo.tools import email_normalize

PORTAL_REQUESTS_PATH = '/my/demandes'


class OfuneroFuneralCase(models.Model):
    _inherit = 'ofunero.funeral.case'

    online_request_date = fields.Datetime(string='Demande en ligne le', readonly=True, copy=False)
    online_request_kind = fields.Selection(
        [('package', 'Forfait de préarrangement'), ('quote', 'Demande de soumission')],
        string='Demande en ligne', readonly=True, copy=False)
    online_request_message = fields.Text(string='Message de la demande', readonly=True, copy=False)

    # ------------------------------------------------------------------
    # Requests made on the website
    # ------------------------------------------------------------------

    @api.model
    def _create_prearrangement_request(self, template, options, beneficiary_vals, buyer_vals=None, wishes=''):
        order = super()._create_prearrangement_request(template, options, beneficiary_vals, buyer_vals, wishes)
        order.case_id.write({'online_request_date': fields.Datetime.now(), 'online_request_kind': 'package'})
        order.case_id._send_online_request_receipt()
        return order

    @api.model
    def _create_quote_request(self, case_type, requester_vals, person_vals=None, message=''):
        """Record a quote request made on the website, without a package.

        :param case_type: 'prearrangement' (planning ahead) or 'at_need' (a death)
        :param dict requester_vals: validated contact values of the person asking
        :param dict person_vals: first and last names of the person concerned,
            None when it is the requester (planning ahead for oneself)
        :return: the new case
        """
        if case_type not in ('prearrangement', 'at_need'):
            raise UserError(self.env._("Type de demande invalide."))
        request_values = {
            'online_request_date': fields.Datetime.now(),
            'online_request_kind': 'quote',
            'online_request_message': message or False,
        }
        case = self.browse()
        if person_vals:
            requester = self._get_request_contact(requester_vals)
            # Only the names are known: always a new contact, never someone else's.
            person = self.env['res.partner'].create({
                'first_name': person_vals['first_name'], 'last_name': person_vals['last_name']})
        else:
            requester = person = self._get_request_contact(requester_vals, case_type=case_type)
            # A person has a single case: a new request of the same person goes in it.
            case = self.with_context(active_test=False).search([('partner_id', '=', person.id)], limit=1)
        if case:
            case.write(request_values)
            case.message_post(body=self.env._("Nouvelle demande de soumission en ligne : %s", message))
        else:
            case = self.create({
                **request_values,
                'partner_id': person.id,
                'responsible_partner_id': requester.id,
                'case_type': case_type,
                # Created by the public user: the advisor is chosen by _get_alert_user.
                'user_id': False,
                'company_id': self.env.company.id,
            })
        if case_type == 'at_need':
            summary = self.env._("Demande de soumission en ligne : un décès, rappeler aujourd'hui")
        else:
            summary = self.env._("Demande de soumission en ligne : préarrangement")
        case.activity_schedule(
            'mail.mail_activity_data_call',
            user_id=case._get_alert_user().id,
            summary=summary,
            note=self.env._("Rappeler %(name)s au %(phone)s, puis préparer la soumission.",
                            name=requester.name, phone=requester.phone or '-'),
        )
        case._send_online_request_receipt()
        return case

    # ------------------------------------------------------------------
    # Portal access of the requester
    # ------------------------------------------------------------------

    def _get_online_requester(self):
        self.ensure_one()
        return self.responsible_partner_id or self.partner_id

    def _ensure_requester_portal_user(self, partner):
        """Return the account of ``partner``, created as a portal account if
        missing; an empty recordset when the email is used by another account."""
        email = email_normalize(partner.email)
        if partner.user_ids:
            return partner.user_ids[:1]
        if not email:
            return self.env['res.users']
        # sudo: accounts are read and created for the requester's own email only.
        Users = self.env['res.users'].sudo().with_context(active_test=False)
        if Users.search_count([('login', '=ilike', email)], limit=1):
            return self.env['res.users']
        company = self.company_id or self.env.company
        user = Users.with_company(company).with_context(no_reset_password=True)._create_user_from_template({
            'email': email,
            'login': email,
            'partner_id': partner.id,
            'company_id': company.id,
            'company_ids': [Command.set(company.ids)],
        })
        user.write({'group_ids': [
            Command.link(self.env.ref('base.group_portal').id),
            Command.unlink(self.env.ref('base.group_public').id),
        ]})
        return user

    def _send_online_request_receipt(self):
        """Email the requester that the request is received, with the access to
        the portal page that follows it. The account is created if needed: it
        stays unusable until the owner of the email sets a password."""
        template = self.env.ref('funeral_online_request.mail_template_online_request_received')
        for case in self:
            # sudo: the requester's contact and account, created by this request.
            partner = case.sudo()._get_online_requester()
            if not partner.email:
                continue
            user = case.sudo()._ensure_requester_portal_user(partner)
            if user and not (user.login_date or user._is_internal()):
                partner.signup_prepare()
                url = partner._get_signup_url_for_action(url=PORTAL_REQUESTS_PATH)[partner.id]
            elif user:
                url = partner.get_base_url() + PORTAL_REQUESTS_PATH
            else:
                url = False
            # Sent as the superuser: the email holds the requester's signup link,
            # that no employee must get from the message.
            template.with_user(SUPERUSER_ID).with_context(online_request_url=url).send_mail(
                case.id, email_values={'recipient_ids': [Command.set(partner.ids)]})

    # ------------------------------------------------------------------
    # Portal
    # ------------------------------------------------------------------

    @api.model
    def _get_online_request_domain(self, partner):
        """Cases the portal user ``partner`` follows on /my/demandes."""
        return [
            '|', ('responsible_partner_id', '=', partner.id), ('sale_order_ids.partner_id', '=', partner.id),
            '|', ('online_request_date', '!=', False), ('case_type', '=', 'prearrangement'),
        ]
