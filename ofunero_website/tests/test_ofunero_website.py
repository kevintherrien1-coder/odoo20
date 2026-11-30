from odoo.tests import HttpCase, tagged


@tagged('post_install', '-at_install')
class TestOfuneroWebsite(HttpCase):

    def test_public_pages(self):
        pages = {
            '/': "L'Odoo des maisons funéraires",
            '/services': 'Boutique de sympathie',
            '/a-propos': 'Pourquoi Ofunero',
            '/demo': 'ofunero_demo_form',
            '/demo-merci': 'Votre demande est bien reçue',
        }
        for url, expected in pages.items():
            with self.subTest(url=url):
                response = self.url_open(url)
                self.assertEqual(response.status_code, 200)
                self.assertIn(expected, response.text)

    def test_menus(self):
        website = self.env.ref('base.default_website')
        urls = website.menu_id.child_id.mapped('url')
        for url in ('/services', '/a-propos', '/demo'):
            self.assertIn(url, urls)

    def test_demo_form_creates_lead(self):
        self.authenticate(None, None)
        response = self.url_open('/website/form/crm.lead', data={
            'name': 'Demande de démo (site Ofunero)',
            'contact_name': 'Jeanne Tremblay',
            'partner_name': 'Coopérative funéraire test',
            'email_from': 'jeanne@example.com',
            'phone': '819 555-0100',
            'description': "L'espace famille",
            'Type de maison': 'Coopérative',
            'csrf_token': self.csrf_token(),
        })
        lead = self.env['crm.lead'].browse(response.json().get('id'))
        self.assertTrue(lead.exists())
        self.assertEqual(lead.partner_name, 'Coopérative funéraire test')
        self.assertIn("L'espace famille", lead.description)
        self.assertIn('Coopérative', lead.description)
