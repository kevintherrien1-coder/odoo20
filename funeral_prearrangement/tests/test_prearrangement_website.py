from unittest.mock import patch

from odoo.fields import Command
from odoo.tests import HttpCase, tagged

from odoo.addons.funeral_prearrangement.controllers import main as controller


@tagged('post_install', '-at_install')
class TestPrearrangementWebsite(HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        product = cls.env['product.product'].create({
            'name': 'Crémation test web', 'list_price': 595, 'type': 'service',
            'funeral_item_type': 'service'})
        cls.option = cls.env['product.product'].create({
            'name': 'Option test web', 'list_price': 99, 'type': 'service',
            'funeral_item_type': 'service'})
        lines = [
            Command.create({'product_id': product.id, 'sequence': 1}),
            Command.create({'display_type': 'line_section', 'name': 'Options', 'sequence': 2,
                            'is_optional': True}),
            Command.create({'product_id': cls.option.id, 'sequence': 3}),
        ]
        cls.template = cls.env['sale.order.template'].create({
            'name': 'Forfait Web Zéphyr', 'is_prearrangement_offer': True,
            'sale_order_template_line_ids': lines})
        cls.hidden = cls.env['sale.order.template'].create({
            'name': 'Forfait Interne Caché', 'is_prearrangement_offer': False,
            'sale_order_template_line_ids': [Command.create({'product_id': product.id})]})
        cls.option_line = cls.template.sale_order_template_line_ids.filtered(
            lambda line: line.product_id == cls.option)

    def _post(self, template, **extra):
        self.authenticate(None, None)
        data = {
            'csrf_token': self.csrf_token(),
            'beneficiary_first_name': 'Gaston',
            'beneficiary_last_name': 'Zéphyrin',
            'beneficiary_birth_date': '1949-07-14',
            'beneficiary_email': 'gaston@example.com',
            'beneficiary_phone': '418 555-0199',
            'buyer_is_beneficiary': '1',
            'wishes': 'Une chanson de Félix',
            'consent': '1',
            'option_%d' % self.option_line.id: '1',
        }
        data.update(extra)
        data = {key: value for key, value in data.items() if value is not None}
        return self.url_open('/prearrangement/%d' % template.id, data=data)

    def _cases(self):
        return self.env['ofunero.funeral.case'].search([('partner_id.last_name', '=', 'Zéphyrin')])

    def test_offers_page_lists_only_offered_packages(self):
        response = self.url_open('/prearrangement')
        self.assertEqual(response.status_code, 200)
        self.assertIn('Forfait Web Zéphyr', response.text)
        self.assertNotIn('Forfait Interne Caché', response.text)
        self.assertEqual(self.url_open('/prearrangement/%d' % self.hidden.id).status_code, 404)

    def test_valid_request_creates_case(self):
        response = self._post(self.template)
        self.assertEqual(response.status_code, 200)
        self.assertIn('Merci, votre demande est envoyée', response.text)
        case = self._cases()
        self.assertEqual(len(case), 1)
        self.assertEqual(case.case_type, 'prearrangement')
        order = case.sudo().sale_order_ids
        self.assertEqual(order.state, 'draft')
        self.assertIn(self.option, order.order_line.product_id)

    def test_invalid_requests_create_nothing(self):
        response = self._post(self.template, consent=None)
        self.assertIn('Vérifiez les champs en rouge', response.text)
        self._post(self.template, beneficiary_email='pas-un-courriel')
        self._post(self.template, beneficiary_birth_date='2999-01-01')
        self._post(self.template, buyer_is_beneficiary=None)  # buyer fields missing
        self._post(self.template, website_url='http://spam.example.com')  # honeypot
        self.assertFalse(self._cases())
        self.assertEqual(self._post(self.hidden).status_code, 404)
        self.assertFalse(self._cases())

    def _orders(self, email='gaston@example.com'):
        return self.env['sale.order'].search([('partner_id.email', '=', email), ('is_prearrangement', '=', True)])

    def test_same_address_is_slowed_down(self):
        for _index in range(controller.REQUESTS_PER_EMAIL_PER_DAY):
            self.assertIn('Merci, votre demande est envoyée', self._post(self.template).text)
        response = self._post(self.template)
        self.assertIn('Nous avons déjà reçu plusieurs demandes', response.text)
        self.assertEqual(len(self._orders()), controller.REQUESTS_PER_EMAIL_PER_DAY)

    def test_website_requests_are_capped_per_hour(self):
        self._post(self.template)
        with patch.object(controller, 'PUBLIC_REQUESTS_PER_HOUR', 1):
            response = self._post(self.template, beneficiary_email='autre@example.com')
        self.assertIn('Nous avons déjà reçu plusieurs demandes', response.text)
        self.assertFalse(self._orders('autre@example.com'))

    def test_request_reuses_existing_contact(self):
        contact = self.env['res.partner'].create({
            'first_name': 'Gaston', 'last_name': 'Zéphyrin', 'email': 'Gaston@Example.com',
            'phone': '819 555-0100'})
        self._post(self.template)
        self._post(self.template, beneficiary_first_name='GASTON', beneficiary_street='12 rue des Pins')
        # A person has a single case: the second request adds a quotation to it.
        case = self._cases()
        self.assertEqual(len(case), 1)
        self.assertEqual(case.partner_id, contact)
        self.assertEqual(case.responsible_partner_id, contact)
        self.assertEqual(len(case.sudo().sale_order_ids), 2)
        # Known values are kept, missing ones are filled.
        self.assertEqual(contact.phone, '819 555-0100')
        self.assertEqual(contact.street, '12 rue des Pins')
        self.assertEqual(str(contact.birth_date), '1949-07-14')

    def test_request_never_lands_on_another_person(self):
        homonym = self.env['res.partner'].create({
            'first_name': 'Gaston', 'last_name': 'Zéphyrin', 'email': 'gaston@example.com',
            'birth_date': '1950-01-01'})
        other = self.env['res.partner'].create({
            'first_name': 'Rita', 'last_name': 'Zéphyrin', 'email': 'gaston@example.com'})
        self._post(self.template)
        case = self._cases()
        self.assertEqual(len(case), 1)
        self.assertNotIn(case.partner_id, homonym | other)

    def test_request_never_lands_on_an_at_need_case(self):
        contact = self.env['res.partner'].create({
            'first_name': 'Gaston', 'last_name': 'Zéphyrin', 'email': 'gaston@example.com'})
        self.env['ofunero.funeral.case'].create({'partner_id': contact.id, 'case_type': 'at_need'})
        self._post(self.template)
        case = self._cases().filtered(lambda case: case.case_type == 'prearrangement')
        self.assertEqual(len(case), 1)
        self.assertNotEqual(case.partner_id, contact)
