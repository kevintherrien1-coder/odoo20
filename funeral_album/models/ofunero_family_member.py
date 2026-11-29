"""What a relative may do in the album, from the portal.

``self`` is the visitor's own membership, as returned by _get_portal_member
(sudo-ed).
"""

from odoo import models
from odoo.exceptions import UserError
from odoo.tools.binary import BinaryBytes


class OfuneroFamilyMember(models.Model):
    _inherit = 'ofunero.family.member'

    def _get_digest_news(self, since):
        news = super()._get_digest_news(since)
        photos = self.env['ofunero.album.photo'].search_count([
            ('deceased_id', '=', self.deceased_id.id),
            ('create_date', '>', since),
            # Not their own additions.
            ('uploaded_by_id', '!=', self.partner_id.id),
        ])
        if photos:
            news.append(self.env._("Nouvelles photos dans l'album : %s", photos))
        return news

    def _can_add_photos(self):
        self.ensure_one()
        return self.portal_role in ('manager', 'contributor')

    def _can_change_photo(self, photo):
        """The manager changes the whole album; a contributor their own photos."""
        self.ensure_one()
        if photo.deceased_id != self.deceased_id:
            return False
        if self.portal_role == 'manager':
            return True
        return self.portal_role == 'contributor' and photo.uploaded_by_id == self.partner_id

    def _can_edit_photo(self, photo):
        """A public photo changes only with the manager, who chose to publish it."""
        return self._can_change_photo(photo) and (
            self.portal_role == 'manager' or not photo.show_on_obituary)

    def _set_photo_public(self, photo, public):
        self._check_manager()
        if photo.deceased_id != self.deceased_id:
            raise UserError(self.env._("Photo introuvable dans cet album."))
        if photo.show_on_obituary == public:
            return
        photo.show_on_obituary = public
        if public:
            body = self.env._("Portail famille : %(member)s a publié « %(photo)s » sur l'avis.",
                              member=self.partner_id.name, photo=photo.display_name)
        else:
            body = self.env._("Portail famille : %(member)s a retiré « %(photo)s » de l'avis.",
                              member=self.partner_id.name, photo=photo.display_name)
        self._log_family_change(body)

    def _upload_album_photo(self, content):
        if not self._can_add_photos():
            raise UserError(self.env._("Votre accès ne permet pas d'ajouter des photos."))
        # sudo: portal users have no access to photos; the deceased is the
        # member's and the content is checked and cleaned by the model.
        return self.env['ofunero.album.photo'].sudo().create({
            'deceased_id': self.deceased_id.id,
            'uploaded_by_id': self.partner_id.id,
            'image_1920': BinaryBytes(content),
        })

    def _set_album_caption(self, photo, caption):
        if not self._can_edit_photo(photo):
            raise UserError(self.env._("Vous ne pouvez pas modifier cette photo."))
        photo.caption = ' '.join((caption or '').split()) or False

    def _remove_album_photo(self, photo):
        if not self._can_change_photo(photo):
            raise UserError(self.env._("Vous ne pouvez pas retirer cette photo."))
        name = photo.display_name
        photo.unlink()
        self._log_family_change(self.env._(
            "Portail famille : %(member)s a retiré « %(photo)s » de l'album.",
            member=self.partner_id.name, photo=name,
        ))

    def _replace_album_image(self, photo, content):
        if not self._can_edit_photo(photo):
            raise UserError(self.env._("Vous ne pouvez pas modifier cette photo."))
        photo._set_edited_image(content)

    def _restore_album_image(self, photo):
        if not self._can_edit_photo(photo):
            raise UserError(self.env._("Vous ne pouvez pas modifier cette photo."))
        photo._restore_original()

    # The order of the album belongs to the family manager.

    def _move_album_photo(self, photo, direction):
        self._check_manager()
        offsets = {'before': -1, 'after': 1}
        if direction not in offsets or photo.deceased_id != self.deceased_id:
            raise UserError(self.env._("Déplacement impossible."))
        return photo._move(offsets[direction])

    def _reorder_album(self, photo_ids):
        self._check_manager()
        # sudo: self is sudo-ed; only the photos of the manager's deceased are
        # accepted by _reorder.
        self.env['ofunero.album.photo'].sudo()._reorder(self.deceased_id, photo_ids)
