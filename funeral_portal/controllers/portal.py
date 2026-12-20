from urllib.parse import quote

from werkzeug.exceptions import NotFound

from odoo import fields, http
from odoo.exceptions import UserError
from odoo.fields import Domain
from odoo.http import request

from odoo.addons.funeral_deceased.controllers.obituary import format_date_fr, get_portrait_stream
from odoo.addons.funeral_portal.models.ofunero_family_edit import (
    CORRECTION_MAX_LENGTH,
    DATE_FIELDS,
    LOCKED_DECEASED_FIELDS,
    OLDEST_DATE,
    PLACE_MAX_LENGTH,
)
from odoo.addons.funeral_portal.models.ofunero_family_member import (
    EMAIL_MAX_LENGTH,
    MANAGER_ROLES,
    NAME_MAX_LENGTH,
)
from odoo.addons.funeral_portal.models.ofunero_family_obituary import (
    APPROVAL_NOTE_MAX_LENGTH,
    COMPANION_MAX_LENGTH,
    RELATION_OTHER_MAX_LENGTH,
)
from odoo.addons.funeral_room.controllers.obituary import RoomBookingObituaryController
from odoo.addons.portal.controllers.portal import CustomerPortal

NOTICE_KEY = 'funeral_portal_notice'
# The relation of the last relative added to the obituary, proposed again.
LAST_RELATION_KEY = 'funeral_portal_last_relation'
MESSAGES_LIMIT = 200
# Screen where the outcome of a change is told, by block of the notice.
BLOCK_PATHS = {
    'approval': '/avis',
    'family': '/personnes',
    'deceased': '/verifier',
    'digest': '/autres',
    'obituary': '/avis/proches',
    'messages': '/messages',
    'requests': '/demandes',
}
# The questions of the invitation, one screen each.
INVITE_STEPS = 3
# The details of the deceased, one screen each.
DECEASED_STEP_FIELDS = (
    ('first_name', 'last_name', 'birth_name'),
    ('birth_date', 'birth_place'),
    ('death_date', 'death_place'),
)


class FamilyPortal(CustomerPortal):

    def _prepare_portal_counter_values(self, counter):
        if counter == 'funeral_family_count':
            Member = request.env['ofunero.family.member']
            return Member._name, Member._get_portal_domain(request.env.user.partner_id), 'sudo'
        return super()._prepare_portal_counter_values(counter)

    # Portal home

    @http.route()
    def home(self, **kw):
        # A relative only has the family space: the portal home and its
        # invoices or orders would only confuse them.
        user = request.env.user
        if not user._is_internal() and not self._keeps_portal_home():
            Member = request.env['ofunero.family.member']
            # sudo: a count limited to the memberships of the user's own contact.
            if Member.sudo().search_count(Member._get_portal_domain(user.partner_id), limit=1):
                return request.redirect('/my/defunts')
        return super().home(**kw)

    def _keeps_portal_home(self):
        """Whether the visitor also has documents of their own, as a buyer does."""
        partner = request.env.user.partner_id.commercial_partner_id
        # sudo: only tells whether the visitor's own contact has any.
        return bool(
            request.env['sale.order'].sudo().search_count(
                [('partner_id', 'child_of', partner.id), ('state', '!=', 'cancel')], limit=1)
            or request.env['account.move'].sudo().search_count(
                [('partner_id', 'child_of', partner.id), ('state', '=', 'posted'),
                 ('move_type', 'in', ('out_invoice', 'out_refund'))], limit=1))

    # Access

    def _get_family_member(self, case_id, manager=False, photos=False):
        """Return the visitor's membership (sudo-ed), or answer 404.

        Every route of a family space starts here. A relative invited for the
        photos only is refused unless the route says ``photos``.
        """
        Member = request.env['ofunero.family.member']
        member = Member._get_portal_member(request.env.user, case_id)
        if not member and request.httprequest.method == 'GET':
            member = Member._get_staff_preview_member(request.env.user, case_id)
        if not member or (manager and member.portal_role != 'manager'):
            raise NotFound()
        if member.portal_role == 'photos' and not photos:
            raise NotFound()
        return member

    def _get_family_memberships(self):
        """Return the visitor's memberships (sudo-ed), one per family space,
        the most recent deceased first."""
        Member = request.env['ofunero.family.member']
        # sudo: limited to the memberships of the visitor's own contact.
        members = Member.sudo().search(Member._get_portal_domain(request.env.user.partner_id))
        return members.sorted(lambda member: (member.case_id.create_date, member.case_id.id), reverse=True)

    def _get_managed_member(self, manager, member_id):
        relative = manager.search([('id', '=', member_id), ('case_id', '=', manager.case_id.id)])
        if not relative:
            raise NotFound()
        return relative

    def _get_booking_domain(self, deceased):
        # The family sees the gatherings announced on the obituary.
        return Domain([
            ('case_id', '=', deceased.id),
            ('show_on_obituary', '=', True),
            ('state', '=', 'confirmed'),
        ])

    # Values. Only plain values are given to the templates.

    def _prepare_family_layout_values(self):
        """Layout values of every page of a family space."""
        # Private pages: no third-party code can read them. The family space
        # draws its own way back: no breadcrumbs.
        return {
            **self._prepare_portal_layout_values(),
            'funeral_private_page': True,
            'no_breadcrumbs': True,
        }

    def _prepare_family_screen_values(self, member, back_path=None):
        """Values of every screen of a family space.

        ``back_path`` is where "Retour" leads, from the family space; None on
        the home screen.
        """
        deceased = member.case_id
        family_url = '/my/defunt/%d' % deceased.id
        # For the photos only, the home of the family space is the photos.
        if back_path == '' and member.portal_role == 'photos':
            back_path = None
        values = self._prepare_family_layout_values()
        values.update({
            'page_name': 'funeral_family',
            'is_staff_preview': not member.id,
            'family_url': family_url,
            'back_url': None if back_path is None else family_url + back_path,
            'deceased': self._prepare_family_deceased_values(deceased),
            'is_manager': member.portal_role == 'manager',
            'funeral_home': self._get_funeral_home_values(),
            'notice': request.session.pop(NOTICE_KEY, None),
            # From the home screen, the way to the other deceased of the visitor.
            'choose_url': '/my/defunts' if back_path is None and member.id and len(
                self._get_family_memberships()) > 1 else None,
        })
        return values

    def _prepare_family_values(self, member):
        """Values of the home screen; other modules add their buttons and the
        things waiting for the family (``todos``) here.
        """
        deceased = member.case_id
        values = self._prepare_family_screen_values(member)
        values.update({
            'greeting_name': '' if not member.id else (member.first_name or member.partner_id.name or ''),
            'events': self._get_family_events(deceased),
            'condolence_count': self._get_condolence_count(deceased),
            'obituary_approval': self._get_obituary_approval_values(member),
            'todos': [],
        })
        approval = values['obituary_approval']
        if approval and approval['is_open']:
            values['todos'].append({
                'sequence': 10,
                'title': request.env._("L'avis de décès"),
                'text': request.env._(
                    "Le salon a préparé l'avis de décès. Il faut votre accord avant de le publier."),
                'url': '%s/avis' % values['family_url'],
                'button': request.env._("Relire l'avis de décès"),
            })
        return values

    def _prepare_family_deceased_values(self, deceased):
        published = deceased.obituary_published and deceased.is_deceased
        years = ' – '.join(str(day.year) for day in (deceased.birth_date, deceased.death_date) if day)
        name = deceased.deceased_name or ''
        return {
            'name': name,
            'initials': ''.join(part[:1] for part in name.split()[:2]).upper(),
            'years': years if deceased.birth_date else '',
            'is_deceased': deceased.is_deceased,
            'birth_name': deceased.birth_name or '',
            'birth_date': format_date_fr(deceased.birth_date),
            'death_date': format_date_fr(deceased.death_date),
            'birth_place': deceased.birth_place or '',
            'death_place': deceased.death_place or '',
            'photo_url': '/my/defunt/%d/photo' % deceased.id if deceased.image_1920 else '',
            'obituary_url': deceased.get_obituary_url() if published else '',
        }

    def _get_family_events(self, deceased):
        now = fields.Datetime.now()
        upcoming = Domain('date_end', '>=', now) | (
            Domain('date_end', '=', False) & Domain('date_start', '>=', now))
        # sudo: limited to the announced bookings of the visitor's deceased.
        bookings = request.env['ofunero.room.booking'].sudo().search(
            self._get_booking_domain(deceased) & upcoming, order='date_start asc, id asc')
        gatherings = RoomBookingObituaryController()
        return [{
            **gatherings._prepare_obituary_booking_values(booking),
            'calendar_url': '/my/defunt/%d/rassemblement/%d.ics' % (deceased.id, booking.id),
        } for booking in bookings]

    def _get_condolence_domain(self, deceased):
        return [('case_id', '=', deceased.id), ('state', '=', 'published')]

    def _get_condolence_count(self, deceased):
        # sudo: a count of the moderated messages of the visitor's deceased.
        return request.env['ofunero.condolence'].sudo().search_count(self._get_condolence_domain(deceased))

    def _get_family_condolences(self, deceased, is_manager=False):
        # sudo: the moderated messages of the visitor's deceased, private ones
        # included; the author's email is exported to the family manager only,
        # so that the family can answer (the public form says so).
        messages = request.env['ofunero.condolence'].sudo().search(
            self._get_condolence_domain(deceased), order='date desc, id desc', limit=MESSAGES_LIMIT)
        relation_labels = dict(messages._fields['relation']._description_selection(request.env))
        obituary = RoomBookingObituaryController()
        condolences = []
        for message in messages:
            values = {
                'id': message.id,
                'author': (
                    request.env._("Un proche") if message.visibility == 'anonymous'
                    else message.author_name
                ),
                'relation': relation_labels[message.relation] if message.relation not in (False, 'other') else '',
                'date': format_date_fr(obituary._to_local(message.date)),
                'message': message.message,
                'is_private': message.visibility == 'family',
                'is_hidden': message.visibility != 'family' and message.obituary_hidden,
            }
            if is_manager:
                values.update({
                    'author_email': message.author_email or '',
                    'reply_url': self._get_condolence_reply_url(message),
                    'can_hide': message.visibility != 'family',
                })
            condolences.append(values)
        return condolences

    def _get_condolence_reply_url(self, message):
        """A mailto link that opens the family's own mail, ready to answer."""
        if not message.author_email:
            return ''
        subject = request.env._("Merci pour votre message pour %s", message.case_id.deceased_name)
        return 'mailto:%s?subject=%s' % (quote(message.author_email, safe='@'), quote(subject))

    def _get_role_labels(self):
        """The roles, in the words of the family space."""
        return {
            'manager': request.env._("Tout faire (responsable)"),
            'contributor': request.env._("Aider : voir et ajouter des photos"),
            'reader': request.env._("Regarder seulement"),
            'photos': request.env._("Photos seulement"),
            'none': request.env._("Aucun accès"),
        }

    def _get_role_choices(self, with_none=True):
        """The roles the family manager may give, with a short explanation."""
        labels = self._get_role_labels()
        explanations = {
            'reader': request.env._("Lire les messages, voir les photos et les heures."),
            'contributor': request.env._("Comme « Regarder », et ajouter des photos à l'album."),
            'photos': request.env._("Voir l'album et ajouter ses photos, rien d'autre."),
            'none': request.env._("Cette personne ne voit plus l'espace famille."),
        }
        return [{
            'value': role, 'label': labels[role], 'explanation': explanations[role],
        } for role in ('reader', 'contributor', 'photos', 'none') if role in MANAGER_ROLES and (with_none or role != 'none')]

    def _get_family_accesses(self, member):
        """Rows of the people invited, for the family manager only."""
        relation_labels = dict(member._fields['relation']._description_selection(request.env))
        role_labels = self._get_role_labels()
        obituary = RoomBookingObituaryController()
        accesses = []
        # Relatives only named in the obituary have no access to manage.
        relatives = member.case_id.family_member_ids.filtered(
            lambda relative: relative.partner_id or relative.portal_role != 'none')
        for relative in relatives:
            partner = relative.partner_id
            is_dead = bool(relative.is_predeceased or partner.is_deceased)
            accesses.append({
                'id': relative.id,
                'name': relative.display_name,
                'relation': relation_labels[relative.relation],
                'is_self': relative == member,
                'is_dead': is_dead,
                'email': partner.email or relative.email or '',
                'role': relative.portal_role,
                'role_label': role_labels[relative.portal_role],
                'invited_on': format_date_fr(obituary._to_local(relative.invitation_date)),
                'is_access_editable': (
                    relative != member and relative.portal_role != 'manager' and not is_dead),
            })
        return accesses

    def _get_obituary_approval_values(self, member):
        """The obituary to approve, for the family manager, once the funeral home asked."""
        case = member.case_id
        if member.portal_role != 'manager' or case.obituary_approval_state == 'none' or not case.has_obituary:
            return {}
        states = dict(case._fields['obituary_approval_state']._description_selection(request.env))
        return {
            'state': case.obituary_approval_state,
            'state_label': states[case.obituary_approval_state],
            'heading': case.heading_label or request.env._("En souvenir de"),
            'name': case.partner_id._get_obituary_name(),
            # Sanitized by the field.
            'html': case.obituary_html,
            'note': case.obituary_approval_note or '',
            'is_open': case.obituary_approval_state in ('requested', 'changes'),
            'note_max_length': APPROVAL_NOTE_MAX_LENGTH,
        }

    def _get_funeral_home_values(self):
        # sudo: the public contact details of the website's company.
        company = request.env.website.sudo().company_id
        return {
            'name': company.name,
            'phone': company.phone or '',
            'email': company.email or '',
            'address': ', '.join(filter(None, [
                company.street, company.street2, company.city, company.state_id.code, company.zip,
            ])),
        }

    def _render_screen(self, template, values):
        return request.render(template, values)

    # Pages

    @http.route('/my/defunts', type='http', auth='user', website=True, sitemap=False)
    def family_list(self, **kwargs):
        """The choice of the deceased, for a relative of several families."""
        members = self._get_family_memberships()
        if len(members) == 1:
            return request.redirect('/my/defunt/%d' % members.case_id.id)
        values = self._prepare_family_layout_values()
        values.update({
            'page_name': 'funeral_families',
            'families': [{
                **self._prepare_family_deceased_values(member.case_id),
                'url': '/my/defunt/%d' % member.case_id.id,
            } for member in members],
        })
        return request.render('funeral_portal.portal_family_list', values)

    @http.route('/my/defunt/<int:case_id>', type='http', auth='user', website=True, sitemap=False)
    def family_space(self, case_id, **kwargs):
        member = self._get_family_member(case_id, photos=True)
        if member.portal_role == 'photos':
            return request.redirect('/my/defunt/%d/photos' % case_id)
        values = self._prepare_family_values(member)
        values['todos'].sort(key=lambda todo: todo['sequence'])
        return self._render_screen('funeral_portal.portal_family_space', values)

    @http.route('/my/defunt/<int:case_id>/photo', type='http', auth='user', sitemap=False)
    def family_photo(self, case_id, **kwargs):
        deceased = self._get_family_member(case_id, photos=True).case_id
        if not deceased.image_1920:
            raise NotFound()
        return get_portrait_stream(deceased.partner_id, 'image_512').get_response()

    @http.route('/my/defunt/<int:case_id>/messages', type='http', auth='user', website=True, sitemap=False)
    def family_messages(self, case_id, n='1', tous='', **kwargs):
        """The messages of sympathy, one per screen; all on one page on request."""
        member = self._get_family_member(case_id)
        values = self._prepare_family_screen_values(member, back_path='')
        condolences = self._get_family_condolences(
            member.case_id, is_manager=values['is_manager'] and not values['is_staff_preview'])
        index = int(n) - 1 if n.isdecimal() else 0
        index = max(0, min(index, len(condolences) - 1))
        values.update({
            'condolences': condolences,
            'show_all': bool(tous),
            'index': index + 1,
            'condolence': condolences[index] if condolences else None,
        })
        return self._render_screen('funeral_portal.portal_family_messages', values)

    @http.route('/my/defunt/<int:case_id>/messages/<int:condolence_id>/avis', type='http',
                auth='user', website=True, methods=['POST'], sitemap=False)
    def family_hide_condolence(self, case_id, condolence_id, masquer='', n='', tous='', **kwargs):
        """The family manager hides a message from the public obituary, or shows it again."""
        member = self._get_family_member(case_id, manager=True)
        # sudo: searched among the messages of the manager's own deceased.
        condolence = request.env['ofunero.condolence'].sudo().search([
            ('id', '=', condolence_id), ('case_id', '=', member.case_id.id),
        ] + self._get_condolence_domain(member.case_id))
        if not condolence:
            raise NotFound()
        hidden = bool(masquer)

        def change():
            member._manager_set_condolence_hidden(condolence, hidden)
            if hidden:
                return 'success', request.env._(
                    "Le message n'est plus sur l'avis de décès. Vous le voyez encore ici.")
            return 'success', request.env._("Le message est de retour sur l'avis de décès.")

        self._apply_family_change(member, change, block='messages')
        # Back on the same message.
        query = '?tous=1' if tous else ('?n=%s' % n if n.isdecimal() else '')
        return request.redirect('/my/defunt/%d/messages%s' % (member.case_id.id, query))

    @http.route('/my/defunt/<int:case_id>/quand', type='http', auth='user', website=True, sitemap=False)
    def family_events(self, case_id, **kwargs):
        member = self._get_family_member(case_id)
        values = self._prepare_family_screen_values(member, back_path='')
        values['events'] = self._get_family_events(member.case_id)
        return self._render_screen('funeral_portal.portal_family_events', values)

    @http.route('/my/defunt/<int:case_id>/aide', type='http', auth='user', website=True, sitemap=False)
    def family_help(self, case_id, **kwargs):
        member = self._get_family_member(case_id, photos=True)
        values = self._prepare_family_screen_values(member, back_path='')
        return self._render_screen('funeral_portal.portal_family_help', values)

    @http.route('/my/defunt/<int:case_id>/autres', type='http', auth='user', website=True, sitemap=False)
    def family_more(self, case_id, **kwargs):
        """Everything that is not on the home screen; other modules add their lines."""
        member = self._get_family_member(case_id)
        values = self._prepare_family_values(member)
        values['back_url'] = values['family_url']
        return self._render_screen('funeral_portal.portal_family_more', values)

    @http.route('/my/defunt/<int:case_id>/merci', type='http', auth='user', website=True, sitemap=False)
    def family_done(self, case_id, **kwargs):
        """Tells how the last change went, then leads back home."""
        member = self._get_family_member(case_id, photos=True)
        values = self._prepare_family_screen_values(member)
        if not values['notice']:
            return request.redirect(values['family_url'])
        return self._render_screen('funeral_portal.portal_family_done', values)

    @http.route('/my/defunt/<int:case_id>/rassemblement/<int:booking_id>.ics', type='http',
                auth='user', website=True, sitemap=False)
    def family_event_calendar(self, case_id, booking_id, **kwargs):
        deceased = self._get_family_member(case_id).case_id
        # sudo: limited to the announced bookings of the visitor's deceased.
        booking = request.env['ofunero.room.booking'].sudo().search(
            self._get_booking_domain(deceased) & Domain('id', '=', booking_id))
        if not booking:
            raise NotFound()
        content = self._get_calendar_content(booking)
        return request.make_response(content, headers=[
            ('Content-Type', 'text/calendar; charset=utf-8'),
            ('Content-Disposition', 'attachment; filename="rassemblement-%d.ics"' % booking.id),
        ])

    def _get_calendar_content(self, booking):
        def escape_text(value):
            for character in ('\\', ';', ','):
                value = value.replace(character, '\\' + character)
            return ' '.join(value.split())

        def utc(value):
            return value.strftime('%Y%m%dT%H%M%SZ')

        card = RoomBookingObituaryController()._prepare_obituary_booking_values(booking)
        lines = [
            'BEGIN:VCALENDAR',
            'VERSION:2.0',
            'PRODID:-//Ofunero//Family portal//FR',
            'BEGIN:VEVENT',
            'UID:ofunero-booking-%d@%s' % (booking.id, request.httprequest.host),
            'DTSTAMP:%s' % utc(fields.Datetime.now()),
            'DTSTART:%s' % utc(booking.date_start),
            'DTEND:%s' % utc(booking.date_end) if booking.date_end else '',
            'SUMMARY:%s' % escape_text('%s - %s' % (card['title'], booking.case_id.deceased_name)),
            'LOCATION:%s' % escape_text(', '.join(filter(None, [card['location'], card['room'], card['address']]))),
            'END:VEVENT',
            'END:VCALENDAR',
        ]
        return '\r\n'.join(filter(None, lines)) + '\r\n'

    # The deceased: read by everyone, corrected by the funeral home on request

    @http.route('/my/defunt/<int:case_id>/verifier', type='http', auth='user', website=True, sitemap=False)
    def family_check_deceased(self, case_id, etape='', **kwargs):
        member = self._get_family_member(case_id)
        values = self._prepare_family_screen_values(member, back_path='/autres')
        is_error = etape == 'erreur' and values['is_manager'] and not values['is_staff_preview']
        if is_error:
            values['back_url'] = '%s/verifier' % values['family_url']
        values.update({
            'step': 'error' if is_error else 'check',
            'correction_max_length': CORRECTION_MAX_LENGTH,
        })
        return self._render_screen('funeral_portal.portal_family_check', values)

    # Details of the deceased, by the family manager

    def _get_deceased_steps(self, deceased, post=None):
        """The screens of the details of the deceased, with their fields.

        ``post`` holds what was typed on a screen that could not be saved.
        """
        labels = {
            'first_name': request.env._("Prénom"),
            'last_name': request.env._("Nom de famille"),
            'birth_name': request.env._("Nom à la naissance, s'il était différent"),
            'birth_date': request.env._("Date de naissance"),
            'birth_place': request.env._("Lieu de naissance (ville)"),
            'death_date': request.env._("Date du décès"),
            'death_place': request.env._("Lieu du décès (hôpital, résidence, domicile…)"),
        }
        questions = (
            request.env._("Quel est son nom ?"),
            request.env._("Sa naissance : quand et où ?"),
            request.env._("Son décès : quand et où ?"),
        )
        # Names and dates are those of the published obituary: the funeral
        # home changes them.
        locked = LOCKED_DECEASED_FIELDS if deceased.obituary_published else ()
        steps = []
        for question, names in zip(questions, DECEASED_STEP_FIELDS):
            if 'death_date' in names and not deceased.is_deceased:
                continue
            fields_values = []
            for name in names:
                value = deceased[name]
                if name in DATE_FIELDS:
                    display = format_date_fr(value)
                    value = value.isoformat() if value else ''
                else:
                    display = value or ''
                    value = value or ''
                if post is not None and name in post and name not in locked:
                    value = post[name]
                fields_values.append({
                    'name': name,
                    'label': labels[name],
                    'kind': 'date' if name in DATE_FIELDS else 'text',
                    'value': value,
                    'display': display,
                    'locked': name in locked,
                })
            steps.append({'question': question, 'fields': fields_values})
        return steps

    @http.route('/my/defunt/<int:case_id>/renseignements', type='http', auth='user', website=True,
                methods=['GET', 'POST'], sitemap=False)
    def family_edit_deceased(self, case_id, etape='1', **post):
        """Correct the details of the deceased, one screen at a time; each
        screen is saved when the manager goes on.
        """
        member = self._get_family_member(case_id, manager=True)
        deceased = member.case_id
        url = '/my/defunt/%d/renseignements' % case_id
        steps = self._get_deceased_steps(deceased)
        step = max(1, min(int(etape) if etape.isdecimal() else 1, len(steps)))
        error = ''
        if request.httprequest.method == 'POST':
            if post.get('back'):
                return request.redirect('%s?etape=%d' % (url, max(1, step - 1)))
            names = [field['name'] for field in steps[step - 1]['fields'] if not field['locked']]
            try:
                with request.env.cr.savepoint():
                    member._manager_update_deceased({name: post.get(name, '') for name in names})
            except UserError as user_error:
                error = user_error.args[0]
                steps = self._get_deceased_steps(deceased, post)
            else:
                if step < len(steps):
                    return request.redirect('%s?etape=%d' % (url, step + 1))
                request.session[NOTICE_KEY] = {
                    'block': 'deceased', 'level': 'success',
                    'message': request.env._("Les renseignements sont à jour. Merci."),
                }
                return request.redirect('/my/defunt/%d/merci' % case_id)
        values = self._prepare_family_screen_values(member, back_path='/verifier')
        values.update({
            'deceased_url': url,
            'steps': steps,
            'step': step,
            'step_count': len(steps),
            'question': steps[step - 1],
            'error': error,
            'is_published': deceased.obituary_published,
            'oldest_date': OLDEST_DATE.isoformat(),
            'today': fields.Date.context_today(deceased).isoformat(),
            'name_max_length': NAME_MAX_LENGTH,
            'place_max_length': PLACE_MAX_LENGTH,
        })
        return self._render_screen('funeral_portal.portal_family_deceased', values)

    # Relatives named in the obituary

    def _get_obituary_relative(self, manager, relative_id):
        relative = manager.search([
            ('id', '=', relative_id), ('case_id', '=', manager.case_id.id), ('in_obituary', '=', True),
        ])
        if not relative:
            raise NotFound()
        return relative

    def _prepare_obituary_relative_values(self, relative):
        details = []
        if relative.relation == 'other' and relative.relation_other:
            details.append(relative.relation_other)
        if relative.companion_name:
            details.append(request.env._("Conjoint ou conjointe : %s", relative.companion_name))
        if relative.is_predeceased:
            details.append(request.env._("Personne décédée"))
        return {
            'id': relative.id,
            'name': relative.display_name,
            'details': ' · '.join(details),
            'first_name': relative.first_name or '',
            'last_name': relative.last_name or '',
            'relation': relative.relation,
            'relation_other': relative.relation_other or '',
            'companion_name': relative.companion_name or '',
            'is_predeceased': relative.is_predeceased,
        }

    def _get_family_obituary_groups(self, member):
        """The relatives of the obituary, grouped by relation, in its order."""
        labels = dict(member._fields['relation']._description_selection(request.env))
        groups = []
        for relative in member.case_id._get_obituary_relatives():
            if not groups or groups[-1]['relation'] != relative.relation:
                groups.append({'relation': relative.relation, 'label': labels[relative.relation], 'relatives': []})
            groups[-1]['relatives'].append(self._prepare_obituary_relative_values(relative))
        return groups

    def _prepare_relative_form_values(self, member, back_path):
        values = self._prepare_family_screen_values(member, back_path=back_path)
        values.update({
            'relatives_url': '%s/avis/proches' % values['family_url'],
            'relation_choices': member._fields['relation']._description_selection(request.env),
            'name_max_length': NAME_MAX_LENGTH,
            'relation_other_max_length': RELATION_OTHER_MAX_LENGTH,
            'companion_max_length': COMPANION_MAX_LENGTH,
        })
        return values

    @http.route('/my/defunt/<int:case_id>/avis/proches', type='http', auth='user', website=True,
                methods=['GET', 'POST'], sitemap=False)
    def family_obituary_relatives(self, case_id, **post):
        """The relatives named in the obituary: everyone reads the list, the
        manager adds, corrects, orders and removes.
        """
        if request.httprequest.method == 'POST':
            member = self._get_family_member(case_id, manager=True)

            def change():
                relative = member._manager_add_obituary_relative(post)
                request.session[LAST_RELATION_KEY] = relative.relation
                return 'success', request.env._("%s est dans la liste.", relative.display_name)

            return self._apply_family_change(member, change, block='obituary')
        member = self._get_family_member(case_id)
        values = self._prepare_family_screen_values(member, back_path='/autres')
        values.update({
            'relatives_url': '%s/avis/proches' % values['family_url'],
            'groups': self._get_family_obituary_groups(member),
            'can_edit': values['is_manager'] and not values['is_staff_preview'],
        })
        return self._render_screen('funeral_portal.portal_family_relatives', values)

    @http.route('/my/defunt/<int:case_id>/avis/proches/ajouter', type='http', auth='user', website=True,
                methods=['GET', 'POST'], sitemap=False)
    def family_add_obituary_relative(self, case_id, **post):
        """Add a relative in two questions: who, then a few details."""
        member = self._get_family_member(case_id, manager=True)
        names = ('first_name', 'last_name', 'relation', 'relation_other', 'companion_name', 'is_predeceased')
        answers = {name: (post.get(name) or '').strip() for name in names}
        if request.httprequest.method != 'POST':
            answers['relation'] = request.session.get(LAST_RELATION_KEY, '')
        step = 2 if post.get('step') == '2' else 1
        error = ''
        if request.httprequest.method == 'POST':
            if post.get('back'):
                step = 1
            elif step == 1:
                if not answers['first_name'] or not answers['last_name'] or not answers['relation']:
                    error = request.env._("Indiquez le prénom, le nom et le lien avec la personne.")
                else:
                    step = 2
            else:
                try:
                    with request.env.cr.savepoint():
                        relative = member._manager_add_obituary_relative(answers)
                except UserError as user_error:
                    step, error = 1, user_error.args[0]
                else:
                    request.session[LAST_RELATION_KEY] = relative.relation
                    request.session[NOTICE_KEY] = {
                        'block': 'obituary', 'level': 'success',
                        'message': request.env._("%s est dans la liste.", relative.display_name),
                    }
                    return request.redirect('/my/defunt/%d/avis/proches' % case_id)
        values = self._prepare_relative_form_values(member, back_path='/avis/proches')
        values.update({'step': step, 'step_count': 2, 'answers': answers, 'error': error})
        return self._render_screen('funeral_portal.portal_family_relative_add', values)

    @http.route('/my/defunt/<int:case_id>/avis/proches/<int:relative_id>', type='http', auth='user',
                website=True, methods=['GET', 'POST'], sitemap=False)
    def family_edit_obituary_relative(self, case_id, relative_id, etape='', **post):
        member = self._get_family_member(case_id, manager=True)
        relative = self._get_obituary_relative(member, relative_id)
        answers = self._prepare_obituary_relative_values(relative)
        error = ''
        if request.httprequest.method == 'POST':
            try:
                with request.env.cr.savepoint():
                    changed = member._manager_update_obituary_relative(relative, post)
            except UserError as user_error:
                error = user_error.args[0]
                answers.update({name: post.get(name, '') for name in (
                    'first_name', 'last_name', 'relation', 'relation_other', 'companion_name')})
                answers['is_predeceased'] = bool(post.get('is_predeceased'))
            else:
                request.session[NOTICE_KEY] = {
                    'block': 'obituary',
                    'level': 'success' if changed else 'info',
                    'message': request.env._("Les changements sont enregistrés.") if changed
                    else request.env._("Aucun changement à enregistrer."),
                }
                return request.redirect('/my/defunt/%d/avis/proches' % case_id)
        same_relation = member.case_id._get_obituary_relatives().filtered(
            lambda other: other.relation == relative.relation)
        values = self._prepare_relative_form_values(member, back_path='/avis/proches')
        values.update({
            'step': 'remove' if etape == 'retirer' and not error else 'edit',
            'relative': answers,
            'error': error,
            'can_move_up': same_relation[:1] != relative,
            'can_move_down': same_relation[-1:] != relative,
        })
        return self._render_screen('funeral_portal.portal_family_relative_edit', values)

    @http.route('/my/defunt/<int:case_id>/avis/proches/<int:relative_id>/retrait', type='http',
                auth='user', website=True, methods=['POST'], sitemap=False)
    def family_remove_obituary_relative(self, case_id, relative_id, **kwargs):
        member = self._get_family_member(case_id, manager=True)
        relative = self._get_obituary_relative(member, relative_id)

        def change():
            name = relative.display_name
            member._manager_remove_obituary_relative(relative)
            return 'success', request.env._("%s n'est plus dans la liste.", name)

        return self._apply_family_change(member, change, block='obituary')

    @http.route('/my/defunt/<int:case_id>/avis/proches/<int:relative_id>/ordre', type='http',
                auth='user', website=True, methods=['POST'], sitemap=False)
    def family_move_obituary_relative(self, case_id, relative_id, direction='', **kwargs):
        member = self._get_family_member(case_id, manager=True)
        relative = self._get_obituary_relative(member, relative_id)

        def change():
            member._manager_move_obituary_relative(relative, direction)
            return 'success', request.env._("L'ordre est à jour.")

        return self._apply_family_change(member, change, block='obituary')

    # Family manager

    def _apply_family_change(self, member, change, block='family', done=False):
        """Run ``change`` entirely or not at all, then tell the manager how it
        went: on the screen of ``block``, or on the "C'est fait" screen when
        ``done`` and nothing went wrong.
        """
        try:
            with request.env.cr.savepoint():
                level, message = change()
        except UserError as error:
            level, message = 'danger', error.args[0]
        request.session[NOTICE_KEY] = {'block': block, 'level': level, 'message': message}
        family_url = '/my/defunt/%d' % member.case_id.id
        if done and level != 'danger':
            return request.redirect('%s/merci' % family_url)
        return request.redirect(family_url + BLOCK_PATHS.get(block, ''))

    @http.route('/my/defunt/<int:case_id>/correction', type='http', auth='user', website=True,
                methods=['POST'], sitemap=False)
    def family_request_correction(self, case_id, correction='', **kwargs):
        member = self._get_family_member(case_id, manager=True)

        def change():
            member._manager_request_correction(correction)
            return 'success', request.env._(
                "C'est envoyé au salon. On fait la correction et on vous avise.")

        return self._apply_family_change(member, change, block='deceased', done=True)

    def _invite_change(self, member, post):
        """The invitation of a relative, as a change for _apply_family_change."""
        def change():
            name = ' '.join(filter(None, [
                (post.get('first_name') or '').strip(), (post.get('last_name') or '').strip()]))
            if member._manager_invite_relative(post):
                return 'success', request.env._(
                    "L'invitation est partie pour %s. Un courriel avec un lien s'en vient.", name)
            return 'warning', request.env._(
                "L'invitation ne peut pas être envoyée automatiquement. Le salon fera le suivi.")
        return change

    @http.route('/my/defunt/<int:case_id>/proches', type='http', auth='user', website=True,
                methods=['POST'], sitemap=False)
    def family_invite_relative(self, case_id, **post):
        member = self._get_family_member(case_id, manager=True)
        return self._apply_family_change(member, self._invite_change(member, post), done=True)

    @http.route('/my/defunt/<int:case_id>/inviter', type='http', auth='user', website=True,
                methods=['GET', 'POST'], sitemap=False)
    def family_invite(self, case_id, **post):
        """Invite a relative in three questions, one screen each. What was
        answered travels with the next screen; nothing is saved before the end.
        """
        member = self._get_family_member(case_id, manager=True)
        answers = {
            name: (post.get(name) or '').strip()
            for name in ('first_name', 'last_name', 'relation', 'email', 'portal_role')
        }
        step = int(post['step']) if post.get('step', '').isdecimal() else 1
        error = ''
        if request.httprequest.method == 'POST':
            if post.get('back'):
                step = max(1, step - 1)
            elif step == 1:
                if not answers['first_name'] or not answers['last_name'] or not answers['relation']:
                    error = request.env._("Indiquez son prénom, son nom et son lien avec la personne.")
                else:
                    step = 2
            elif step == 2:
                if '@' not in answers['email']:
                    error = request.env._("Indiquez une adresse courriel, par exemple nom@exemple.com.")
                else:
                    step = 3
            else:
                if answers['portal_role'] not in ('reader', 'contributor', 'photos'):
                    error = request.env._("Choisissez ce que cette personne pourra faire.")
                else:
                    post = {**answers}
                    try:
                        with request.env.cr.savepoint():
                            level, message = self._invite_change(member, post)()
                    except UserError as user_error:
                        # Back to the first question, every answer kept.
                        step, error = 1, user_error.args[0]
                    else:
                        request.session[NOTICE_KEY] = {'block': 'family', 'level': level, 'message': message}
                        return request.redirect('/my/defunt/%d/merci' % case_id)
        values = self._prepare_family_screen_values(member, back_path='')
        Member = request.env['ofunero.family.member']
        values.update({
            'step': step,
            'step_count': INVITE_STEPS,
            'answers': answers,
            'error': error,
            'relation_choices': Member._fields['relation']._description_selection(request.env),
            'role_choices': self._get_role_choices(with_none=False),
            'name_max_length': NAME_MAX_LENGTH,
            'email_max_length': EMAIL_MAX_LENGTH,
        })
        return self._render_screen('funeral_portal.portal_family_invite', values)

    @http.route('/my/defunt/<int:case_id>/personnes', type='http', auth='user', website=True,
                sitemap=False)
    def family_people(self, case_id, **kwargs):
        member = self._get_family_member(case_id, manager=True)
        values = self._prepare_family_screen_values(member, back_path='/autres')
        values.update({
            'relatives': self._get_family_accesses(member),
            'role_choices': self._get_role_choices(),
        })
        return self._render_screen('funeral_portal.portal_family_people', values)

    @http.route('/my/defunt/<int:case_id>/proches/<int:member_id>/role', type='http', auth='user',
                website=True, methods=['POST'], sitemap=False)
    def family_set_role(self, case_id, member_id, portal_role='', **kwargs):
        member = self._get_family_member(case_id, manager=True)
        relative = self._get_managed_member(member, member_id)

        def change():
            member._manager_set_role(relative, portal_role)
            return 'success', request.env._("L'accès de %s est à jour.", relative.display_name)

        return self._apply_family_change(member, change)

    @http.route('/my/defunt/<int:case_id>/proches/<int:member_id>/invitation', type='http',
                auth='user', website=True, methods=['POST'], sitemap=False)
    def family_resend_invitation(self, case_id, member_id, **kwargs):
        member = self._get_family_member(case_id, manager=True)
        relative = self._get_managed_member(member, member_id)

        def change():
            member._manager_resend_invitation(relative)
            return 'success', request.env._("L'invitation est repartie pour %s.", relative.display_name)

        return self._apply_family_change(member, change)

    # Approval of the obituary

    @http.route('/my/defunt/<int:case_id>/avis', type='http', auth='user', website=True, sitemap=False)
    def family_obituary(self, case_id, etape='', **kwargs):
        """Read the obituary, then answer: is everything right? Publish it?"""
        member = self._get_family_member(case_id, manager=True)
        values = self._prepare_family_screen_values(member, back_path='')
        approval = self._get_obituary_approval_values(member)
        step = etape if approval.get('is_open') and etape in ('changer', 'confirmer') else 'lire'
        if step != 'lire':
            values['back_url'] = '%s/avis' % values['family_url']
        values.update({'obituary_approval': approval, 'step': step})
        return self._render_screen('funeral_portal.portal_family_obituary', values)

    @http.route('/my/defunt/<int:case_id>/avis/approbation', type='http', auth='user', website=True,
                methods=['POST'], sitemap=False)
    def family_approve_obituary(self, case_id, **kwargs):
        member = self._get_family_member(case_id, manager=True)

        def change():
            member._manager_approve_obituary()
            return 'success', request.env._(
                "Merci. L'avis est publié. Les gens peuvent maintenant le lire et vous écrire.")

        return self._apply_family_change(member, change, block='approval', done=True)

    @http.route('/my/defunt/<int:case_id>/avis/changements', type='http', auth='user', website=True,
                methods=['POST'], sitemap=False)
    def family_request_obituary_changes(self, case_id, note='', **kwargs):
        member = self._get_family_member(case_id, manager=True)

        def change():
            member._manager_request_obituary_changes(note)
            return 'success', request.env._(
                "C'est envoyé au salon. On fait la correction et on vous montre l'avis de nouveau.")

        return self._apply_family_change(member, change, block='approval', done=True)
