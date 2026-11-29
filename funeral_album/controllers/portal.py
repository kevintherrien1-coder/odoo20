from werkzeug.exceptions import NotFound

from odoo import http
from odoo.exceptions import UserError
from odoo.http import request

from odoo.addons.funeral_album.models.ofunero_album_photo import (
    CAPTION_MAX_LENGTH,
    MAX_PHOTO_SIZE,
    MAX_PHOTOS,
)
from odoo.addons.funeral_portal.controllers.portal import NOTICE_KEY, FamilyPortal

# Photos shown on the family space, before opening the album.
PREVIEW_LIMIT = 6
# Image field served for each size of the address.
IMAGE_SIZES = {'miniature': 'image_512', 'grande': 'image_1920'}
FILE_NAME_MAX_LENGTH = 80


class FamilyAlbumPortal(FamilyPortal):

    def _prepare_family_values(self, member):
        values = super()._prepare_family_values(member)
        photos = member.deceased_id.album_photo_ids
        album_url = '%s/album' % values['family_url']
        values['album_summary'] = {
            'url': album_url,
            'count': len(photos),
            'can_add': member._can_add_photos(),
            'photos': [self._prepare_photo_values(member, photo, album_url) for photo in photos[:PREVIEW_LIMIT]],
        }
        return values

    def _prepare_photo_values(self, member, photo, album_url):
        url = '%s/photos/%d' % (album_url, photo.id)
        # The checksum changes with the picture: browsers may keep each version.
        unique = int(photo.write_date.timestamp())
        return {
            'url': url,
            'thumbnail_url': '%s/miniature?unique=%d' % (url, unique),
            'large_url': '%s/grande?unique=%d' % (url, unique),
            'caption': photo.caption or '',
            'uploaded_by': photo.uploaded_by_id.name or '',
            'can_change': member._can_change_photo(photo),
            'can_edit': member._can_edit_photo(photo),
            'is_public': photo.show_on_obituary,
            'id': photo.id,
            'is_edited': photo.is_edited,
        }

    def _get_album_photo(self, member, photo_id):
        photo = member.env['ofunero.album.photo'].search([
            ('id', '=', photo_id), ('deceased_id', '=', member.deceased_id.id),
        ])
        if not photo:
            raise NotFound()
        return photo

    def _redirect_to_album(self, member, level, message):
        request.session[NOTICE_KEY] = {'block': 'album', 'level': level, 'message': message}
        return request.redirect('/my/defunt/%d/album' % member.deceased_id.id)

    def _apply_photo_change(self, member, change):
        try:
            with request.env.cr.savepoint():
                message = change()
        except UserError as error:
            return self._redirect_to_album(member, 'danger', error.args[0])
        return self._redirect_to_album(member, 'success', message)

    @http.route('/my/defunt/<int:deceased_id>/album', type='http', auth='user', website=True, sitemap=False)
    def family_album(self, deceased_id, **kwargs):
        member = self._get_family_member(deceased_id)
        deceased = member.deceased_id
        family_url = '/my/defunt/%d' % deceased.id
        album_url = '%s/album' % family_url
        values = self._prepare_family_layout_values()
        values.update({
            'page_name': 'funeral_album',
            'family_url': family_url,
            'album_url': album_url,
            'deceased': {'name': deceased.name},
            'photos': [
                self._prepare_photo_values(member, photo, album_url) for photo in deceased.album_photo_ids
            ],
            'can_add': member._can_add_photos(),
            'can_order': member.portal_role == 'manager' and len(deceased.album_photo_ids) > 1,
            'is_manager': member.portal_role == 'manager',
            'public_count': len(deceased.album_photo_ids.filtered('show_on_obituary')),
            'is_obituary_published': deceased.obituary_published,
            'max_photos': MAX_PHOTOS,
            'max_photo_size': MAX_PHOTO_SIZE,
            'max_photo_megabytes': MAX_PHOTO_SIZE // (1024 * 1024),
            'caption_max_length': CAPTION_MAX_LENGTH,
            'notice': request.session.pop(NOTICE_KEY, None),
        })
        return request.render('funeral_album.portal_family_album', values)

    @http.route('/my/defunt/<int:deceased_id>/album/photos', type='http', auth='user', website=True,
                methods=['POST'], sitemap=False)
    def family_album_upload(self, deceased_id, ajax=None, **kwargs):
        member = self._get_family_member(deceased_id)
        if not member._can_add_photos():
            raise NotFound()
        added = 0
        errors = []
        for upload in request.httprequest.files.getlist('photos'):
            if not upload.filename:
                continue
            # One byte more than allowed is enough to refuse a file.
            content = upload.read(MAX_PHOTO_SIZE + 1)
            try:
                with request.env.cr.savepoint():
                    member._upload_album_photo(content)
                added += 1
            except UserError as error:
                errors.append('%s : %s' % (upload.filename[:FILE_NAME_MAX_LENGTH], error.args[0]))
        if ajax:
            # The page script sends one photo at a time.
            return request.make_json_response({'added': added, 'errors': errors})
        if not added and not errors:
            return self._redirect_to_album(member, 'warning', request.env._("Choisissez au moins une photo."))
        message = request.env._("%s photo(s) ajoutée(s).", added)
        if errors:
            return self._redirect_to_album(member, 'warning', ' '.join([message, *errors]))
        return self._redirect_to_album(member, 'success', message)

    @http.route('/my/defunt/<int:deceased_id>/album/photos/<int:photo_id>/<string:size>', type='http',
                auth='user', website=True, sitemap=False)
    def family_album_image(self, deceased_id, photo_id, size, **kwargs):
        member = self._get_family_member(deceased_id)
        photo = self._get_album_photo(member, photo_id)
        if size not in IMAGE_SIZES:
            raise NotFound()
        return request.env['ir.binary']._get_image_stream_from(photo, IMAGE_SIZES[size]).get_response()

    @http.route('/my/defunt/<int:deceased_id>/album/photos/<int:photo_id>', type='http', auth='user',
                website=True, methods=['POST'], sitemap=False)
    def family_album_caption(self, deceased_id, photo_id, caption='', **kwargs):
        member = self._get_family_member(deceased_id)
        photo = self._get_album_photo(member, photo_id)
        if not member._can_edit_photo(photo):
            raise NotFound()

        def change():
            member._set_album_caption(photo, caption)
            return request.env._("La légende est enregistrée.")

        return self._apply_photo_change(member, change)

    @http.route('/my/defunt/<int:deceased_id>/album/photos/<int:photo_id>/retrait', type='http',
                auth='user', website=True, methods=['POST'], sitemap=False)
    def family_album_remove(self, deceased_id, photo_id, **kwargs):
        member = self._get_family_member(deceased_id)
        photo = self._get_album_photo(member, photo_id)
        if not member._can_change_photo(photo):
            raise NotFound()

        def change():
            member._remove_album_photo(photo)
            return request.env._("La photo est retirée de l'album.")

        return self._apply_photo_change(member, change)

    # Editing. Called by the page script, which reads a JSON answer.

    @http.route('/my/defunt/<int:deceased_id>/album/photos/<int:photo_id>/retouche', type='http',
                auth='user', website=True, methods=['POST'], sitemap=False)
    def family_album_edit(self, deceased_id, photo_id, **kwargs):
        member = self._get_family_member(deceased_id)
        photo = self._get_album_photo(member, photo_id)
        if not member._can_edit_photo(photo):
            raise NotFound()
        upload = request.httprequest.files.get('image')
        content = upload.read(MAX_PHOTO_SIZE + 1) if upload else b''
        try:
            with request.env.cr.savepoint():
                member._replace_album_image(photo, content)
        except UserError as error:
            return request.make_json_response({'ok': False, 'error': error.args[0]})
        return request.make_json_response({'ok': True})

    @http.route('/my/defunt/<int:deceased_id>/album/photos/<int:photo_id>/retablir', type='http',
                auth='user', website=True, methods=['POST'], sitemap=False)
    def family_album_restore(self, deceased_id, photo_id, **kwargs):
        member = self._get_family_member(deceased_id)
        photo = self._get_album_photo(member, photo_id)
        if not member._can_edit_photo(photo):
            raise NotFound()

        def change():
            member._restore_album_image(photo)
            return request.env._("La photo originale est rétablie.")

        return self._apply_photo_change(member, change)

    # Order

    @http.route('/my/defunt/<int:deceased_id>/album/photos/<int:photo_id>/ordre', type='http',
                auth='user', website=True, methods=['POST'], sitemap=False)
    def family_album_move(self, deceased_id, photo_id, direction='', **kwargs):
        member = self._get_family_member(deceased_id, manager=True)
        photo = self._get_album_photo(member, photo_id)

        def change():
            member._move_album_photo(photo, direction)
            return request.env._("L'ordre est à jour.")

        return self._apply_photo_change(member, change)

    @http.route('/my/defunt/<int:deceased_id>/album/ordre', type='http', auth='user', website=True,
                methods=['POST'], sitemap=False)
    def family_album_reorder(self, deceased_id, ids='', **kwargs):
        member = self._get_family_member(deceased_id, manager=True)
        values = ids.split(',')
        if len(values) > MAX_PHOTOS or not all(value.isdecimal() for value in values):
            return request.make_json_response({'ok': False, 'error': request.env._("Ordre invalide.")})
        try:
            with request.env.cr.savepoint():
                member._reorder_album([int(value) for value in values])
        except UserError as error:
            return request.make_json_response({'ok': False, 'error': error.args[0]})
        return request.make_json_response({'ok': True})

    # Publication on the obituary

    @http.route('/my/defunt/<int:deceased_id>/album/photos/<int:photo_id>/avis', type='http',
                auth='user', website=True, methods=['POST'], sitemap=False)
    def family_album_publish(self, deceased_id, photo_id, public='', **kwargs):
        member = self._get_family_member(deceased_id, manager=True)
        photo = self._get_album_photo(member, photo_id)

        def change():
            member._set_photo_public(photo, public == '1')
            if public == '1':
                return request.env._("La photo paraît sur l'avis de décès.")
            return request.env._("La photo est retirée de l'avis de décès.")

        return self._apply_photo_change(member, change)

    # Slideshow

    def _render_slideshow(self, name, slides, close_url):
        return request.render('funeral_album.slideshow_page', {
            'name': name,
            'slides': slides,
            'close_url': close_url,
            # Private photos: no third-party code can read them.
            'funeral_private_page': True,
        })

    @http.route('/my/defunt/<int:deceased_id>/album/diaporama', type='http', auth='user',
                website=True, sitemap=False)
    def family_slideshow(self, deceased_id, **kwargs):
        member = self._get_family_member(deceased_id)
        album_url = '/my/defunt/%d/album' % member.deceased_id.id
        photos = [
            self._prepare_photo_values(member, photo, album_url)
            for photo in member.deceased_id.album_photo_ids
        ]
        return self._render_slideshow(member.deceased_id.name, [
            {'url': photo['large_url'], 'caption': photo['caption']} for photo in photos
        ], album_url)

    @http.route('/ofunero/album/<int:deceased_id>/diaporama', type='http', auth='user',
                website=True, sitemap=False)
    def staff_slideshow(self, deceased_id, **kwargs):
        """The slideshow for the screen of a room, opened by an employee."""
        if not request.env.user._is_internal():
            raise NotFound()
        deceased = request.env['res.partner'].search([('id', '=', deceased_id), ('is_deceased', '=', True)])
        if not deceased:
            raise NotFound()
        return self._render_slideshow(deceased.name, [{
            'url': '/web/image/ofunero.album.photo/%d/image_1920?unique=%d' % (
                photo.id, int(photo.write_date.timestamp())),
            'caption': photo.caption or '',
        } for photo in deceased.album_photo_ids], '/odoo/res.partner/%d' % deceased.id)
