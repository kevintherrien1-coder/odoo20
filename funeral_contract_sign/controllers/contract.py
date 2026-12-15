from werkzeug.exceptions import NotFound

from odoo import fields, http
from odoo.exceptions import UserError
from odoo.http import request
from odoo.tools import consteq, email_normalize, is_html_empty
from odoo.tools.misc import formatLang

from odoo.addons.funeral_contract_sign.models.sale_order import (
    CORRECTION_MAX_LENGTH,
    RESOLUTION_MAX_LENGTH,
)
from odoo.addons.funeral_deceased.controllers.obituary import format_date_fr
from odoo.addons.funeral_portal.controllers.portal import NOTICE_KEY, FamilyPortal
from odoo.addons.funeral_portal.models.ofunero_family_member import EMAIL_MAX_LENGTH, NAME_MAX_LENGTH

# Contracts opened from the emailed link, remembered for the next screens.
SESSION_KEY = 'funeral_contract_tokens'
# Contracts an employee opened on the funeral home's device for the buyer to sign on the spot.
ON_SITE_SESSION_KEY = 'funeral_contract_on_site'
ADDRESS_MAX_LENGTH = 128
STEPS = ('lire', 'format', 'copie', 'renonciation', 'signer', 'correction', 'refuser', 'fin')
# Steps only the buyer reaches, while the contract waits for the signature.
BUYER_STEPS = ('format', 'copie', 'renonciation', 'signer', 'correction', 'refuser')


class FuneralContractPortal(FamilyPortal):

    # Access

    def _get_contract(self, order_id, access_token=None):
        """Return ``(order sudo-ed, is_buyer, member)`` or answer 404.

        Only the buyer of the contract acts on it: the visitor signed in with
        the buyer's own contact, or who opened the link emailed to the buyer.
        The managers of the family space, the respondent and the employees
        who may preview the family space only see it, in GET.
        """
        # sudo: the access checks below are the security of these pages.
        order = request.env['sale.order'].sudo().browse(order_id).exists()
        if not order or not order.case_id:
            raise NotFound()
        user = request.env.user
        tokens = dict(request.session.get(SESSION_KEY) or {})
        token = access_token or tokens.get(str(order.id))
        is_buyer = bool(token and order.access_token and consteq(order.access_token, token))
        if is_buyer and access_token and tokens.get(str(order.id)) != access_token:
            tokens[str(order.id)] = access_token
            request.session[SESSION_KEY] = tokens
        if not is_buyer and not user._is_public():
            is_buyer = user.partner_id == order.partner_id
        member = request.env['ofunero.family.member']
        if not user._is_public():
            member = member._get_portal_member(user, order.case_id.id)
        if is_buyer:
            return order, True, member
        if request.httprequest.method == 'GET':
            if member and self._can_see_contract(member):
                return order, False, member
            if not member and request.env['ofunero.family.member']._get_staff_preview_member(
                    user, order.case_id.id):
                return order, False, member
        raise NotFound()

    def _can_see_contract(self, member):
        """The contract names the family and its prices: the managers of the
        family space and the respondent only, as for the forms."""
        respondent = member.case_id.responsible_partner_id
        return member.portal_role == 'manager' or bool(respondent and member.partner_id == respondent)

    def _get_buyer_contract(self, order_id):
        order, is_buyer, member = self._get_contract(order_id)
        if not is_buyer:
            raise NotFound()
        return order, member

    # Values

    def _get_contract_url(self, order):
        return '/my/contrat/%d' % order.id

    def _is_on_site(self, order):
        """Whether an employee opened this contract here for the buyer to sign on the spot."""
        return (request.env.user._is_internal()
                and order.id in (request.session.get(ON_SITE_SESSION_KEY) or []))

    def _end_on_site(self, order):
        """The device goes back to the employee: it no longer acts as the buyer."""
        tokens = dict(request.session.get(SESSION_KEY) or {})
        if tokens.pop(str(order.id), None):
            request.session[SESSION_KEY] = tokens
        on_site = [order_id for order_id in request.session.get(ON_SITE_SESSION_KEY) or [] if order_id != order.id]
        request.session[ON_SITE_SESSION_KEY] = on_site

    def _prepare_contract_screen_values(self, order, is_buyer, member):
        case = order.case_id
        contract_url = self._get_contract_url(order)
        family_url = '/my/defunt/%d' % case.id if member else contract_url
        values = self._prepare_family_layout_values()
        values.update({
            'page_name': 'funeral_contract',
            'is_staff_preview': not is_buyer and not member,
            'is_buyer': is_buyer,
            'is_on_site': is_buyer and self._is_on_site(order),
            'family_url': family_url,
            'back_url': family_url if member else None,
            'contract_url': contract_url,
            'deceased': self._prepare_family_deceased_values(case),
            'is_manager': bool(member) and member.portal_role == 'manager',
            'funeral_home': self._get_funeral_home_values(),
            'notice': request.session.pop(NOTICE_KEY, None),
            'contract': self._prepare_contract_values(order),
            # The legal texts of the contract are the templates of the PDF.
            'order': order,
        })
        return values

    def _format_amount(self, order, amount):
        return formatLang(request.env, amount, currency_obj=order.currency_id)

    def _prepare_contract_values(self, order):
        currency_lines = []
        for line in order.order_line.sorted('sequence'):
            if line.display_type == 'line_note':
                currency_lines.append({'kind': 'note', 'name': line.name})
            elif line.display_type == 'line_section':
                currency_lines.append({'kind': 'section', 'name': line.name})
            elif not line.display_type:
                currency_lines.append({
                    'kind': 'line',
                    'name': line.name,
                    'quantity': '%g' % line.product_uom_qty,
                    'price': self._format_amount(order, line.price_subtotal),
                })
        taxes = []
        for subtotal in (order.tax_totals or {}).get('subtotals', []):
            for group in subtotal.get('tax_groups', []):
                taxes.append({
                    'name': group['group_name'],
                    'amount': self._format_amount(order, group['tax_amount_currency']),
                })
        account = order.trust_account_ids[:1] if order.is_prearrangement else order.trust_account_ids.browse()
        free_until = order.cancellation_free_until
        return {
            'name': order.name,
            'is_prearrangement': order.is_prearrangement,
            'sign_state': order.contract_sign_state,
            'buyer_name': order.partner_id.name or '',
            'buyer_role': (
                request.env._("acheteur") if order.is_prearrangement else request.env._("répondant")),
            'beneficiary_name': order.case_id.partner_id.name or '',
            'is_buyer_beneficiary': order.partner_id == order.case_id.partner_id,
            'lines': currency_lines,
            'untaxed': self._format_amount(order, order.amount_untaxed),
            'taxes': taxes,
            'total': self._format_amount(order, order.amount_total),
            'has_note': not is_html_empty(order.note),
            'has_payment_note': not is_html_empty(order.payment_term_id.note),
            'seller_signed_by': order.seller_signed_by or '',
            'seller_signed_on': format_date_fr(order.seller_signed_on and order.seller_signed_on.date()),
            'signed_by': order.signed_by or '',
            'signed_on': format_date_fr(order.signed_on and order.signed_on.date()),
            'email': order.electronic_consent_email or order.partner_id.email or '',
            'double_sent_to': order.electronic_consent_email or '',
            'missing_step': order._get_buyer_missing_step() if order.contract_sign_state == 'buyer' else '',
            'copy_waived': order.copy_waived,
            'copy_recipient': order.copy_recipient_id.name or '',
            'free_until': format_date_fr(free_until),
            'is_free_period': bool(free_until and free_until >= fields.Date.context_today(order)),
            'can_end': order._can_send_resolution_notice(),
            'resolution_date': format_date_fr(
                order.resolution_notice_date and order.resolution_notice_date.date()),
            'has_trust': bool(account),
            'download_url': '%s/telecharger' % self._get_contract_url(order) if order.signed_attachment_id else '',
            'correction_max_length': CORRECTION_MAX_LENGTH,
            'resolution_max_length': RESOLUTION_MAX_LENGTH,
            'name_max_length': NAME_MAX_LENGTH,
            'email_max_length': EMAIL_MAX_LENGTH,
            'address_max_length': ADDRESS_MAX_LENGTH,
        }

    def _redirect_with_notice(self, url, message, level='success'):
        request.session[NOTICE_KEY] = {'level': level, 'message': message}
        return request.redirect(url)

    def _next_step_url(self, order):
        step = order._get_buyer_missing_step()
        return '%s?etape=%s' % (self._get_contract_url(order), step or 'signer')

    # Pages

    @http.route('/my/contrat/<int:order_id>', type='http', auth='public', website=True, sitemap=False)
    def contract_page(self, order_id, access_token=None, etape='', qui='', **kwargs):
        order, is_buyer, member = self._get_contract(order_id, access_token)
        if access_token:
            # The token stays out of the address bar, history and shared screenshots.
            return request.redirect(self._get_contract_url(order) + ('?etape=%s' % etape if etape else ''))
        values = self._prepare_contract_screen_values(order, is_buyer, member)
        state = order.contract_sign_state
        step = etape if etape in STEPS else ''
        if step in BUYER_STEPS and (not is_buyer or state != 'buyer'):
            step = ''
        if step == 'fin' and (not is_buyer or not order._can_send_resolution_notice()):
            step = ''
        if step == 'fin':
            values['resolution'] = {
                key: (self._format_amount(order, value) if isinstance(value, float) else value)
                for key, value in order._get_resolution_preview().items()
            }
            values['resolution']['free_until'] = format_date_fr(values['resolution']['free_until'])
        values['step'] = step
        values['copy_form'] = bool(qui)
        if step:
            # "Retour" leads back to where the contract stands.
            values['back_url'] = self._get_contract_url(order)
        return self._render_screen('funeral_contract_sign.portal_contract', values)

    @http.route('/my/contrat/<int:order_id>/sur-place', type='http', auth='user', website=True, sitemap=False)
    def contract_on_site(self, order_id, **kwargs):
        """An employee hands the funeral home's device to the buyer, who goes
        through the same screens as from the emailed link (consent to the
        electronic form, copy, signature)."""
        if not request.env.user.has_group('sales_team.group_sale_salesman'):
            raise NotFound()
        order = request.env['sale.order'].browse(order_id).exists()
        if not order or not order.case_id:
            raise NotFound()
        order.check_access('write')
        if order.contract_sign_state != 'buyer' or not order.access_token:
            return request.redirect('/odoo/sale.order/%d' % order.id)
        tokens = dict(request.session.get(SESSION_KEY) or {})
        tokens[str(order.id)] = order.access_token
        request.session[SESSION_KEY] = tokens
        on_site = list(request.session.get(ON_SITE_SESSION_KEY) or [])
        if order.id not in on_site:
            request.session[ON_SITE_SESSION_KEY] = on_site + [order.id]
        return request.redirect(self._get_contract_url(order))

    @http.route('/my/contrat/<int:order_id>/sur-place/fin', type='http', auth='user', website=True, sitemap=False)
    def contract_on_site_end(self, order_id, **kwargs):
        order = request.env['sale.order'].browse(order_id).exists()
        if not order:
            raise NotFound()
        self._end_on_site(order)
        return request.redirect('/odoo/sale.order/%d' % order.id)

    @http.route('/my/contrat/<int:order_id>/aide', type='http', auth='public', website=True, sitemap=False)
    def contract_help(self, order_id, **kwargs):
        order, is_buyer, member = self._get_contract(order_id)
        values = self._prepare_contract_screen_values(order, is_buyer, member)
        values['back_url'] = self._get_contract_url(order)
        return self._render_screen('funeral_portal.portal_family_help', values)

    @http.route('/my/contrat/<int:order_id>/telecharger', type='http', auth='public', sitemap=False)
    def contract_download(self, order_id, **kwargs):
        order, _member = self._get_buyer_contract(order_id)
        attachment = order.signed_attachment_id
        if not attachment:
            raise NotFound()
        return request.env['ir.binary']._get_stream_from(
            attachment, filename='%s.pdf' % order.name).get_response(as_attachment=True)

    @http.route('/my/contrat/<int:order_id>/consentement', type='http', auth='public', website=True,
                methods=['POST'], sitemap=False)
    def contract_consent(self, order_id, choix='', email='', **post):
        order, _member = self._get_buyer_contract(order_id)
        url = self._get_contract_url(order)
        try:
            if choix == 'papier':
                order._record_paper_request()
                return self._redirect_with_notice(url, request.env._(
                    "C'est noté. Le salon vous appellera pour signer le contrat sur papier."))
            if choix != 'oui':
                return request.redirect('%s?etape=format' % url)
            if len(email) > EMAIL_MAX_LENGTH or not email_normalize(email):
                return self._redirect_with_notice('%s?etape=format' % url, request.env._(
                    "Cette adresse courriel ne semble pas complète. Vérifiez-la."), 'warning')
            order._record_electronic_consent(email)
        except UserError as error:
            return self._redirect_with_notice(url, error.args[0], 'warning')
        return request.redirect(self._next_step_url(order))

    @http.route('/my/contrat/<int:order_id>/copie', type='http', auth='public', website=True,
                methods=['POST'], sitemap=False)
    def contract_copy(self, order_id, choix='', **post):
        order, _member = self._get_buyer_contract(order_id)
        url = '%s?etape=copie' % self._get_contract_url(order)
        try:
            if choix == 'personne':
                recipient = self._read_copy_recipient(post)
                if not recipient:
                    return self._redirect_with_notice(url + '&qui=1', request.env._(
                        "Écrivez le nom et l'adresse complète de la personne."), 'warning')
                order._record_copy_choice(recipient)
            elif choix == 'aucune':
                order._record_copy_choice(None)
            else:
                return request.redirect(url)
        except UserError as error:
            return self._redirect_with_notice(url, error.args[0], 'warning')
        return request.redirect(self._next_step_url(order))

    def _read_copy_recipient(self, post):
        """Name and address of the person who gets a copy (art. 7, 8°), or None."""
        values = {
            'name': (post.get('name') or '').strip(),
            'street': (post.get('street') or '').strip(),
            'city': (post.get('city') or '').strip(),
            'zip': (post.get('zip') or '').strip(),
        }
        if not all(values.values()) or len(values['name']) > NAME_MAX_LENGTH or any(
                len(value) > ADDRESS_MAX_LENGTH for value in values.values()):
            return None
        email = (post.get('email') or '').strip()
        if email:
            if len(email) > EMAIL_MAX_LENGTH or not email_normalize(email):
                return None
            values['email'] = email_normalize(email)
        return values

    @http.route('/my/contrat/<int:order_id>/renonciation', type='jsonrpc', auth='public', website=True)
    def contract_copy_waiver(self, order_id, name=None, signature=None):
        order, _member = self._get_buyer_contract(order_id)
        if not signature:
            return {'error': request.env._("Signez dans le cadre, avec le doigt ou la souris.")}
        try:
            order._record_copy_waiver(signature)
        except (UserError, TypeError, ValueError) as error:
            return {'error': error.args[0] if isinstance(error, UserError) else request.env._("Signature invalide.")}
        return {'force_refresh': True, 'redirect_url': self._next_step_url(order)}

    @http.route('/my/contrat/<int:order_id>/signer', type='jsonrpc', auth='public', website=True)
    def contract_sign(self, order_id, name=None, signature=None):
        order, _member = self._get_buyer_contract(order_id)
        name = (name or '').strip()[:NAME_MAX_LENGTH]
        if not name or not signature:
            return {'error': request.env._("Écrivez votre nom et signez dans le cadre.")}
        try:
            order._sign_as_buyer(
                name, signature,
                ip=request.httprequest.remote_addr,
                user_agent=request.httprequest.user_agent.string,
                on_site_user=request.env.user if self._is_on_site(order) else None)
        except UserError as error:
            return {'error': error.args[0]}
        except (TypeError, ValueError):
            return {'error': request.env._("Signature invalide.")}
        request.session[NOTICE_KEY] = {
            'level': 'success',
            'message': request.env._("C'est signé. Votre copie vous a été envoyée par courriel."),
        }
        return {'force_refresh': True, 'redirect_url': self._get_contract_url(order)}

    @http.route('/my/contrat/<int:order_id>/correction', type='http', auth='public', website=True,
                methods=['POST'], sitemap=False)
    def contract_correction(self, order_id, texte='', **post):
        order, _member = self._get_buyer_contract(order_id)
        url = self._get_contract_url(order)
        if not texte.strip():
            return request.redirect('%s?etape=correction' % url)
        try:
            order._record_correction_request(texte)
        except UserError as error:
            return self._redirect_with_notice(url, error.args[0], 'warning')
        return self._redirect_with_notice(url, request.env._(
            "Merci. Le salon corrige le contrat et vous le renvoie. Vous n'avez rien signé."))

    @http.route('/my/contrat/<int:order_id>/refus', type='http', auth='public', website=True,
                methods=['POST'], sitemap=False)
    def contract_refusal(self, order_id, texte='', **post):
        order, _member = self._get_buyer_contract(order_id)
        try:
            order._record_refusal(texte)
        except UserError as error:
            return self._redirect_with_notice(self._get_contract_url(order), error.args[0], 'warning')
        return self._redirect_with_notice(self._get_contract_url(order), request.env._(
            "C'est noté : vous refusez ce contrat. Le salon en est informé."), 'info')

    @http.route('/my/contrat/<int:order_id>/fin', type='http', auth='public', website=True,
                methods=['POST'], sitemap=False)
    def contract_end(self, order_id, texte='', **post):
        order, _member = self._get_buyer_contract(order_id)
        url = self._get_contract_url(order)
        try:
            order._send_resolution_notice(texte)
        except UserError as error:
            return self._redirect_with_notice(url, error.args[0], 'warning')
        return self._redirect_with_notice(url, request.env._(
            "Votre avis est envoyé : le contrat est annulé. Le salon vous rembourse dans les 45 jours."))

    # The family space

    def _prepare_family_values(self, member):
        values = super()._prepare_family_values(member)
        if not member.id:
            return values
        # sudo: the contracts of the visitor's case, signed by the visitor only.
        orders = request.env['sale.order'].sudo().search([
            ('case_id', '=', member.case_id.id),
            ('partner_id', '=', member.partner_id.id),
            ('state', 'in', ('draft', 'sent')),
        ])
        for order in orders.filtered(lambda order: order.contract_sign_state == 'buyer'):
            values['todos'].append({
                'sequence': 5,
                'title': request.env._("Votre contrat est prêt"),
                'text': request.env._(
                    "Le salon a signé le contrat. Lisez-le, puis signez-le à votre tour."),
                'url': self._get_contract_url(order),
                'button': request.env._("Lire et signer le contrat"),
            })
        return values

    def _get_family_accesses(self, member):
        accesses = super()._get_family_accesses(member)
        # sudo: names who signs the contracts of the visitor's case.
        buyers = request.env['sale.order'].sudo().search([
            ('case_id', '=', member.case_id.id), ('state', '!=', 'cancel'),
        ]).partner_id
        relatives = request.env['ofunero.family.member'].sudo().browse([access['id'] for access in accesses])
        for access, relative in zip(accesses, relatives):
            if relative.partner_id and relative.partner_id in buyers:
                access['role_label'] = request.env._("%s · signe le contrat", access['role_label'])
        return accesses
