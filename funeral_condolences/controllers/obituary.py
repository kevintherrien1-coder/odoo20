from datetime import timedelta

from odoo import fields, http
from odoo.exceptions import UserError
from odoo.http import request
from odoo.tools import email_normalize

from odoo.addons.funeral_condolences.models.ofunero_condolence import (
    AUTHOR_NAME_MAX_LENGTH,
    MESSAGE_MAX_LENGTH,
)
from odoo.addons.funeral_deceased.controllers.obituary import (
    DeceasedObituaryController,
    format_date_fr,
)

# Hidden field that humans never see nor fill: a value means a bot.
HONEYPOT_FIELD = 'website_url'
EMAIL_MAX_LENGTH = 254
# Brakes against a flood of messages (a bot, or the same person again and
# again): moderation stays possible. The reCAPTCHA and nginx come first.
MAX_PENDING_PER_CASE = 50
MAX_PER_EMAIL_PER_HOUR = 3


class CondolenceObituaryController(DeceasedObituaryController):

    def _prepare_obituary_values(self, case, **kwargs):
        values = super()._prepare_obituary_values(case, **kwargs)
        values.update({
            'condolences': self._get_obituary_condolences(case),
            'condolence_form_action': '%s/message' % values['obituary_url'],
            'condolence_honeypot_field': HONEYPOT_FIELD,
            'condolence_name_max_length': AUTHOR_NAME_MAX_LENGTH,
            'condolence_message_max_length': MESSAGE_MAX_LENGTH,
            'condolence_relations': self._get_relation_selection(),
            'condolence_status': (
                kwargs.get('condolence') if kwargs.get('condolence') in ('sent', 'error', 'captcha', 'busy') else ''
            ),
        })
        return values

    def _get_relation_selection(self):
        """Return the (value, label) pairs of ofunero.condolence.relation."""
        field = request.env['ofunero.condolence']._fields['relation']
        return field._description_selection(request.env)

    def _get_obituary_condolences(self, case):
        # sudo: ofunero.condolence is not readable by the public user; only
        # the published, non-private, non-hidden messages of a published obituary are
        # read, and only the values below are exported to the page.
        messages = request.env['ofunero.condolence'].sudo().search([
            ('case_id', '=', case.id),
            ('state', '=', 'published'),
            ('visibility', 'in', ('public', 'anonymous')),
            ('obituary_hidden', '=', False),
        ], order='date desc, id desc')
        relation_labels = dict(self._get_relation_selection())
        result = []
        for message in messages:
            local_date = self._to_local(message.date)
            show_relation = message.relation and message.relation != 'other'
            result.append({
                'author': (
                    request.env._("Un proche") if message.visibility == 'anonymous'
                    else message.author_name
                ),
                'relation': relation_labels[message.relation] if show_relation else '',
                'date': format_date_fr(local_date),
                'date_iso': local_date.date().isoformat(),
                'message': message.message,
            })
        return result

    def _is_condolence_flood(self, case, email):
        """Whether the case already waits on too many messages, or this address
        wrote too often in the last hour."""
        # sudo: the public user cannot read ofunero.condolence; only counted.
        Condolence = request.env['ofunero.condolence'].sudo()
        if Condolence.search_count([('case_id', '=', case.id), ('state', '=', 'draft')]) >= MAX_PENDING_PER_CASE:
            return True
        since = fields.Datetime.now() - timedelta(hours=1)
        return Condolence.search_count([
            ('case_id', '=', case.id), ('author_email', '=', email), ('create_date', '>=', since),
        ]) >= MAX_PER_EMAIL_PER_HOUR

    def _get_condolence_values(self, post):
        """Validate the public form and return the values to create, or None."""
        author_name = (post.get('author_name') or '').strip()
        message = (post.get('message') or '').strip()
        email = email_normalize((post.get('author_email') or '').strip())
        if not author_name or len(author_name) > AUTHOR_NAME_MAX_LENGTH:
            return None
        if not message or len(message) > MESSAGE_MAX_LENGTH:
            return None
        if not email or len(email) > EMAIL_MAX_LENGTH:
            return None
        # Optional: an unknown value is ignored rather than rejecting the message.
        relation = post.get('relation')
        if relation not in dict(self._get_relation_selection()):
            relation = False
        return {
            'author_name': author_name,
            'author_email': email,
            'relation': relation,
            'message': message,
            'visibility': 'family' if post.get('is_private') else 'public',
            'state': 'draft',
        }

    @http.route('/avis-de-deces/<string:slug>/message', type='http', auth='public',
                website=True, methods=['POST'])
    def condolence_submit(self, slug, **post):
        case = self._get_obituary_case(slug)
        # Messages only for a public obituary, never on an employee's preview.
        if not case or not case.is_deceased or not case.obituary_published:
            return request.not_found()
        url = case.get_obituary_url()
        if post.get(HONEYPOT_FIELD):
            # Pretend success so that the bot learns nothing.
            return request.redirect('%s?condolence=sent#o_funeral_condolence_form' % url)
        try:
            # Inactive (always passes) while no reCAPTCHA key is configured.
            request.env['ir.http']._verify_request_recaptcha_token('funeral_condolence')
        except UserError:
            return request.redirect('%s?condolence=captcha#o_funeral_condolence_form' % url)
        values = self._get_condolence_values(post)
        if values is None:
            return request.redirect('%s?condolence=error#o_funeral_condolence_form' % url)
        if self._is_condolence_flood(case, values['author_email']):
            return request.redirect('%s?condolence=busy#o_funeral_condolence_form' % url)
        # sudo: the public user cannot create ofunero.condolence. Values are
        # whitelisted by _get_condolence_values, the state is forced to draft
        # (published only after moderation) and the obituary is published.
        request.env['ofunero.condolence'].sudo().create({
            **values,
            'case_id': case.id,
        })
        return request.redirect('%s?condolence=sent#o_funeral_condolence_form' % url)
