from odoo.exceptions import UserError
from odoo.tests import HttpCase, tagged
from odoo.tools.binary import BinaryBytes

from odoo.addons.funeral_portal.tests.common import FamilyCommon

from .common import opened, picture


@tagged('post_install', '-at_install')
class TestAlbumEdit(FamilyCommon, HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._create_family_records()
        cls.manager, _member = cls._create_portal_relative('manon', 'manager')
        cls.contributor, _member = cls._create_portal_relative('claude', 'contributor')
        cls.reader, _member = cls._create_portal_relative('remi', 'reader')
        cls.url = '/my/defunt/%d/album' % cls.deceased.id
        cls.Photo = cls.env['ofunero.album.photo']
        cls.first, cls.second, cls.third = (
            cls._create(caption) for caption in ('Un', 'Deux', 'Trois'))

    @classmethod
    def _create(cls, caption, user=None, deceased=None, size=(40, 20)):
        return cls.Photo.create({
            'case_id': (deceased or cls.deceased).id,
            'uploaded_by_id': (user or cls.manager).partner_id.id,
            'caption': caption,
            'image_1920': BinaryBytes(picture(size=size)),
        })

    def test_staff_edit_keeps_the_original(self):
        original = self.first.original_image.content
        context = self.deceased.action_open_album()['context']
        self.first.with_context(context).write({'image_1920': BinaryBytes(picture(size=(30, 30)))})
        self.assertTrue(self.first.is_edited)
        self.assertEqual(self.first.original_image.content, original)
        self.first.action_restore_original()
        self.assertFalse(self.first.is_edited)
        self.assertEqual(self.first.image_1920.content, original)

    def _order(self):
        self.Photo.invalidate_model(['sequence'])
        photos = self.Photo.search([('case_id', '=', self.deceased.id)])
        return photos.mapped('caption')

    def _post(self, user, path, files=None, **data):
        self.authenticate(user.login, user.login + '-password')
        return self.url_open(
            self.url + path, data={'csrf_token': self.csrf_token(), **data}, files=files)

    def _edit(self, user, photo, content=None):
        content = content or picture(size=(10, 30), exif=False)
        return self._post(user, '/photos/%d/retouche' % photo.id,
                          files=[('image', ('retouche.jpg', content, 'image/jpeg'))])

    # Order

    def test_new_photos_go_to_the_end(self):
        self.first._move(1)
        self._create('Quatre')
        self.assertEqual(self._order(), ['Deux', 'Un', 'Trois', 'Quatre'])

    def test_manager_moves_a_photo(self):
        self._post(self.manager, '/photos/%d/ordre' % self.third.id, direction='before')
        self.assertEqual(self._order(), ['Un', 'Trois', 'Deux'])
        self._post(self.manager, '/photos/%d/ordre' % self.first.id, direction='before')
        self.assertEqual(self._order(), ['Un', 'Trois', 'Deux'])

    def test_manager_drags_the_photos(self):
        ids = '%d,%d,%d' % (self.third.id, self.first.id, self.second.id)
        response = self._post(self.manager, '/ordre', ids=ids)
        self.assertEqual(response.json(), {'ok': True})
        self.assertEqual(self._order(), ['Trois', 'Un', 'Deux'])
        # A photo added meanwhile stays after the listed ones.
        self.assertTrue(self._post(self.manager, '/ordre', ids=str(self.second.id)).json()['ok'])
        self.assertEqual(self._order(), ['Deux', 'Trois', 'Un'])

    def test_invalid_order_changes_nothing(self):
        stranger = self._create('Ailleurs', deceased=self.other_deceased)
        position = stranger.sequence
        for ids in ('', 'a,b', '%d,%d' % (self.second.id, self.second.id),
                    '%d,%d' % (stranger.id, self.first.id)):
            self.assertFalse(self._post(self.manager, '/ordre', ids=ids).json()['ok'], ids)
        self.assertEqual(self._order(), ['Un', 'Deux', 'Trois'])
        self.assertEqual(stranger.sequence, position)

    def test_only_the_manager_orders(self):
        for user in (self.contributor, self.reader):
            self.assertEqual(self._post(user, '/ordre', ids=str(self.third.id)).status_code, 404)
            response = self._post(user, '/photos/%d/ordre' % self.third.id, direction='before')
            self.assertEqual(response.status_code, 404)
            self.assertNotIn('data-order-url', self.url_open(self.url).text)
        self.assertEqual(self._order(), ['Un', 'Deux', 'Trois'])
        self.authenticate(self.manager.login, self.manager.login + '-password')
        self.assertIn('data-order-url', self.url_open(self.url).text)

    # Editing

    def test_editing_keeps_the_original(self):
        original = self.first.original_image.content
        response = self._edit(self.manager, self.first, picture(size=(10, 30), exif=True))
        self.assertEqual(response.json(), {'ok': True})
        self.first.invalidate_recordset()
        self.assertTrue(self.first.is_edited)
        self.assertFalse(dict(opened(self.first.image_1920).getexif()))
        self.assertEqual(opened(self.first.image_1920).size, (30, 10))
        self.assertEqual(opened(self.first.image_256).size, (30, 10))
        self.assertEqual(self.first.original_image.content, original)

    def test_restoring_the_original(self):
        original = self.first.original_image.content
        self._edit(self.manager, self.first)
        self.assertIn('/photos/%d/retablir' % self.first.id, self.url_open(self.url).text)
        response = self._post(self.manager, '/photos/%d/retablir' % self.first.id)
        self.assertIn('originale est rétablie', response.text)
        self.first.invalidate_recordset()
        self.assertFalse(self.first.is_edited)
        self.assertEqual(opened(self.first.image_1920).size, (40, 20))
        self.assertEqual(self.first.original_image.content, original)

    def test_invalid_edit_is_refused(self):
        response = self._edit(self.manager, self.first, b'texte')
        self.assertFalse(response.json()['ok'])
        self.first.invalidate_recordset()
        self.assertFalse(self.first.is_edited)
        self.assertEqual(opened(self.first.image_1920).size, (40, 20))

    def test_contributor_edits_only_their_photos(self):
        own = self._create('La mienne', self.contributor)
        self.assertEqual(self._edit(self.contributor, own).json(), {'ok': True})
        self.assertEqual(self._edit(self.contributor, self.first).status_code, 404)
        self.assertEqual(
            self._post(self.contributor, '/photos/%d/retablir' % self.first.id).status_code, 404)
        page = self.url_open(self.url).text
        self.assertIn('/photos/%d/retouche' % own.id, page)
        self.assertNotIn('/photos/%d/retouche' % self.first.id, page)

    def test_reader_and_other_family_cannot_edit(self):
        self.assertEqual(self._edit(self.reader, self.first).status_code, 404)
        stranger = self._create('Ailleurs', deceased=self.other_deceased)
        self.assertEqual(self._edit(self.manager, stranger).status_code, 404)
        stranger.invalidate_recordset()
        self.assertFalse(stranger.is_edited)

    def test_replacing_a_photo_replaces_its_original(self):
        self.first._set_edited_image(picture(size=(10, 30)))
        self.first.image_1920 = BinaryBytes(picture(size=(50, 50)))
        self.assertFalse(self.first.is_edited)
        self.assertEqual(opened(self.first.original_image).size, (50, 50))

    def test_large_order_of_another_album_is_refused(self):
        with self.assertRaises(UserError):
            self.Photo._reorder(self.other_deceased, [self.first.id])

    def test_csrf_token_is_required(self):
        self.authenticate(self.manager.login, self.manager.login + '-password')
        response = self.url_open(self.url + '/ordre', data={'ids': str(self.third.id)})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(self._order(), ['Un', 'Deux', 'Trois'])
