from odoo import http
from odoo.http import request

from odoo.addons.funeral_deceased.controllers.obituary import DeceasedObituaryController

# Image field served for each size of the public address. The original is
# never public.
PUBLIC_IMAGE_SIZES = {'miniature': 'image_512', 'grande': 'image_1920'}


class AlbumObituaryController(DeceasedObituaryController):

    def _get_public_photo_domain(self, case_id):
        return [('case_id', '=', case_id), ('show_on_obituary', '=', True)]

    def _prepare_obituary_values(self, case, **kwargs):
        values = super()._prepare_obituary_values(case, **kwargs)
        # sudo: photos are not readable by the public user; only those chosen
        # for this published obituary are read, and only the values below are
        # exported to the page.
        photos = request.env['ofunero.album.photo'].sudo().search(
            self._get_public_photo_domain(case.id), order='sequence, id')
        values['album_slides'] = [self._prepare_public_photo_values(case, photo) for photo in photos]
        return values

    def _prepare_public_photo_values(self, case, photo):
        url = '/avis-de-deces/%d/album/%d' % (case.id, photo.id)
        unique = int(photo.write_date.timestamp())
        return {
            'thumbnail_url': '%s/miniature?unique=%d' % (url, unique),
            'url': '%s/grande?unique=%d' % (url, unique),
            'caption': photo.caption or '',
        }

    @http.route('/avis-de-deces/<int:case_id>/album/<int:photo_id>/<string:size>', type='http',
                auth='public', sitemap=False)
    def deceased_album_photo(self, case_id, photo_id, size, **kwargs):
        # sudo: same rule as the obituary page, the chosen photos of a
        # published obituary are public.
        case = request.env['ofunero.funeral.case'].sudo().browse(case_id)
        if not self._is_case_visible(case):
            return request.not_found()
        photo = request.env['ofunero.album.photo'].sudo().search(
            self._get_public_photo_domain(case.id) + [('id', '=', photo_id)])
        if not photo or size not in PUBLIC_IMAGE_SIZES:
            return request.not_found()
        stream = request.env['ir.binary']._get_image_stream_from(photo, PUBLIC_IMAGE_SIZES[size])
        return stream.get_response()
