from odoo import http
from odoo.http import request

from odoo.addons.funeral_deceased.controllers.obituary import DeceasedObituaryController

# Image field served for each size of the public address. The original is
# never public.
PUBLIC_IMAGE_SIZES = {'miniature': 'image_512', 'grande': 'image_1920'}


class AlbumObituaryController(DeceasedObituaryController):

    def _get_public_photo_domain(self, partner_id):
        return [('deceased_id', '=', partner_id), ('show_on_obituary', '=', True)]

    def _prepare_obituary_values(self, partner, **kwargs):
        values = super()._prepare_obituary_values(partner, **kwargs)
        # sudo: photos are not readable by the public user; only those chosen
        # for this published obituary are read, and only the values below are
        # exported to the page.
        photos = request.env['ofunero.album.photo'].sudo().search(
            self._get_public_photo_domain(partner.id), order='sequence, id')
        values['album_slides'] = [self._prepare_public_photo_values(partner, photo) for photo in photos]
        return values

    def _prepare_public_photo_values(self, partner, photo):
        url = '/avis-de-deces/%d/album/%d' % (partner.id, photo.id)
        unique = int(photo.write_date.timestamp())
        return {
            'thumbnail_url': '%s/miniature?unique=%d' % (url, unique),
            'url': '%s/grande?unique=%d' % (url, unique),
            'caption': photo.caption or '',
        }

    @http.route('/avis-de-deces/<int:partner_id>/album/<int:photo_id>/<string:size>', type='http',
                auth='public', sitemap=False)
    def deceased_album_photo(self, partner_id, photo_id, size, **kwargs):
        # sudo: same rule as the obituary page, the chosen photos of a
        # published obituary are public.
        partner = request.env['res.partner'].sudo().browse(partner_id)
        if not partner.exists() or not partner.is_deceased or not partner.obituary_published:
            return request.not_found()
        photo = request.env['ofunero.album.photo'].sudo().search(
            self._get_public_photo_domain(partner.id) + [('id', '=', photo_id)])
        if not photo or size not in PUBLIC_IMAGE_SIZES:
            return request.not_found()
        stream = request.env['ir.binary']._get_image_stream_from(photo, PUBLIC_IMAGE_SIZES[size])
        return stream.get_response()
