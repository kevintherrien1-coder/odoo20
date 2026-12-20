"""The screens, reached with their secret key and without signing in.

A key belongs to a room (its screen) or to a screen of another type. Every
answer is limited to what that screen shows at this moment: outside of it,
nothing about a deceased is served.
"""

import hashlib
from datetime import timedelta

import pytz
from werkzeug.exceptions import NotFound

from odoo import fields, http
from odoo.http import request

from odoo.addons.funeral_condolences.models.ofunero_condolence import (
    AUTHOR_NAME_MAX_LENGTH,
    EMAIL_MAX_LENGTH,
    MESSAGE_MAX_LENGTH,
)
from odoo.addons.funeral_deceased.controllers.obituary import (
    DEFAULT_TZ,
    MONTHS_FR,
    WEEKDAYS_FR,
    format_time_fr,
    get_portrait_stream,
)
from odoo.addons.funeral_portal.models.ofunero_family_access_request import french_of
from odoo.addons.funeral_screen.models.ofunero_screen import OWN_PAGE_TYPES

# Keys are 43 characters: anything far from that is not looked up.
TOKEN_MIN_LENGTH = 32
TOKEN_MAX_LENGTH = 64
MAX_MESSAGE_BYTES = 64 * 1024
# A busy evening brings more messages than the website: the touch screen has its
# own limit of messages waiting for moderation.
MAX_PENDING_PER_CASE = 300
PRIVATE_HEADERS = {
    'Cache-Control': 'no-store',
    'Referrer-Policy': 'no-referrer',
    'X-Robots-Tag': 'noindex, nofollow',
}


class RoomScreenController(http.Controller):

    def _find_screen_room(self, token):
        if not TOKEN_MIN_LENGTH <= len(token) <= TOKEN_MAX_LENGTH:
            raise NotFound()
        # sudo: the screen is not signed in; the secret key of the room is its
        # right, checked here by searching it.
        return request.env['ofunero.room'].sudo().search([('screen_token', '=', token)], limit=1)

    def _get_screen_room(self, token):
        """Return the room of ``token`` (sudo-ed), or answer 404."""
        room = self._find_screen_room(token)
        if not room:
            raise NotFound()
        return room

    def _get_screen(self, token):
        """Return the screen of ``token`` (sudo-ed), of any type but 'room', or
        answer 404."""
        if not TOKEN_MIN_LENGTH <= len(token) <= TOKEN_MAX_LENGTH:
            raise NotFound()
        # sudo: as above, with the secret key of the screen.
        screen = request.env['ofunero.screen'].sudo().search(
            [('token', '=', token), ('screen_type', 'in', OWN_PAGE_TYPES)], limit=1)
        if not screen:
            raise NotFound()
        return screen

    def _get_screen_company(self):
        # Only the pages have a current website: the other addresses (state,
        # images) know the one of their host.
        website = request.env.website \
            or request.env['website'].browse(request.env.context.get('host_id')) \
            or request.env.ref('base.default_website')
        # sudo: the public user cannot read the company.
        return website.sudo().company_id

    def _get_screen_tz(self):
        try:
            return pytz.timezone(self._get_screen_company().partner_id.tz or DEFAULT_TZ)
        except pytz.UnknownTimeZoneError:
            return pytz.timezone(DEFAULT_TZ)

    def _to_screen_time(self, value):
        return pytz.utc.localize(value).astimezone(self._get_screen_tz())

    def _get_screen_booking(self, room):
        return room._get_screen_booking(fields.Datetime.now())

    def _set_private_headers(self, response):
        response.headers.update(PRIVATE_HEADERS)
        return response

    @staticmethod
    def _get_version(record):
        """Number which changes with the image of ``record``, for its address."""
        # A record loaded by the installation may have no date.
        return int(record.write_date.timestamp()) if record.write_date else 0

    def _get_page_version(self):
        """Version of this module: a page opened with another one loads again."""
        # sudo: the screen is not signed in; only a version number.
        return request.env['ir.module.module'].sudo().search(
            [('name', '=', 'funeral_screen')], limit=1).latest_version or ''

    def _prepare_welcome(self, token):
        """What a screen shows when it has nothing else."""
        company = self._get_screen_company()
        base = '/ecran/%s/accueil' % token
        unique = self._get_version(company)
        has_logo = company.screen_welcome_logo and company.logo
        return {
            'logo_url': '%s/logo?unique=%d' % (base, unique) if has_logo else '',
            'image_url': '%s/image?unique=%d' % (base, unique) if company.screen_welcome_image else '',
            'message': company.screen_welcome_message or '',
        }

    def _format_day(self, date, today):
        if date == today:
            return request.env._("Aujourd'hui")
        if date == today + timedelta(days=1):
            return request.env._("Demain")
        day = '1er' if date.day == 1 else date.day
        return '%s %s %s' % (WEEKDAYS_FR[date.weekday()].capitalize(), day, MONTHS_FR[date.month - 1])

    def _prepare_event(self, booking):
        """Plain values of one service; never its subject nor its notes."""
        labels = dict(booking._fields['event_type']._description_selection(request.env))
        start = self._to_screen_time(booking.date_start)
        hours = format_time_fr(start)
        if booking.date_end:
            hours = '%s à %s' % (hours, format_time_fr(self._to_screen_time(booking.date_end)))
        today = self._to_screen_time(fields.Datetime.now()).date()
        return {
            'label': labels.get(booking.event_type, ''),
            'day': self._format_day(start.date(), today),
            'hours': hours,
            'place': booking.room_id.name or booking.location_id.name or '',
        }

    def _prepare_person(self, token, case):
        """Plain values naming the deceased of ``case`` (sudo-ed)."""
        years = [str(date.year) for date in (case.birth_date, case.death_date) if date]
        return {
            'id': case.id,
            'name': case.partner_id._get_obituary_name(),
            'years': ' - '.join(years),
            'portrait_url': '/ecran/%s/portrait/%d?unique=%d' % (
                token, case.id, self._get_version(case.partner_id)) if case.image_1920 else '',
        }

    def _get_promo_images(self, token):
        """The promotional images the screen of ``token`` may show now: always
        at the reception, only while the room is free for a room or its door."""
        room = self._find_screen_room(token)
        if room:
            screens = room.env['ofunero.screen'].search([('room_id', '=', room.id), ('screen_type', '=', 'room')])
        else:
            screens = self._get_screen(token)
            room = screens.room_id
        Image = screens.env['ofunero.screen.image']
        now = fields.Datetime.now()
        if screens.filtered(lambda screen: screen.screen_type in ('upcoming', 'kiosk')):
            return Image
        if screens[:1].screen_type != 'promo' and not (room and room._shows_promo_images(now)):
            return Image
        return Image._search_shown(screens, self._to_screen_time(now).date())

    def _prepare_slides(self, token):
        return [{
            'url': '/ecran/%s/promo/%d?unique=%d' % (token, image.id, self._get_version(image)),
            'duration': image.duration,
        } for image in self._get_promo_images(token)]

    def _prepare_promo_state(self, token, screen):
        return {'slides': self._prepare_slides(token)}

    def _prepare_upcoming_state(self, token, screen):
        now = fields.Datetime.now()
        bookings = screen._get_upcoming_bookings(now, self._get_screen_tz())
        local = self._to_screen_time(now)
        return {
            'today': '%s %s %s' % (WEEKDAYS_FR[local.weekday()].capitalize(), local.day, MONTHS_FR[local.month - 1]),
            'people': [{
                **self._prepare_person(token, case),
                'events': [self._prepare_event(booking) for booking in case_bookings],
            } for case, case_bookings in bookings.grouped('case_id').items()],
        }

    def _prepare_door_state(self, token, screen):
        booking = screen._get_door_booking(fields.Datetime.now())
        if not booking:
            return {'idle_slides': self._prepare_slides(token)}
        ends = booking.date_end + timedelta(minutes=booking.room_id.screen_after_minutes)
        return {'session': {
            **self._prepare_person(token, booking.case_id),
            'heading': booking.case_id.heading_label or request.env._("En souvenir de"),
            'event': self._prepare_event(booking),
            'ends_at': ends.isoformat() + 'Z',
        }}

    def _prepare_kiosk_state(self, token, screen):
        cases = screen._get_kiosk_bookings(fields.Datetime.now(), self._get_screen_tz()).case_id
        return {'people': [self._prepare_person(token, case) for case in cases]}

    def _get_shown_cases(self, token):
        """The cases whose portrait the screen of ``token`` may load now."""
        room = self._find_screen_room(token)
        if room:
            return self._get_screen_booking(room).case_id
        screen = self._get_screen(token)
        now = fields.Datetime.now()
        if screen.screen_type == 'door':
            return screen._get_door_booking(now).case_id
        if screen.screen_type == 'upcoming':
            return screen._get_upcoming_bookings(now, self._get_screen_tz()).case_id
        if screen.screen_type == 'kiosk':
            return screen._get_kiosk_bookings(now, self._get_screen_tz()).case_id
        return room.env['ofunero.funeral.case']

    def _prepare_screen_session(self, token, booking):
        """Plain values of what the screen shows for ``booking`` (sudo-ed)."""
        deceased = booking.case_id
        base = '/ecran/%s' % token
        ends = booking.date_end + timedelta(minutes=booking.room_id.screen_after_minutes)
        years = [str(date.year) for date in (deceased.birth_date, deceased.death_date) if date]
        request_url = self._get_request_url(booking)
        return {
            'ends_at': ends.isoformat() + 'Z',
            'heading': deceased.heading_label or request.env._("En souvenir de"),
            'name': deceased.deceased_name,
            'years': ' - '.join(years),
            'portrait_url': '%s/portrait/%d' % (base, deceased.id) if deceased.image_1920 else '',
            'slides': [{
                'url': '%s/photo/%d?unique=%d' % (base, photo.id, int(photo.write_date.timestamp())),
                'caption': photo.caption or '',
            } for photo in deceased.album_photo_ids],
            # A new address of the request page changes the image's address too.
            'request_qr_url': request_url and '%s/qr?v=%s' % (
                base, hashlib.sha256(request_url.encode()).hexdigest()[:12]),
            'request_text': request_url and request.env._(
                "Vous avez des photos %s\u00a0? Balayez ce code.",
                french_of(deceased.partner_id.first_name or deceased.deceased_name)),
        }

    def _get_request_url(self, booking):
        """Absolute address of the page where a relative asks to add photos,
        or '' when the room does not show it. Never the key of the screen."""
        deceased = booking.case_id
        if not booking.room_id.screen_show_request_qr or not deceased._can_receive_access_requests():
            return ''
        return deceased.get_base_url() + deceased._get_access_request_path()

    @http.route('/ecran/<string:token>', type='http', auth='public', website=True, sitemap=False)
    def room_screen(self, token, **kwargs):
        room = self._find_screen_room(token)
        template = 'funeral_screen.room_screen'
        # The class which starts the script of the page.
        values = {'screen_class': 'o_funeral_screen_album'}
        if not room:
            screen = self._get_screen(token)
            template = 'funeral_screen.%s_screen' % screen.screen_type
            values['screen_class'] = 'o_funeral_screen_%s' % screen.screen_type
            if screen.screen_type == 'door':
                room = screen.room_id
            elif screen.screen_type == 'kiosk':
                values |= {
                    'message_url': '/ecran/%s/message' % token,
                    'name_max_length': AUTHOR_NAME_MAX_LENGTH,
                    'email_max_length': EMAIL_MAX_LENGTH,
                    'message_max_length': MESSAGE_MAX_LENGTH,
                }
        response = request.render(template, {
            **values,
            'room_name': room.name or '',
            'company_name': self._get_screen_company().name,
            'state_url': '/ecran/%s/etat' % token,
            'version': self._get_page_version(),
            # The key is in the address: no third-party code on this page.
            'funeral_private_page': True,
        })
        return self._set_private_headers(response)

    @http.route('/ecran/<string:token>/etat', type='http', auth='public', sitemap=False)
    def room_screen_state(self, token, **kwargs):
        # The Raspberry Pi recognises our pages by the key 'session'.
        state = {'session': None, 'welcome': None, 'version': self._get_page_version()}
        room = self._find_screen_room(token)
        if room:
            booking = self._get_screen_booking(room)
            if booking:
                state['session'] = self._prepare_screen_session(token, booking)
            else:
                state['idle_slides'] = self._prepare_slides(token)
        else:
            screen = self._get_screen(token)
            state.update(getattr(self, '_prepare_%s_state' % screen.screen_type)(token, screen))
        if not room or room.screen_show_welcome:
            state['welcome'] = self._prepare_welcome(token)
        return self._set_private_headers(request.make_json_response(state))

    @http.route('/ecran/<string:token>/accueil/<any(logo,image):kind>', type='http', auth='public', sitemap=False)
    def screen_welcome_image(self, token, kind, **kwargs):
        # 404 for an unknown key.
        if not self._find_screen_room(token):
            self._get_screen(token)
        company = self._get_screen_company()
        field_name = 'logo' if kind == 'logo' else 'screen_welcome_image'
        if not company[field_name] or (kind == 'logo' and not company.screen_welcome_logo):
            raise NotFound()
        response = request.env['ir.binary']._get_image_stream_from(company, field_name).get_response()
        return self._set_private_headers(response)

    @http.route('/ecran/<string:token>/promo/<int:image_id>', type='http', auth='public', sitemap=False)
    def promo_screen_image(self, token, image_id, **kwargs):
        image = self._get_promo_images(token).filtered(lambda shown: shown.id == image_id)
        if not image:
            raise NotFound()
        response = request.env['ir.binary']._get_image_stream_from(image, 'image_1920').get_response()
        return self._set_private_headers(response)

    # csrf=False: the page stays open longer than any session, and nothing is
    # done on behalf of a signed-in user; the key of the screen is the right to write.
    @http.route('/ecran/<string:token>/message', type='http', auth='public', methods=['POST'],
                csrf=False, sitemap=False, save_session=False, max_content_length=MAX_MESSAGE_BYTES)
    def kiosk_screen_message(self, token, **kwargs):
        screen = self._get_screen(token)
        if screen.screen_type != 'kiosk':
            raise NotFound()
        try:
            data = request.get_json_data()
        except ValueError:
            data = None
        if not isinstance(data, dict):
            return self._answer_message('invalid')
        # Read again: only for someone this screen names at this moment.
        case = screen._get_kiosk_bookings(fields.Datetime.now(), self._get_screen_tz()).case_id.filtered(
            lambda shown: shown.id == data.get('case_id'))
        if not case:
            return self._answer_message('closed')
        # sudo (from the screen): the public user cannot create a condolence. The
        # values are whitelisted and the state is draft, published by a moderator.
        Condolence = screen.env['ofunero.condolence']
        values = Condolence._prepare_public_values(data, email_required=False)
        if values is None:
            return self._answer_message('invalid')
        pending = Condolence.search_count([('case_id', '=', case.id), ('state', '=', 'draft')])
        if pending >= MAX_PENDING_PER_CASE:
            return self._answer_message('busy')
        Condolence.create({**values, 'case_id': case.id})
        return self._answer_message()

    def _answer_message(self, error=''):
        return self._set_private_headers(request.make_json_response(
            {'sent': not error, 'error': error}, status=400 if error else 200))

    @http.route('/ecran/<string:token>/qr', type='http', auth='public', sitemap=False)
    def room_screen_request_qr(self, token, **kwargs):
        booking = self._get_screen_booking(self._get_screen_room(token))
        request_url = booking and self._get_request_url(booking)
        if not request_url:
            raise NotFound()
        image = request.env['ir.actions.report'].barcode(
            'QR', request_url, width=480, height=480, barLevel='M')
        response = request.make_response(image, headers=[('Content-Type', 'image/png')])
        return self._set_private_headers(response)

    @http.route('/ecran/<string:token>/photo/<int:photo_id>', type='http', auth='public', sitemap=False)
    def room_screen_photo(self, token, photo_id, **kwargs):
        booking = self._get_screen_booking(self._get_screen_room(token))
        photo = booking.case_id.album_photo_ids.filtered(lambda p: p.id == photo_id)
        if not photo:
            raise NotFound()
        response = request.env['ir.binary']._get_image_stream_from(photo, 'image_1920').get_response()
        return self._set_private_headers(response)

    @http.route('/ecran/<string:token>/portrait/<int:case_id>', type='http', auth='public', sitemap=False)
    def room_screen_portrait(self, token, case_id, **kwargs):
        deceased = self._get_shown_cases(token).filtered(lambda case: case.id == case_id)
        if not deceased or not deceased.image_1920:
            raise NotFound()
        response = get_portrait_stream(deceased.partner_id, 'image_1024').get_response()
        return self._set_private_headers(response)
