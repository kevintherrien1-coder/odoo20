from werkzeug.exceptions import NotFound

from odoo import fields, http
from odoo.exceptions import UserError
from odoo.fields import Domain
from odoo.http import request

from odoo.addons.funeral_deceased.controllers.obituary import format_date_fr, get_portrait_stream
from odoo.addons.funeral_portal.models.ofunero_family_edit import (
    CORRECTION_MAX_LENGTH,
    DATE_FIELDS,
    NAME_FIELDS,
    OLDEST_DATE,
    PLACE_FIELDS,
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
# Relation of the last relative added, proposed for the next one.
LAST_RELATION_KEY = 'funeral_portal_last_relation'
MESSAGES_LIMIT = 200


class FamilyPortal(CustomerPortal):

    def _prepare_portal_counter_values(self, counter):
        if counter == 'funeral_family_count':
            Member = request.env['ofunero.family.member']
            return Member._name, Member._get_portal_domain(request.env.user.partner_id), 'sudo'
        return super()._prepare_portal_counter_values(counter)

    # Access

    def _get_family_member(self, case_id, manager=False):
        """Return the visitor's membership (sudo-ed), or answer 404.

        Every route of a family space starts here.
        """
        Member = request.env['ofunero.family.member']
        member = Member._get_portal_member(request.env.user, case_id)
        if not member and request.httprequest.method == 'GET':
            member = Member._get_staff_preview_member(request.env.user, case_id)
        if not member or (manager and member.portal_role != 'manager'):
            raise NotFound()
        return member

    def _get_obituary_relative(self, manager, relative_id):
        relative = manager.search([
            ('id', '=', relative_id), ('case_id', '=', manager.case_id.id), ('in_obituary', '=', True),
        ])
        if not relative:
            raise NotFound()
        return relative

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
        # Private pages: no third-party code can read them.
        return {**self._prepare_portal_layout_values(), 'funeral_private_page': True}

    def _prepare_family_values(self, member):
        """Values of the family space; other modules add their blocks here."""
        deceased = member.case_id
        values = self._prepare_family_layout_values()
        values.update({
            'page_name': 'funeral_family',
            'is_staff_preview': not member.id,
            'family_url': '/my/defunt/%d' % deceased.id,
            'deceased': self._prepare_family_deceased_values(deceased),
            'is_manager': member.portal_role == 'manager',
            'events': self._get_family_events(deceased),
            'condolences': self._get_family_condolences(deceased),
            'funeral_home': self._get_funeral_home_values(),
            'obituary_groups': self._get_family_obituary_groups(member),
            'obituary_approval': self._get_obituary_approval_values(member),
            'notice': request.session.pop(NOTICE_KEY, None),
        })
        if values['is_manager']:
            Member = request.env['ofunero.family.member']
            roles = Member._fields['portal_role']._description_selection(request.env)
            values.update({
                'relatives': self._get_family_accesses(member),
                'relation_choices': Member._fields['relation']._description_selection(request.env),
                'role_choices': [(value, label) for value, label in roles if value in MANAGER_ROLES],
                'name_max_length': NAME_MAX_LENGTH,
                'email_max_length': EMAIL_MAX_LENGTH,
                'place_max_length': PLACE_MAX_LENGTH,
                'correction_max_length': CORRECTION_MAX_LENGTH,
                'oldest_date': OLDEST_DATE.isoformat(),
                'today': fields.Date.context_today(deceased).isoformat(),
                'deceased_form': self._prepare_person_form_values(deceased, NAME_FIELDS + DATE_FIELDS + PLACE_FIELDS),
                'is_deceased_locked': deceased.obituary_published,
                'obituary_relation_choices': Member._fields['relation']._description_selection(request.env),
                'last_relation': request.session.get(LAST_RELATION_KEY, ''),
                'relation_other_max_length': RELATION_OTHER_MAX_LENGTH,
                'companion_max_length': COMPANION_MAX_LENGTH,
            })
        return values

    def _prepare_person_form_values(self, partner, names):
        """Return the current values of a contact, as form inputs expect them."""
        return {
            name: (partner[name].isoformat() if name in DATE_FIELDS else partner[name]) if partner[name] else ''
            for name in names
        }

    def _prepare_family_deceased_values(self, deceased):
        published = deceased.obituary_published and deceased.is_deceased
        return {
            'name': deceased.deceased_name,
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

    def _get_family_condolences(self, deceased):
        # sudo: the moderated messages of the visitor's deceased, private ones
        # included; the author's email is never exported.
        messages = request.env['ofunero.condolence'].sudo().search([
            ('case_id', '=', deceased.id),
            ('state', '=', 'published'),
        ], order='date desc, id desc', limit=MESSAGES_LIMIT)
        relation_labels = dict(messages._fields['relation']._description_selection(request.env))
        obituary = RoomBookingObituaryController()
        return [{
            'author': (
                request.env._("Un proche") if message.visibility == 'anonymous'
                else message.author_name
            ),
            'relation': relation_labels[message.relation] if message.relation not in (False, 'other') else '',
            'date': format_date_fr(obituary._to_local(message.date)),
            'message': message.message,
            'is_private': message.visibility == 'family',
        } for message in messages]

    def _get_family_accesses(self, member):
        """Rows of the access block, for the family manager only."""
        relation_labels = dict(member._fields['relation']._description_selection(request.env))
        role_labels = dict(member._fields['portal_role']._description_selection(request.env))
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

    def _get_family_obituary_groups(self, member):
        """The relatives of the obituary, grouped by relation."""
        relatives = member.case_id._get_obituary_relatives()
        labels = dict(member._fields['relation']._description_selection(request.env))
        groups = []
        for relative in relatives:
            if not groups or groups[-1]['relation'] != relative.relation:
                groups.append({
                    'relation': relative.relation,
                    'label': labels[relative.relation],
                    'relatives': [],
                })
            groups[-1]['relatives'].append({
                'id': relative.id,
                'name': relative.display_name,
                'first_name': relative.first_name,
                'last_name': relative.last_name,
                'relation': relative.relation,
                'relation_other': relative.relation_other or '',
                'companion_name': relative.companion_name or '',
                'is_predeceased': relative.is_predeceased,
            })
        return groups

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

    # Pages

    @http.route('/my/defunts', type='http', auth='user', website=True, sitemap=False)
    def family_list(self, **kwargs):
        # sudo: limited to the memberships of the visitor's own contact.
        members = request.env['ofunero.family.member'].sudo().search(
            request.env['ofunero.family.member']._get_portal_domain(request.env.user.partner_id))
        if len(members) == 1:
            return request.redirect('/my/defunt/%d' % members.case_id.id)
        values = self._prepare_family_layout_values()
        values.update({
            'page_name': 'funeral_families',
            'families': [{
                'url': '/my/defunt/%d' % member.case_id.id,
                'name': member.case_id.deceased_name,
            } for member in members],
        })
        return request.render('funeral_portal.portal_family_list', values)

    @http.route('/my/defunt/<int:case_id>', type='http', auth='user', website=True, sitemap=False)
    def family_space(self, case_id, **kwargs):
        member = self._get_family_member(case_id)
        return request.render('funeral_portal.portal_family_space', self._prepare_family_values(member))

    @http.route('/my/defunt/<int:case_id>/photo', type='http', auth='user', sitemap=False)
    def family_photo(self, case_id, **kwargs):
        deceased = self._get_family_member(case_id).case_id
        if not deceased.image_1920:
            raise NotFound()
        return get_portrait_stream(deceased.partner_id, 'image_512').get_response()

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

    # Family manager

    def _apply_family_change(self, member, change, block='family'):
        """Run ``change`` entirely or not at all, then tell the manager how it
        went, in the block it was asked from.
        """
        try:
            with request.env.cr.savepoint():
                level, message = change()
        except UserError as error:
            level, message = 'danger', error.args[0]
        request.session[NOTICE_KEY] = {'block': block, 'level': level, 'message': message}
        return request.redirect('/my/defunt/%d#o_funeral_portal_%s' % (member.case_id.id, block))

    def _saved_notice(self, changed):
        if changed:
            return 'success', request.env._("Les changements sont enregistrés.")
        return 'info', request.env._("Aucun changement à enregistrer.")

    @http.route('/my/defunt/<int:case_id>/renseignements', type='http', auth='user', website=True,
                methods=['POST'], sitemap=False)
    def family_update_deceased(self, case_id, **post):
        member = self._get_family_member(case_id, manager=True)

        def change():
            return self._saved_notice(member._manager_update_deceased(post))

        return self._apply_family_change(member, change, block='deceased')

    @http.route('/my/defunt/<int:case_id>/correction', type='http', auth='user', website=True,
                methods=['POST'], sitemap=False)
    def family_request_correction(self, case_id, correction='', **kwargs):
        member = self._get_family_member(case_id, manager=True)

        def change():
            member._manager_request_correction(correction)
            return 'success', request.env._("Votre demande est transmise au salon.")

        return self._apply_family_change(member, change, block='deceased')

    @http.route('/my/defunt/<int:case_id>/proches', type='http', auth='user', website=True,
                methods=['POST'], sitemap=False)
    def family_invite_relative(self, case_id, **post):
        member = self._get_family_member(case_id, manager=True)

        def change():
            if member._manager_invite_relative(post):
                return 'success', request.env._("L'invitation est en route.")
            return 'warning', request.env._(
                "L'invitation ne peut pas être envoyée automatiquement. Le salon fera le suivi.")

        return self._apply_family_change(member, change)

    @http.route('/my/defunt/<int:case_id>/proches/<int:member_id>/role', type='http', auth='user',
                website=True, methods=['POST'], sitemap=False)
    def family_set_role(self, case_id, member_id, portal_role='', **kwargs):
        member = self._get_family_member(case_id, manager=True)
        relative = self._get_managed_member(member, member_id)

        def change():
            member._manager_set_role(relative, portal_role)
            return 'success', request.env._("L'accès est à jour.")

        return self._apply_family_change(member, change)

    @http.route('/my/defunt/<int:case_id>/proches/<int:member_id>/invitation', type='http',
                auth='user', website=True, methods=['POST'], sitemap=False)
    def family_resend_invitation(self, case_id, member_id, **kwargs):
        member = self._get_family_member(case_id, manager=True)
        relative = self._get_managed_member(member, member_id)

        def change():
            member._manager_resend_invitation(relative)
            return 'success', request.env._("L'invitation est en route.")

        return self._apply_family_change(member, change)

    # Relatives of the obituary

    @http.route('/my/defunt/<int:case_id>/avis/proches', type='http', auth='user', website=True,
                methods=['POST'], sitemap=False)
    def family_add_obituary_relative(self, case_id, **post):
        member = self._get_family_member(case_id, manager=True)

        def change():
            relative = member._manager_add_obituary_relative(post)
            request.session[LAST_RELATION_KEY] = relative.relation
            return 'success', request.env._("%s est dans la liste.", relative.display_name)

        return self._apply_family_change(member, change, block='obituary')

    @http.route('/my/defunt/<int:case_id>/avis/proches/<int:relative_id>', type='http', auth='user',
                website=True, methods=['POST'], sitemap=False)
    def family_update_obituary_relative(self, case_id, relative_id, **post):
        member = self._get_family_member(case_id, manager=True)
        relative = self._get_obituary_relative(member, relative_id)

        def change():
            return self._saved_notice(member._manager_update_obituary_relative(relative, post))

        return self._apply_family_change(member, change, block='obituary')

    @http.route('/my/defunt/<int:case_id>/avis/proches/<int:relative_id>/retrait', type='http',
                auth='user', website=True, methods=['POST'], sitemap=False)
    def family_remove_obituary_relative(self, case_id, relative_id, **kwargs):
        member = self._get_family_member(case_id, manager=True)
        relative = self._get_obituary_relative(member, relative_id)

        def change():
            member._manager_remove_obituary_relative(relative)
            return 'success', request.env._("Le proche est retiré de la liste.")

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

    # Approval of the obituary

    @http.route('/my/defunt/<int:case_id>/avis/approbation', type='http', auth='user', website=True,
                methods=['POST'], sitemap=False)
    def family_approve_obituary(self, case_id, **kwargs):
        member = self._get_family_member(case_id, manager=True)

        def change():
            member._manager_approve_obituary()
            return 'success', request.env._("Merci, l'avis est publié et le salon est avisé.")

        return self._apply_family_change(member, change, block='approval')

    @http.route('/my/defunt/<int:case_id>/avis/changements', type='http', auth='user', website=True,
                methods=['POST'], sitemap=False)
    def family_request_obituary_changes(self, case_id, note='', **kwargs):
        member = self._get_family_member(case_id, manager=True)

        def change():
            member._manager_request_obituary_changes(note)
            return 'success', request.env._("Votre demande est transmise au salon.")

        return self._apply_family_change(member, change, block='approval')
