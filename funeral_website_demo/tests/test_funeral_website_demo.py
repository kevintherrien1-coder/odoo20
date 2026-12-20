from odoo.tests import HttpCase, tagged


@tagged('post_install', '-at_install')
class TestFuneralWebsiteDemo(HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Case = cls.env['ofunero.funeral.case']
        cls.published = Case.create({
            'first_name': 'Gisèle',
            'last_name': 'Côté-Lafleur',
            'birth_date': '1938-05-02',
            'death_date': '2026-11-30',
            'obituary_published': True,
        })
        cls.draft = Case.create({
            'first_name': 'Rosaire',
            'last_name': 'Brouillon-Caché',
            'death_date': '2026-11-29',
            'obituary_published': False,
        })
        cls.alive = Case.create({
            'first_name': 'Marcel',
            'last_name': 'Vivant-Encore',
            'obituary_published': True,
        })

    def test_public_pages(self):
        pages = {
            '/': 'Honorer une vie',
            '/services': 'Préarrangements',
            '/prearrangement': 'Crémation directe',
            '/a-propos': 'Notre histoire',
            '/nous-joindre': 'ts_contact_form',
            '/nous-joindre/merci': 'Merci de nous avoir écrit',
            '/avis-de-deces': 'Avis de décès',
        }
        for url, expected in pages.items():
            with self.subTest(url=url):
                response = self.url_open(url)
                self.assertEqual(response.status_code, 200)
                self.assertIn(expected, response.text)

    def test_obituary_list_shows_only_published(self):
        response = self.url_open('/avis-de-deces')
        self.assertIn('Côté-Lafleur', response.text)
        self.assertIn(self.published.get_obituary_url(), response.text)
        self.assertNotIn('Brouillon-Caché', response.text)
        self.assertNotIn('Vivant-Encore', response.text)

    def test_obituary_list_search(self):
        response = self.url_open('/avis-de-deces?search=Gisèle')
        self.assertIn('Côté-Lafleur', response.text)
        response = self.url_open('/avis-de-deces?search=Brouillon')
        self.assertNotIn('Brouillon-Caché', response.text)

    def test_homepage_lists_latest_obituaries(self):
        response = self.url_open('/')
        self.assertIn('Côté-Lafleur', response.text)
        self.assertNotIn('Brouillon-Caché', response.text)

    def test_menus(self):
        website = self.env.ref('base.default_website')
        urls = website.menu_id.child_id.mapped('url')
        for url in ('/avis-de-deces', '/services', '/a-propos', '/nous-joindre'):
            self.assertIn(url, urls)

    def test_new_reception_screen_shows_the_demo_images(self):
        screen = self.env['ofunero.screen'].create({
            'name': 'Écran ajouté', 'state': 'paired', 'screen_type': 'promo'})
        slides = self.url_open('/ecran/%s/etat' % screen.token).json()['slides']
        for name in ('screen_image_prearrangement', 'screen_image_obituaries'):
            image = self.env.ref('funeral_website_demo.' + name)
            self.assertTrue([slide for slide in slides if '/promo/%d?' % image.id in slide['url']], name)

    def test_logo(self):
        response = self.url_open('/')
        self.assertIn('/funeral_website_demo/static/src/img/logo.png', response.text)
        self.assertIn('/funeral_website_demo/static/src/img/logo_light.png', response.text)
        self.assertIn('/funeral_website_demo/static/src/img/emblem.png', response.text)
        self.assertEqual(self.url_open('/funeral_website_demo/static/src/img/logo.png').status_code, 200)
        self.assertTrue(self.env.ref('base.main_company').logo)
