from odoo.exceptions import AccessError
from odoo.tests import HttpCase, tagged
from odoo.tools import mute_logger
from odoo.tools.binary import BinaryBytes

from odoo.addons.funeral_portal.tests.common import FamilyCommon

from .common import opened, picture


@tagged('post_install', '-at_install')
class TestFamilyAlbum(FamilyCommon, HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._create_family_records()
        cls.manager, _member = cls._create_portal_relative('manon', 'manager')
        cls.contributor, cls.contributor_member = cls._create_portal_relative('claude', 'contributor')
        cls.reader, _member = cls._create_portal_relative('remi', 'reader')
        cls.url = '/my/defunt/%d/album' % cls.deceased.id
        cls.Photo = cls.env['ofunero.album.photo']

    def _login(self, user):
        self.authenticate(user.login, user.login + '-password')

    def _create(self, user=None, deceased=None, caption='Famille'):
        return self.Photo.create({
            'case_id': (deceased or self.deceased).id,
            'uploaded_by_id': (user or self.manager).partner_id.id,
            'caption': caption,
            'image_1920': BinaryBytes(picture()),
        })

    def _upload(self, user, files, **data):
        self._login(user)
        return self.url_open(
            self.url + '/photos', data={'csrf_token': self.csrf_token(), **data},
            files=[('photos', (name, content, 'image/jpeg')) for name, content in files],
        )

    def _post(self, user, path, **data):
        self._login(user)
        return self.url_open(self.url + '/photos/' + path, data={'csrf_token': self.csrf_token(), **data})

    def _album(self):
        return self.deceased.album_photo_ids

    def test_contributor_uploads_several_photos(self):
        response = self._upload(self.contributor, [('a.jpg', picture(exif=True)), ('b.jpg', picture())])
        self.assertIn('2 photo(s) ajoutée(s)', response.text)
        self.assertEqual(len(self._album()), 2)
        self.assertEqual(self._album().uploaded_by_id, self.contributor.partner_id)
        for photo in self._album():
            self.assertFalse(dict(opened(photo.original_image).getexif()))

    def test_bad_file_does_not_stop_the_others(self):
        response = self._upload(self.contributor, [('notes.jpg', b'texte'), ('b.jpg', picture())])
        self.assertIn('1 photo(s) ajoutée(s)', response.text)
        self.assertIn('notes.jpg', response.text)
        self.assertEqual(len(self._album()), 1)

    def test_script_upload_answers_in_json(self):
        response = self._upload(self.manager, [('notes.jpg', b'texte')], ajax='1')
        self.assertEqual(response.json()['added'], 0)
        self.assertEqual(len(response.json()['errors']), 1)
        response = self._upload(self.manager, [('b.jpg', picture())], ajax='1')
        self.assertEqual(response.json(), {'added': 1, 'errors': []})

    def test_file_name_is_escaped(self):
        response = self._upload(self.manager, [('<script>alert(1)<.jpg', b'texte')])
        self.assertNotIn('<script>alert(1)', response.text)

    def test_reader_looks_but_does_not_touch(self):
        photo = self._create()
        self.assertEqual(self._upload(self.reader, [('b.jpg', picture())]).status_code, 404)
        for path in (str(photo.id), '%d/retrait' % photo.id):
            self.assertEqual(self._post(self.reader, path, caption='Autre').status_code, 404, path)
        page = self.url_open(self.url)
        self.assertEqual(page.status_code, 200)
        self.assertIn('Famille', page.text)
        self.assertNotIn('o_funeral_album_upload', page.text)
        self.assertNotIn('/retrait', page.text)
        self.assertEqual(self._album(), photo)
        self.assertEqual(photo.caption, 'Famille')

    def test_contributor_changes_only_their_photos(self):
        own = self._create(self.contributor, caption='La mienne')
        other = self._create(caption='La sienne')
        self._post(self.contributor, str(own.id), caption='  Chalet   1980 ')
        self.assertEqual(own.caption, 'Chalet 1980')
        for path in (str(other.id), '%d/retrait' % other.id):
            self.assertEqual(self._post(self.contributor, path, caption='x').status_code, 404, path)
        self._post(self.contributor, '%d/retrait' % own.id)
        self.assertFalse(own.exists())
        self.assertTrue(other.exists())

    def test_contributor_made_reader_loses_their_photos(self):
        own = self._create(self.contributor)
        self.contributor_member.portal_role = 'reader'
        self.assertEqual(self._post(self.contributor, '%d/retrait' % own.id).status_code, 404)
        self.assertTrue(own.exists())

    def test_manager_removes_any_photo(self):
        photo = self._create(self.contributor, caption='Chalet')
        response = self._post(self.manager, '%d/retrait' % photo.id)
        self.assertIn('retirée', response.text)
        self.assertFalse(photo.exists())
        self.assertIn('Chalet', ' '.join(self.deceased.message_ids.mapped('body')))

    def test_images_are_served_to_the_family_only(self):
        photo = self._create()
        path = '%s/photos/%d/miniature' % (self.url, photo.id)
        response = self.url_open(path, allow_redirects=False)
        self.assertIn('/web/login', response.headers.get('Location', ''))
        self._login(self.reader)
        for size in ('miniature', 'grande'):
            response = self.url_open('%s/photos/%d/%s' % (self.url, photo.id, size))
            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.headers['Content-Type'].startswith('image/'))
            self.assertNotIn('public', response.headers.get('Cache-Control', ''))
        self.assertEqual(self.url_open('%s/photos/%d/original' % (self.url, photo.id)).status_code, 404)
        # The generic image route gives a placeholder, never the photo.
        generic = '/web/image/ofunero.album.photo/%d/image_1920' % photo.id
        self.assertNotEqual(self.url_open(generic).content, photo.image_1920.content)
        self.assertEqual(self.url_open(generic + '?download=true').status_code, 404)

    def test_another_album_is_not_found(self):
        stranger = self._create(deceased=self.other_deceased, caption='Ailleurs')
        self._login(self.manager)
        self.assertEqual(self.url_open('/my/defunt/%d/album' % self.other_deceased.id).status_code, 404)
        self.assertEqual(self.url_open('%s/photos/%d/miniature' % (self.url, stranger.id)).status_code, 404)
        self.assertEqual(self._post(self.manager, '%d/retrait' % stranger.id).status_code, 404)
        self.assertTrue(stranger.exists())
        self.assertNotIn('Ailleurs', self.url_open(self.url).text)

    def test_family_space_shows_the_album(self):
        self._create()
        self._login(self.reader)
        home = '/my/defunt/%d' % self.deceased.id
        page = self.url_open(home).text
        self.assertIn('Voir les photos', page)
        self.assertIn(self.url, page)
        self.assertIn('/album/photos/', self.url_open(self.url).text)
        # Who cannot add is shown the album instead.
        self.assertTrue(self.url_open(home + '/photos').url.endswith('/album'))

    def test_adding_photos_starts_with_a_question(self):
        self._login(self.contributor)
        home = '/my/defunt/%d' % self.deceased.id
        self.assertIn(home + '/photos', self.url_open(home).text)
        page = self.url_open(home + '/photos').text
        self.assertIn('Où sont vos photos ?', page)
        self.assertIn('o_funeral_album_upload', self.url_open(home + '/photos?etape=appareil').text)
        response = self._upload(self.contributor, [('a.jpg', picture())], done='1')
        self.assertTrue(response.url.endswith('/photos?etape=fait'))
        self.assertEqual(len(self._album()), 1)

    def test_no_direct_access(self):
        self._create()
        with self.assertRaises(AccessError), mute_logger('odoo.addons.base.models.ir_access'):
            self.Photo.with_user(self.manager).search([])

    def test_csrf_token_is_required(self):
        self._login(self.manager)
        response = self.url_open(self.url + '/photos', files=[('photos', ('a.jpg', picture(), 'image/jpeg'))])
        self.assertEqual(response.status_code, 400)
        self.assertFalse(self._album())
