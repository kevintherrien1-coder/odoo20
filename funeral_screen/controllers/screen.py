"""The screen of a room, reached with its secret key and without signing in.

Every answer is limited to the room of the key and to the booking its screen
shows at this moment: outside of it, nothing about a deceased is served.
"""

import hashlib
from datetime import timedelta

from werkzeug.exceptions import NotFound

from odoo import fields, http
from odoo.http import request

from odoo.addons.funeral_deceased.controllers.obituary import get_portrait_stream
from odoo.addons.funeral_portal.models.ofunero_family_access_request import french_of

# Keys are 43 characters: anything far from that is not looked up.
TOKEN_MIN_LENGTH = 32
TOKEN_MAX_LENGTH = 64
PRIVATE_HEADERS = {
    'Cache-Control': 'no-store',
    'Referrer-Policy': 'no-referrer',
    'X-Robots-Tag': 'noindex, nofollow',
}


class RoomScreenController(http.Controller):

    def _get_screen_room(self, token):
        """Return the room of ``token`` (sudo-ed), or answer 404."""
        if not TOKEN_MIN_LENGTH <= len(token) <= TOKEN_MAX_LENGTH:
            raise NotFound()
        # sudo: the screen is not signed in; the secret key of the room is its
        # right, checked here by searching it.
        room = request.env['ofunero.room'].sudo().search([('screen_token', '=', token)], limit=1)
        if not room:
            raise NotFound()
        return room

    def _get_screen_booking(self, room):
        return room._get_screen_booking(fields.Datetime.now())

    def _set_private_headers(self, response):
        response.headers.update(PRIVATE_HEADERS)
        return response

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
        room = self._get_screen_room(token)
        response = request.render('funeral_screen.room_screen', {
            'room_name': room.name,
            'company_name': request.env.website.sudo().company_id.name,
            'state_url': '/ecran/%s/etat' % token,
            # The key is in the address: no third-party code on this page.
            'funeral_private_page': True,
        })
        return self._set_private_headers(response)

    @http.route('/ecran/<string:token>/etat', type='http', auth='public', sitemap=False)
    def room_screen_state(self, token, **kwargs):
        booking = self._get_screen_booking(self._get_screen_room(token))
        session = self._prepare_screen_session(token, booking) if booking else None
        return self._set_private_headers(request.make_json_response({'session': session}))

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
        booking = self._get_screen_booking(self._get_screen_room(token))
        deceased = booking.case_id.filtered(lambda case: case.id == case_id)
        if not deceased or not deceased.image_1920:
            raise NotFound()
        response = get_portrait_stream(deceased.partner_id, 'image_1024').get_response()
        return self._set_private_headers(response)
