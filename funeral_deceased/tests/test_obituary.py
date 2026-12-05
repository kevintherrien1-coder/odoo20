import io
from datetime import date, datetime

from PIL import Image

from odoo.exceptions import ValidationError
from odoo.tests import HttpCase, TransactionCase, new_test_user, tagged
from odoo.tools.binary import BinaryBytes

from odoo.addons.funeral_deceased.controllers.obituary import (
    format_date_fr,
    format_time_fr,
)
from odoo.addons.funeral_deceased.tests.common import TRACKER_MARKERS, enable_website_trackers


@tagged('post_install', '-at_install')
class TestObituaryFormat(TransactionCase):

    def test_format_date_fr(self):
        self.assertEqual(format_date_fr(date(2026, 11, 25)), '25 novembre 2026')
        self.assertEqual(format_date_fr(False), '')

    def test_format_time_fr(self):
        self.assertEqual(format_time_fr(datetime(2026, 12, 3, 14, 0)), '14 h')
        self.assertEqual(format_time_fr(datetime(2026, 12, 3, 14, 5)), '14 h 05')


@tagged('post_install', '-at_install')
class TestObituaryPage(HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.deceased = cls.env['ofunero.funeral.case'].create({
            'first_name': 'Jeanne',
            'last_name': 'Tremblay',
            'birth_date': '1942-03-01',
            'death_date': '2026-11-21',
            'obituary_published': True,
            'obituary_html': '<p>Premier paragraphe.</p><p>Second paragraphe.</p>',
        })

    def test_published_page(self):
        response = self.url_open(self.deceased.get_obituary_url())
        self.assertEqual(response.status_code, 200)
        self.assertIn('Jeanne Tremblay', response.text)
        self.assertIn('En souvenir de', response.text)
        self.assertIn('1942 – 2026', response.text)
        self.assertIn('<p>Premier paragraphe.</p>', response.text)
        self.assertIn('<p>Second paragraphe.</p>', response.text)
        # The page uses the website layout (header and footer of the site).
        self.assertIn('id="wrapwrap"', response.text)

    def test_public_page_keeps_the_website_trackers(self):
        # Only private pages leave them out; this also checks the markers.
        enable_website_trackers(self.env)
        response = self.url_open(self.deceased.get_obituary_url())
        for marker in TRACKER_MARKERS:
            self.assertIn(marker, response.text)

    def test_public_portrait_keeps_no_metadata(self):
        # A small portrait is not resized: it must not be served as uploaded.
        exif = Image.Exif()
        exif[0x010F] = 'FuneralCamera'  # Make
        output = io.BytesIO()
        Image.new('RGB', (300, 400), '#7A5C2E').save(output, 'JPEG', exif=exif)
        self.deceased.image_1920 = BinaryBytes(output.getvalue())
        response = self.url_open('/avis-de-deces/%d/photo' % self.deceased.id)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Image.open(io.BytesIO(response.content)).size, (300, 400))
        self.assertNotIn(b'FuneralCamera', response.content)

    def test_obituary_html_is_sanitized(self):
        self.deceased.obituary_html = '<p>Texte</p><script>alert(1)</script>'
        response = self.url_open(self.deceased.get_obituary_url())
        self.assertIn('<p>Texte</p>', response.text)
        self.assertNotIn('alert(1)', response.text)

    def test_obituary_flag(self):
        self.assertTrue(self.deceased.has_obituary)
        self.deceased.obituary_html = '<p><br></p>'
        self.assertFalse(self.deceased.has_obituary)

    def test_custom_heading_label(self):
        self.deceased.heading_label = 'À la mémoire de'
        response = self.url_open(self.deceased.get_obituary_url())
        self.assertIn('À la mémoire de', response.text)

    def test_unpublished_page_is_not_found(self):
        self.deceased.obituary_published = False
        response = self.url_open(self.deceased.get_obituary_url())
        self.assertEqual(response.status_code, 404)

    def test_usual_name_in_heading(self):
        self.deceased.usual_name = 'Jeannette'
        response = self.url_open(self.deceased.get_obituary_url())
        self.assertIn('Jeanne (Jeannette) Tremblay', response.text)

    def test_living_partner_is_not_found(self):
        case = self.env['ofunero.funeral.case'].create({
            'first_name': 'Encore', 'last_name': 'Vivant', 'obituary_published': True,
            'obituary_html': '<p>Texte</p>',
        })
        response = self.url_open(case.get_obituary_url())
        self.assertEqual(response.status_code, 404)

    def test_employee_previews_an_obituary_before_the_death(self):
        case = self.env['ofunero.funeral.case'].create({
            'first_name': 'Encore', 'last_name': 'Vivant', 'obituary_html': '<p>Brouillon</p>',
        })
        self.assertEqual(self.url_open(case.get_obituary_url()).status_code, 404)
        new_test_user(self.env, login='obituary_staff', password='obituary_staff-password', groups='base.group_user')
        self.authenticate('obituary_staff', 'obituary_staff-password')
        response = self.url_open(case.get_obituary_url())
        self.assertEqual(response.status_code, 200)
        self.assertIn('<p>Brouillon</p>', response.text)

    def test_wrong_slug_redirects_to_canonical_url(self):
        response = self.url_open(
            '/avis-de-deces/ancien-nom-%d?condolence=sent' % self.deceased.id,
            allow_redirects=False,
        )
        self.assertEqual(response.status_code, 301)
        self.assertTrue(response.headers['Location'].endswith(
            '%s?condolence=sent' % self.deceased.get_obituary_url()))

    def test_death_before_birth_is_rejected(self):
        with self.assertRaises(ValidationError):
            self.deceased.death_date = '1941-01-01'

    def test_photo_of_unpublished_obituary_is_not_found(self):
        self.deceased.obituary_published = False
        response = self.url_open('/avis-de-deces/%d/photo' % self.deceased.id)
        self.assertEqual(response.status_code, 404)
