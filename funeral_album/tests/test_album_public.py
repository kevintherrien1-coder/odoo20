from odoo.tests import HttpCase, new_test_user, tagged
from odoo.tools.binary import BinaryBytes

from odoo.addons.funeral_deceased.tests.common import staff_groups
from odoo.addons.funeral_portal.tests.common import FamilyCommon

from .common import picture


@tagged('post_install', '-at_install')
class TestAlbumPublic(FamilyCommon, HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._create_family_records()
        cls.deceased.obituary_published = True
        cls.manager, _member = cls._create_portal_relative('manon', 'manager')
        cls.contributor, _member = cls._create_portal_relative('claude', 'contributor')
        cls.reader, _member = cls._create_portal_relative('remi', 'reader')
        cls.url = '/my/defunt/%d/album' % cls.deceased.id
        cls.Photo = cls.env['ofunero.album.photo']
        cls.chosen = cls._create('Choisie <b>au chalet</b>', show_on_obituary=True)
        cls.hidden = cls._create('Gardée en famille', user=cls.contributor)

    @classmethod
    def _create(cls, caption, user=None, deceased=None, **values):
        return cls.Photo.create({
            'case_id': (deceased or cls.deceased).id,
            'uploaded_by_id': (user or cls.manager).partner_id.id,
            'caption': caption,
            'image_1920': BinaryBytes(picture()),
            **values,
        })

    def _public_path(self, photo, size='miniature', deceased=None):
        return '/avis-de-deces/%d/album/%d/%s' % ((deceased or self.deceased).id, photo.id, size)

    def _login(self, user):
        self.authenticate(user.login, user.login + '-password')

    def _post(self, user, path, **data):
        self._login(user)
        return self.url_open(self.url + path, data={'csrf_token': self.csrf_token(), **data})

    def _publish(self, user, photo, public='1'):
        return self._post(user, '/photos/%d/avis' % photo.id, public=public)

    # The obituary

    def test_photos_are_hidden_by_default(self):
        self.assertFalse(self.hidden.show_on_obituary)

    def test_obituary_shows_the_chosen_photos_only(self):
        page = self.url_open(self.deceased.get_obituary_url()).text
        self.assertIn(self._public_path(self.chosen), page)
        self.assertIn('Choisie &lt;b&gt;au chalet&lt;/b&gt;', page)
        self.assertNotIn(self._public_path(self.hidden), page)
        self.assertNotIn('Gardée en famille', page)
        self.assertNotIn('original', page.split('o_funeral_album')[1].split('</section>')[0])

    def test_obituary_without_chosen_photo_has_no_album(self):
        self.chosen.show_on_obituary = False
        page = self.url_open(self.deceased.get_obituary_url()).text
        self.assertNotIn('o_funeral_gallery', page)

    def test_chosen_photo_is_public(self):
        for size in ('miniature', 'grande'):
            response = self.url_open(self._public_path(self.chosen, size))
            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.headers['Content-Type'].startswith('image/'))

    def test_other_addresses_are_not_public(self):
        stranger = self._create('Ailleurs', deceased=self.other_deceased, show_on_obituary=True)
        for path in (
            self._public_path(self.hidden),
            self._public_path(self.chosen, 'original'),
            # A photo chosen for another obituary, not published.
            self._public_path(stranger),
            self._public_path(stranger, deceased=self.other_deceased),
        ):
            self.assertEqual(self.url_open(path).status_code, 404, path)

    def test_unpublished_obituary_publishes_nothing(self):
        self.deceased.obituary_published = False
        self.assertEqual(self.url_open(self._public_path(self.chosen)).status_code, 404)

    def test_removed_photo_is_no_longer_public(self):
        self._publish(self.manager, self.chosen, '0')
        self.assertFalse(self.chosen.show_on_obituary)
        self.assertEqual(self.url_open(self._public_path(self.chosen)).status_code, 404)

    # Choosing

    def test_manager_publishes_a_photo(self):
        response = self._publish(self.manager, self.hidden)
        self.assertIn('paraît sur', response.text)
        self.assertTrue(self.hidden.show_on_obituary)
        self.assertIn('a publié', ' '.join(self.deceased.message_ids.mapped('body')))

    def test_only_the_manager_publishes(self):
        for user in (self.contributor, self.reader):
            self.assertEqual(self._publish(user, self.hidden).status_code, 404)
            self.assertNotIn('/avis"', self.url_open(self.url).text)
        self.assertFalse(self.hidden.show_on_obituary)

    def test_manager_cannot_publish_another_album(self):
        stranger = self._create('Ailleurs', deceased=self.other_deceased)
        self.assertEqual(self._publish(self.manager, stranger).status_code, 404)
        self.assertFalse(stranger.show_on_obituary)

    def test_contributor_cannot_change_a_published_photo(self):
        self.hidden.show_on_obituary = True
        image = self.hidden.image_1920.content
        for path in ('', '/retablir', '/retouche'):
            response = self._post(self.contributor, '/photos/%d%s' % (self.hidden.id, path), caption='Autre')
            self.assertEqual(response.status_code, 404, path)
        self.hidden.invalidate_recordset()
        self.assertEqual(self.hidden.caption, 'Gardée en famille')
        self.assertEqual(self.hidden.image_1920.content, image)
        page = self.url_open(self.url).text
        self.assertNotIn('/photos/%d/retouche' % self.hidden.id, page)
        self.assertIn('/photos/%d/retrait' % self.hidden.id, page)
        # Taking their photo back remains possible.
        self._post(self.contributor, '/photos/%d/retrait' % self.hidden.id)
        self.assertFalse(self.hidden.exists())

    def test_manager_still_edits_a_published_photo(self):
        self._post(self.manager, '/photos/%d' % self.chosen.id, caption='Le chalet')
        self.assertEqual(self.chosen.caption, 'Le chalet')

    # Slideshow

    def test_family_slideshow_shows_the_whole_album(self):
        self._login(self.reader)
        response = self.url_open(self.url + '/diaporama')
        self.assertEqual(response.status_code, 200)
        for photo in (self.chosen, self.hidden):
            self.assertIn('/album/photos/%d/grande' % photo.id, response.text)
        self.assertIn('data-autostart', response.text)
        other = '/my/defunt/%d/album/diaporama' % self.other_deceased.id
        self.assertEqual(self.url_open(other).status_code, 404)

    def test_room_slideshow_is_for_employees(self):
        path = '/ofunero/album/%d/diaporama' % self.deceased.id
        response = self.url_open(path, allow_redirects=False)
        self.assertIn('/web/login', response.headers.get('Location', ''))
        self._login(self.manager)
        self.assertEqual(self.url_open(path).status_code, 404)
        new_test_user(self.env, login='salon', password='salon-password',
                      groups=staff_groups(self.env, 'base.group_user'))
        self.authenticate('salon', 'salon-password')
        response = self.url_open(path)
        self.assertEqual(response.status_code, 200)
        image = '/web/image/ofunero.album.photo/%d/image_1920' % self.hidden.id
        self.assertIn(image, response.text)
        self.assertTrue(self.url_open(image).headers['Content-Type'].startswith('image/'))
        living = '/ofunero/album/%d/diaporama' % self.manager.partner_id.id
        self.assertEqual(self.url_open(living).status_code, 404)
