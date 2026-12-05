import re

import pytz

from odoo import http
from odoo.http import request
from odoo.tools import is_html_empty

DEFAULT_TZ = 'America/Toronto'
JPEG_SIGNATURE = b'\xff\xd8\xff'
# Quality of a portrait written again to drop its metadata.
PORTRAIT_QUALITY = 95
MONTHS_FR = [
    'janvier', 'février', 'mars', 'avril', 'mai', 'juin',
    'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre',
]
WEEKDAYS_FR = ['lundi', 'mardi', 'mercredi', 'jeudi', 'vendredi', 'samedi', 'dimanche']


def format_date_fr(value):
    """Return a date (or datetime) as '25 novembre 2026'."""
    if not value:
        return ''
    return '%d %s %d' % (value.day, MONTHS_FR[value.month - 1], value.year)


def format_time_fr(value):
    """Return the time of a datetime as '14 h' or '14 h 05' (Quebec usage)."""
    if not value:
        return ''
    if value.minute:
        return '%d h %02d' % (value.hour, value.minute)
    return '%d h' % value.hour


def get_portrait_stream(partner, field_name):
    """Return the stream of a portrait, without the metadata of a JPEG.

    A portrait smaller than the requested size is stored as uploaded, GPS
    position and camera included: giving a quality writes the JPEG again. Other
    formats are left as they are, a quality would reduce a PNG to 256 colours.
    """
    value = partner[field_name]
    is_jpeg = bool(value) and value.content.startswith(JPEG_SIGNATURE)
    return request.env['ir.binary']._get_image_stream_from(
        partner, field_name, quality=PORTRAIT_QUALITY if is_jpeg else 0)


class DeceasedObituaryController(http.Controller):

    def _get_obituary_tz(self):
        # sudo: the public user cannot read the company partner; only its
        # time zone name is read.
        tz_name = request.env.website.sudo().company_id.partner_id.tz or DEFAULT_TZ
        try:
            return pytz.timezone(tz_name)
        except pytz.UnknownTimeZoneError:
            return pytz.timezone(DEFAULT_TZ)

    def _to_local(self, value):
        """Convert a naive UTC datetime from the ORM to the obituary time zone."""
        if not value:
            return None
        return pytz.utc.localize(value).astimezone(self._get_obituary_tz())

    @staticmethod
    def _is_case_visible(case):
        """The obituary of a deceased person, once published, is public.

        Employees preview every obituary, draft or before the death, to prepare it.
        """
        if not case.exists():
            return False
        if request.env.user._is_internal():
            return True
        return case.is_deceased and case.obituary_published

    def _get_obituary_case(self, slug):
        match = re.fullmatch(r'.*-(\d+)', slug or '')
        if not match:
            return None
        # sudo: obituaries are public pages while the funeral case is not
        # readable by the public user; the public only reaches cases of a
        # deceased person whose obituary has been published (_is_case_visible).
        case = request.env['ofunero.funeral.case'].sudo().browse(int(match.group(1)))
        if not self._is_case_visible(case):
            return None
        return case

    def _prepare_obituary_values(self, case, **kwargs):
        """Values rendered by ``deceased_obituary_page``.

        Only plain values are exported, never the sudo-ed record itself.
        Other funeral modules extend this method to add their own blocks.
        """
        partner = case.partner_id
        has_photo = bool(partner.image_1920)
        return {
            'case_id': case.id,
            'obituary_url': case.get_obituary_url(),
            'name': partner._get_obituary_name(),
            'heading_label': case.heading_label or request.env._("En souvenir de"),
            'birth_year': partner.birth_date.year if partner.birth_date else '',
            'death_year': partner.death_date.year if partner.death_date else '',
            'obituary_html': '' if is_html_empty(case.obituary_html) else case.obituary_html,
            'has_photo': has_photo,
            'photo_url': '/avis-de-deces/%d/photo' % case.id if has_photo else '',
            # Commemorative counters under the photo, [{'kind': 'fleurs', 'label': '2 bouquets'}];
            # filled by the modules that sell them (funeral_shop for the flowers).
            'counts': [],
        }

    @http.route('/avis-de-deces/<string:slug>', type='http', auth='public', website=True)
    def deceased_obituary(self, slug, **kwargs):
        case = self._get_obituary_case(slug)
        if not case:
            return request.not_found()
        canonical_url = case.get_obituary_url()
        if '/avis-de-deces/%s' % slug != canonical_url:
            # Old or mistyped name in the address: one canonical page per obituary.
            query = request.httprequest.query_string.decode()
            return request.redirect('%s?%s' % (canonical_url, query) if query else canonical_url, code=301)
        values = self._prepare_obituary_values(case, **kwargs)
        return request.render('funeral_deceased.deceased_obituary_page', values)

    @http.route('/avis-de-deces/<int:case_id>/photo', type='http', auth='public')
    def deceased_photo(self, case_id, **kwargs):
        # sudo: same rule as the obituary page, the photo of a published
        # obituary is public.
        case = request.env['ofunero.funeral.case'].sudo().browse(case_id)
        if not self._is_case_visible(case) or not case.partner_id.image_1920:
            return request.not_found()
        return get_portrait_stream(case.partner_id, 'image_1024').get_response()
