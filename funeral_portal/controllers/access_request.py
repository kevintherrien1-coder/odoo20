from werkzeug.exceptions import NotFound

from odoo import http
from odoo.exceptions import UserError
from odoo.http import request
from odoo.tools import consteq

from odoo.addons.funeral_deceased.controllers.obituary import format_date_fr
from odoo.addons.funeral_portal.models.ofunero_family_access_request import (
    REQUEST_MESSAGE_MAX_LENGTH,
    french_of,
)
from odoo.addons.funeral_portal.models.ofunero_family_member import EMAIL_MAX_LENGTH, NAME_MAX_LENGTH
from odoo.addons.funeral_room.controllers.obituary import RoomBookingObituaryController

from .portal import FamilyPortal

# Hidden field that humans never see nor fill: a value means a bot.
HONEYPOT_FIELD = 'website_url'
# Keys are 43 characters: anything far from that is not looked up.
TOKEN_MIN_LENGTH = 32
TOKEN_MAX_LENGTH = 64
PRIVATE_HEADERS = {
    'Cache-Control': 'no-store',
    'Referrer-Policy': 'no-referrer',
    'X-Robots-Tag': 'noindex, nofollow',
}


class FamilyAccessRequestController(http.Controller):
    """The public page where a relative asks the family to be invited, reached
    by the QR code of a room's screen."""

    def _get_request_case(self, case_id, token):
        """Return the case of ``token`` (sudo-ed), or answer 404."""
        if not TOKEN_MIN_LENGTH <= len(token) <= TOKEN_MAX_LENGTH:
            raise NotFound()
        # sudo: the visitor is not signed in; the secret key of the case is
        # their right, compared here. Only the name of the deceased is shown.
        case = request.env['ofunero.funeral.case'].sudo().browse(case_id).exists()
        if (not case or not case.access_request_token or not consteq(case.access_request_token, token)
                or not case._can_receive_access_requests()):
            raise NotFound()
        return case

    def _render_request_page(self, case, values):
        partner = case.partner_id
        response = request.render('funeral_portal.family_access_request_page', {
            'of_deceased': french_of(case.deceased_name),
            'of_first_name': french_of(partner.first_name or case.deceased_name),
            'deceased_first_name': partner.first_name or case.deceased_name,
            'form_action': request.httprequest.path,
            'honeypot_field': HONEYPOT_FIELD,
            'name_max_length': NAME_MAX_LENGTH,
            'email_max_length': EMAIL_MAX_LENGTH,
            'message_max_length': REQUEST_MESSAGE_MAX_LENGTH,
            'relation_choices': request.env['ofunero.family.access.request']._fields['relation']
                ._description_selection(request.env),
            'answers': {},
            'error': '',
            'sent': False,
            # The key is in the address: no third-party code on this page.
            'funeral_private_page': True,
            **values,
        })
        response.headers.update(PRIVATE_HEADERS)
        return response

    @http.route('/defunt/<int:case_id>/demande-acces/<string:token>', type='http', auth='public',
                website=True, methods=['GET', 'POST'], sitemap=False)
    def family_access_request(self, case_id, token, envoye='', **post):
        case = self._get_request_case(case_id, token)
        if request.httprequest.method == 'GET':
            return self._render_request_page(case, {'sent': bool(envoye)})
        done_url = '%s?envoye=1' % request.httprequest.path
        if post.get(HONEYPOT_FIELD):
            # Pretend success so that the bot learns nothing.
            return request.redirect(done_url)
        answers = {
            name: (post.get(name) or '').strip()
            for name in ('first_name', 'last_name', 'email', 'relation', 'message')
        }
        try:
            with request.env.cr.savepoint():
                # sudo: the public user cannot create requests. Values are
                # checked by _parse_public_request, the state is "pending"
                # and only the family manager or the funeral home accepts it.
                request.env['ofunero.family.access.request'].sudo()._create_public_request(case, post)
        except UserError as error:
            return self._render_request_page(case, {'answers': answers, 'error': error.args[0]})
        return request.redirect(done_url)


class FamilyAccessRequestPortal(FamilyPortal):
    """The requests, for the family manager."""

    def _get_pending_access_requests(self, member):
        if member.portal_role != 'manager' or not member.id:
            return member.env['ofunero.family.access.request']
        # sudo: the family manager reads the requests of their own deceased.
        return member.env['ofunero.family.access.request'].sudo().search([
            ('case_id', '=', member.case_id.id), ('state', '=', 'pending'),
        ])

    def _prepare_family_values(self, member):
        values = super()._prepare_family_values(member)
        pending = self._get_pending_access_requests(member)
        if pending:
            values['todos'].append({
                'sequence': 12,
                'title': request.env._("Demandes pour ajouter des photos"),
                'text': request.env._(
                    "%s personne(s) demandent à être invitées pour ajouter leurs photos.", len(pending)),
                'url': '%s/demandes' % values['family_url'],
                'button': request.env._("Voir les demandes"),
            })
        return values

    @http.route('/my/defunt/<int:case_id>/demandes', type='http', auth='user', website=True, sitemap=False)
    def family_access_requests(self, case_id, **kwargs):
        member = self._get_family_member(case_id, manager=True)
        relation_labels = dict(member._fields['relation']._description_selection(request.env))
        obituary = RoomBookingObituaryController()
        values = self._prepare_family_screen_values(member, back_path='')
        values['access_requests'] = [{
            'id': access.id,
            'name': access.full_name,
            'email': access.email,
            'relation': relation_labels.get(access.relation, ''),
            'message': access.message or '',
            'date': format_date_fr(obituary._to_local(access.create_date)),
        } for access in self._get_pending_access_requests(member)]
        return self._render_screen('funeral_portal.portal_family_access_requests', values)

    @http.route('/my/defunt/<int:case_id>/demandes/<int:request_id>/accepter', type='http', auth='user',
                website=True, methods=['POST'], sitemap=False)
    def family_accept_access_request(self, case_id, request_id, **kwargs):
        member = self._get_family_member(case_id, manager=True)

        def change():
            if member._manager_accept_access_request(request_id):
                return 'success', request.env._(
                    "C'est accepté. Un courriel avec un lien pour ajouter des photos s'en vient pour cette personne.")
            return 'warning', request.env._(
                "C'est accepté, mais l'invitation ne peut pas être envoyée automatiquement. "
                "Le salon fera le suivi.")

        return self._apply_family_change(member, change, block='requests')

    @http.route('/my/defunt/<int:case_id>/demandes/<int:request_id>/refuser', type='http', auth='user',
                website=True, methods=['POST'], sitemap=False)
    def family_refuse_access_request(self, case_id, request_id, **kwargs):
        member = self._get_family_member(case_id, manager=True)

        def change():
            member._manager_refuse_access_request(request_id)
            return 'success', request.env._("C'est refusé. Cette personne ne reçoit aucun message.")

        return self._apply_family_change(member, change, block='requests')
