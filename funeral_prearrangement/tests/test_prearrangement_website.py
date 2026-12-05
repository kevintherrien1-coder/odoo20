from odoo.fields import Command
from odoo.tests import HttpCase, tagged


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
