from odoo import http
from odoo.exceptions import UserError
from odoo.http import request

from odoo.addons.funeral_prearrangement.controllers.main import (
    HONEYPOT_FIELD,
    NAME_MAX_LENGTH,
    PrearrangementController,
)

MESSAGE_MAX_LENGTH = 2000
SESSION_KEY = 'funeral_quote_request_summary'
CASE_TYPES = ('prearrangement', 'at_need')


class QuoteRequestController(PrearrangementController):

    def _get_quote_request_values(self, post):
        """Validate the quote request form. Return (values, errors)."""
        errors = set()
        case_type = post.get('case_type')
        if case_type not in CASE_TYPES:
            errors.add('case_type')
        requester = self._get_contact_values(post, 'requester', errors)
        person = None
        if not (case_type == 'prearrangement' and post.get('for_myself')):
            person = {}
            for name in ('first_name', 'last_name'):
                value = (post.get('person_%s' % name) or '').strip()
                if not value or len(value) > NAME_MAX_LENGTH:
                    errors.add('person_%s' % name)
                person[name] = value
        message = (post.get('message') or '').strip()
        if not message or len(message) > MESSAGE_MAX_LENGTH:
            errors.add('message')
        if not post.get('consent'):
            errors.add('consent')
        return {
            'case_type': case_type,
            'requester': requester,
            'person': person,
            'message': message,
        }, errors

    @http.route('/soumission', type='http', auth='public', website=True, methods=['GET', 'POST'], sitemap=True)
    def quote_request(self, **post):
        errors = set()
        if request.httprequest.method == 'POST':
            if post.get(HONEYPOT_FIELD):
                # Pretend success so that the bot learns nothing.
                return request.redirect('/soumission/merci')
            try:
                # Inactive (always passes) while no reCAPTCHA key is configured.
                request.env['ir.http']._verify_request_recaptcha_token('funeral_online_request')
            except UserError:
                errors.add('captcha')
            values, form_errors = self._get_quote_request_values(post)
            errors |= form_errors
            if not errors:
                # sudo: the public user cannot create contacts nor cases. Values
                # are whitelisted and validated above; nothing is sold nor signed.
                request.env['ofunero.funeral.case'].sudo().with_company(
                    request.env.website.company_id)._create_quote_request(
                    values['case_type'], values['requester'], values['person'], values['message'])
                request.session[SESSION_KEY] = {
                    'case_type': values['case_type'],
                    'email': values['requester']['email'],
                }
                return request.redirect('/soumission/merci')
        elif post.get('type') in CASE_TYPES:
            post = {'case_type': post['type']}
        return request.render('funeral_online_request.quote_request_form', {
            'post': post,
            'errors': errors,
            'honeypot_field': HONEYPOT_FIELD,
            'message_max_length': MESSAGE_MAX_LENGTH,
            'funeral_home': self._get_public_funeral_home(),
        })

    @http.route('/soumission/merci', type='http', auth='public', website=True, sitemap=False)
    def quote_request_thanks(self, **kwargs):
        return request.render('funeral_online_request.quote_request_thanks', {
            'summary': request.session.pop(SESSION_KEY, None),
            'funeral_home': self._get_public_funeral_home(),
        })

    def _get_public_funeral_home(self):
        # sudo: the public phone number of the website's company.
        company = request.env.website.sudo().company_id
        return {'name': company.name, 'phone': company.phone or ''}
