from datetime import date, timedelta

from odoo import fields, http
from odoo.exceptions import UserError
from odoo.http import request
from odoo.tools import email_normalize

# Hidden field that humans never see nor fill: a value means a bot.
HONEYPOT_FIELD = 'website_url'
NAME_MAX_LENGTH = 80
TEXT_MAX_LENGTH = 120
PHONE_MAX_LENGTH = 30
EMAIL_MAX_LENGTH = 254
WISHES_MAX_LENGTH = 2000
SESSION_KEY = 'funeral_prearrangement_summary'
# Brakes against a flood of requests, each of which creates contacts, a case
# and a quotation: per address, and for the whole funeral home. The
# reCAPTCHA and nginx come first.
REQUESTS_PER_EMAIL_PER_DAY = 3
PUBLIC_REQUESTS_PER_HOUR = 20


class PrearrangementController(http.Controller):

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _get_offers(self):
        # sudo: sale.order.template is not readable by the public user; only
        # the packages offered in pre-arrangement, of the website's company,
        # are read, and only simple values are exported to the pages.
        company = request.env.website.company_id
        return request.env['sale.order.template'].sudo().search([
            ('is_prearrangement_offer', '=', True),
            ('template_type', '=', 'quotation'),
            ('company_id', 'in', (False, company.id)),
        ], order='sequence, id')

    def _get_offer(self, template_id):
        return self._get_offers().filtered(lambda template: template.id == template_id)

    def _line_values(self, line):
        return {
            'id': line.id,
            'name': line.product_id.name if line.product_id else (line.name or ''),
            'description': line.product_id.description_sale or '',
            'quantity': line.product_uom_qty,
            'price': line._get_prearrangement_unit_price() * line.product_uom_qty,
            'item_type': line.funeral_item_type or 'service',
        }

    def _offer_values(self, template):
        base_lines, options = template._get_prearrangement_lines()
        groups = {'service': [], 'good': [], 'disbursement': []}
        for line in base_lines.filtered(lambda line: not line.display_type):
            values = self._line_values(line)
            groups[values['item_type']].append(values)
        return {
            'id': template.id,
            'name': template.name,
            'description': template.public_description or '',
            'price': template.prearrangement_base_price,
            'groups': [
                (label, groups[key]) for key, label in (
                    ('service', request.env._("Services")),
                    ('good', request.env._("Biens")),
                    ('disbursement', request.env._("Débours payés à des tiers")),
                ) if groups[key]
            ],
            'options': [self._line_values(line) for line in options],
            'url': '/prearrangement/%d' % template.id,
        }

    def _get_contact_values(self, post, prefix, errors):
        """Validate the contact fields named <prefix>_<field>; fill errors."""
        def text(name, max_length, required=True):
            value = (post.get('%s_%s' % (prefix, name)) or '').strip()
            if (required and not value) or len(value) > max_length:
                errors.add('%s_%s' % (prefix, name))
            return value

        values = {
            'first_name': text('first_name', NAME_MAX_LENGTH),
            'last_name': text('last_name', NAME_MAX_LENGTH),
            'phone': text('phone', PHONE_MAX_LENGTH),
            'street': text('street', TEXT_MAX_LENGTH, required=False),
            'city': text('city', TEXT_MAX_LENGTH, required=False),
            'zip': text('zip', 12, required=False),
        }
        email = email_normalize((post.get('%s_email' % prefix) or '').strip())
        if not email or len(email) > EMAIL_MAX_LENGTH:
            errors.add('%s_email' % prefix)
        values['email'] = email
        country = request.env.ref('base.ca')
        values['country_id'] = country.id
        values['state_id'] = request.env.ref('base.state_ca_qc').id
        values['lang'] = request.env.lang
        return values

    def _get_request_values(self, template, post):
        """Validate the public form. Return (values, errors)."""
        errors = set()
        beneficiary = self._get_contact_values(post, 'beneficiary', errors)
        birth_date = False
        try:
            birth_date = fields.Date.to_date(post.get('beneficiary_birth_date') or None)
        except ValueError:
            pass
        if not birth_date or birth_date >= date.today() or birth_date.year < 1900:
            errors.add('beneficiary_birth_date')
        beneficiary['birth_date'] = birth_date
        buyer = None
        if not post.get('buyer_is_beneficiary'):
            buyer = self._get_contact_values(post, 'buyer', errors)
        wishes = (post.get('wishes') or '').strip()
        if len(wishes) > WISHES_MAX_LENGTH:
            errors.add('wishes')
        if not post.get('consent'):
            errors.add('consent')
        __, allowed_options = template._get_prearrangement_lines()
        chosen_ids = set()
        for key in post:
            if key.startswith('option_') and key[7:].isdigit():
                chosen_ids.add(int(key[7:]))
        options = allowed_options.filtered(lambda line: line.id in chosen_ids)
        return {
            'beneficiary': beneficiary,
            'buyer': buyer,
            'wishes': wishes,
            'options': options,
        }, errors

    def _is_request_flood(self, email):
        """Whether this address already asked too often today, or the website
        received too many requests in the last hour."""
        # sudo: the public user cannot read quotations; only counted. The
        # requests of the website are those created by an external user.
        Order = request.env['sale.order'].sudo()
        online = [('is_prearrangement', '=', True), ('create_uid.share', '=', True)]
        now = fields.Datetime.now()
        if Order.search_count(online + [('create_date', '>=', now - timedelta(hours=1))]) >= PUBLIC_REQUESTS_PER_HOUR:
            return True
        return Order.search_count(online + [
            ('create_date', '>=', now - timedelta(days=1)),
            ('partner_id.email_normalized', '=', email),
        ]) >= REQUESTS_PER_EMAIL_PER_DAY

    # ------------------------------------------------------------------
    # Routes
    # ------------------------------------------------------------------

    @http.route('/prearrangement', type='http', auth='public', website=True, sitemap=True)
    def prearrangement_offers(self, **kwargs):
        return request.render('funeral_prearrangement.prearrangement_offers', {
            'offers': [self._offer_values(template) for template in self._get_offers()],
            'currency': request.env.website.company_id.currency_id,
        })

    @http.route('/prearrangement/<int:template_id>', type='http', auth='public', website=True,
                methods=['GET', 'POST'], sitemap=False)
    def prearrangement_form(self, template_id, **post):
        template = self._get_offer(template_id)
        if not template:
            return request.not_found()
        errors = set()
        if request.httprequest.method == 'POST':
            if post.get(HONEYPOT_FIELD):
                # Pretend success so that the bot learns nothing.
                return request.redirect('/prearrangement/merci')
            try:
                # Inactive (always passes) while no reCAPTCHA key is configured.
                request.env['ir.http']._verify_request_recaptcha_token('funeral_prearrangement')
            except UserError:
                errors.add('captcha')
            values, form_errors = self._get_request_values(template, post)
            errors |= form_errors
            if not errors and self._is_request_flood((values['buyer'] or values['beneficiary'])['email']):
                errors.add('too_many')
            if not errors:
                # sudo: the public user cannot create contacts, cases nor
                # quotations. Values are whitelisted and validated above,
                # the package is one offered in pre-arrangement, and the
                # quotation stays a draft until an advisor sends it.
                order = request.env['ofunero.funeral.case'].sudo()._create_prearrangement_request(
                    template, values['options'], values['beneficiary'], values['buyer'], values['wishes'])
                request.session[SESSION_KEY] = {
                    'package': template.name,
                    'options': values['options'].mapped('product_id.name'),
                    'amount_untaxed': order.amount_untaxed,
                    'amount_total': order.amount_total,
                    'email': (values['buyer'] or values['beneficiary'])['email'],
                }
                return request.redirect('/prearrangement/merci')
        return request.render('funeral_prearrangement.prearrangement_form', {
            'offer': self._offer_values(template),
            'currency': request.env.website.company_id.currency_id,
            'post': post,
            'errors': errors,
            'honeypot_field': HONEYPOT_FIELD,
            'wishes_max_length': WISHES_MAX_LENGTH,
            'today': date.today().isoformat(),
        })

    @http.route('/prearrangement/merci', type='http', auth='public', website=True, sitemap=False)
    def prearrangement_thanks(self, **kwargs):
        return request.render('funeral_prearrangement.prearrangement_thanks', {
            'summary': request.session.pop(SESSION_KEY, None),
            'currency': request.env.website.company_id.currency_id,
        })
