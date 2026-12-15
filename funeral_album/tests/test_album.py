import base64
from unittest.mock import patch

from odoo.exceptions import UserError, ValidationError
from odoo.tests import tagged
from odoo.tools.binary import BinaryBytes

from odoo.addons.base.tests.common import BaseCommon

from .common import GPS_TAG, MAKE_TAG, opened, picture

MODEL = 'odoo.addons.funeral_album.models.ofunero_album_photo'
from odoo.addons.funeral_deceased.tests.common import create_funeral_case


@tagged('post_install', '-at_install')
class TestAlbumPhoto(BaseCommon):
    _test_user_groups = ('base.group_user', 'base.group_partner_manager', 'ofunero_roles.group_advisor')

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.deceased = create_funeral_case(cls.env['res.partner'].env, 'Jeanne Tremblay', **{})
        cls.Photo = cls.env['ofunero.album.photo']

    def _add(self, content, **values):
        return self.Photo.create({
            'case_id': self.deceased.id, 'image_1920': BinaryBytes(content), **values,
        })

    def test_metadata_is_removed_and_the_photo_is_upright(self):
        content = picture(exif=True)
        self.assertTrue(opened(BinaryBytes(content)).getexif())
        photo = self._add(content)
        for binary in (photo.original_image, photo.image_1920):
            image = opened(binary)
            exif = image.getexif()
            self.assertNotIn(MAKE_TAG, exif)
            self.assertNotIn(GPS_TAG, exif)
            self.assertFalse(dict(exif))
            self.assertEqual(image.size, (20, 40))

    def test_original_keeps_the_full_resolution(self):
        photo = self._add(picture(size=(3000, 1500)))
        self.assertEqual(opened(photo.original_image).size, (3000, 1500))
        self.assertEqual(opened(photo.image_1920).size, (1920, 960))
        self.assertEqual(opened(photo.image_256).size, (256, 128))

    def test_transparency_is_kept(self):
        photo = self._add(picture(image_format='PNG', mode='RGBA'))
        self.assertEqual(opened(photo.original_image).format, 'PNG')
        self.assertEqual(opened(photo.original_image).mode, 'RGBA')

    def test_upload_from_the_backend_is_cleaned(self):
        photo = self.Photo.create({
            'case_id': self.deceased.id,
            'image_1920': base64.b64encode(picture(exif=True)).decode(),
        })
        self.assertFalse(dict(opened(photo.original_image).getexif()))
        photo.image_1920 = base64.b64encode(picture(size=(10, 10))).decode()
        self.assertEqual(opened(photo.original_image).size, (10, 10))

    def test_caption_leaves_the_photo(self):
        photo = self._add(picture())
        original = photo.original_image.content
        photo.caption = 'Été 1975'
        self.assertEqual(photo.original_image.content, original)
        self.assertEqual(photo.display_name, 'Été 1975')

    def test_files_that_are_not_accepted(self):
        for content in (
            b'Not a picture',
            b'<svg xmlns="http://www.w3.org/2000/svg"/>',
            picture(image_format='GIF'),
            picture()[:100],
            b'\x00\x00\x00\x18ftypheic' + b'\x00' * 20,
            # More than 50 million pixels, in a very small file.
            picture(size=(8000, 7000), image_format='PNG', mode='1'),
        ):
            with self.assertRaises(UserError):
                self._add(content)
        self.assertFalse(self.deceased.album_photo_ids)

    def test_heic_has_its_own_message(self):
        with self.assertRaisesRegex(UserError, 'HEIC'):
            self._add(b'\x00\x00\x00\x18ftypheic' + b'\x00' * 20)

    def test_size_and_count_limits(self):
        with patch(MODEL + '.MAX_PHOTO_SIZE', 100), self.assertRaises(UserError):
            self._add(picture())
        with patch(MODEL + '.MAX_PHOTOS', 2):
            self._add(picture())
            self._add(picture())
            with self.assertRaises(ValidationError), self.env.cr.savepoint():
                self._add(picture())
        self.assertEqual(self.deceased.album_photo_count, 2)

    def test_caption_length(self):
        with self.assertRaises(ValidationError):
            self._add(picture(), caption='x' * 201)
