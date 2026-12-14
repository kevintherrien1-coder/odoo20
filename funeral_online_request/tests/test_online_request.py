from odoo import fields
from odoo.fields import Command
from odoo.tests import HttpCase, tagged


@tagged('post_install', '-at_install')
class TestOnlineRequest(HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        product = cls.env['product.product'].create({
            'name': 'Crémation test demande', 'list_price': 595, 'type': 'service',
            'funeral_item_type': 'service'})
        cls.template = cls.env['sale.order.template'].create({
            'name': 'Forfait Demande Ylang', 'is_prearrangement_offer': True,
            'sale_order_template_line_ids': [Command.create({'product_id': product.id})]})

    def _post_quote(self, **extra):
        self.authenticate(None, None)
        data = {
            'csrf_token': self.csrf_token(),
            'case_type': 'at_need',
            'requester_first_name': 'Odile',
            'requester_last_name': 'Ylangier',
            'requester_email': 'odile.ylangier@example.com',
            'requester_phone': '418 555-0142',
            'person_first_name': 'Marcel',
            'person_last_name': 'Ylangier',
            'message': 'Crémation avec une courte exposition, environ 40 personnes.',
            'consent': '1',
        }
        data.update(extra)
        data = {key: value for key, value in data.items() if value is not None}
        return self.url_open('/soumission', data=data)

    def _post_package(self):
        self.authenticate(None, None)
        return self.url_open('/prearrangement/%d' % self.template.id, data={
            'csrf_token': self.csrf_token(),
            'beneficiary_first_name': 'Yvon',
            'beneficiary_last_name': 'Ylangier',
            'beneficiary_birth_date': '1951-03-02',
            'beneficiary_email': 'yvon.ylangier@example.com',
            'beneficiary_phone': '418 555-0143',
            'buyer_is_beneficiary': '1',
            'consent': '1',
        })

    def _cases(self):
        return self.env['ofunero.funeral.case'].search([('responsible_partner_id.last_name', '=', 'Ylangier')])

    def _receipts(self, partner):
        return self.env['mail.mail'].search([
            ('recipient_ids', 'in', partner.ids), ('subject', '=', 'Nous avons bien reçu votre demande')])

    def _sign_in(self, partner):
        user = partner.user_ids
        user.password = 'Ylangier-demande-2026'
        self.authenticate(user.login, 'Ylangier-demande-2026')

    def test_quote_request_creates_case_and_portal_access(self):
        response = self._post_quote()
        self.assertEqual(response.status_code, 200)
        self.assertIn('Merci, votre demande est envoyée', response.text)
        case = self._cases()
        self.assertEqual(len(case), 1)
        self.assertEqual(case.case_type, 'at_need')
        self.assertEqual(case.online_request_kind, 'quote')
        self.assertEqual(case.partner_id.name, 'Marcel Ylangier')
        self.assertIn('40 personnes', case.online_request_message)
        self.assertFalse(case.user_id)
        self.assertTrue(case.activity_ids)
        requester = case.responsible_partner_id
        self.assertTrue(requester.user_ids.share, "A portal account, not an employee's.")
        receipt = self._receipts(requester)
        self.assertEqual(len(receipt), 1)
        self.assertIn('Suivre ma demande', receipt.body_html)
        self.assertIn('signup', receipt.body_html)

    def test_invalid_quote_requests_create_nothing(self):
        self.assertIn('Vérifiez les champs en rouge', self._post_quote(message='').text)
        self._post_quote(case_type='autre')
        self._post_quote(requester_email='pas-un-courriel')
        # Only a pre-arrangement can be for oneself: a death needs the name.
        self._post_quote(for_myself='1', person_first_name='', person_last_name='')
        self._post_quote(consent=None)
        self._post_quote(website_url='http://spam.example.com')  # honeypot
        self.assertFalse(self._cases())

    def test_quote_for_myself(self):
        self._post_quote(case_type='prearrangement', for_myself='1', person_first_name='', person_last_name='')
        case = self._cases()
        self.assertEqual(case.case_type, 'prearrangement')
        self.assertEqual(case.partner_id, case.responsible_partner_id)

    def test_existing_login_gets_no_new_account(self):
        employee = self.env['res.users'].create({
            'name': 'Odile Employée', 'login': 'odile.ylangier@example.com', 'email': 'autre@example.com'})
        self._post_quote()
        requester = self._cases().responsible_partner_id
        self.assertFalse(requester.user_ids)
        self.assertNotEqual(requester, employee.partner_id)
        receipt = self._receipts(requester)
        self.assertEqual(len(receipt), 1)
        self.assertNotIn('Suivre ma demande', receipt.body_html)

    def test_portal_follows_the_contract(self):
        self._post_package()
        case = self._cases()
        self.assertEqual(case.online_request_kind, 'package')
        buyer = case.responsible_partner_id
        order = case.sale_order_ids
        self._sign_in(buyer)
        page = self.url_open('/my/demandes').text
        self.assertIn('Forfait Demande Ylang', page)
        self.assertIn('Demande reçue', page)
        self.assertNotIn('/my/contrat/%d' % order.id, page)

        order.seller_signed_on = fields.Datetime.now()
        page = self.url_open('/my/demandes').text
        self.assertIn('Votre contrat est prêt à signer', page)
        self.assertIn('/my/contrat/%d' % order.id, page)

    def test_portal_shows_only_own_requests(self):
        self._post_package()
        self._post_quote()
        quote_requester = self._cases().filtered(lambda case: case.online_request_kind == 'quote').responsible_partner_id
        self._sign_in(quote_requester)
        page = self.url_open('/my/demandes').text
        self.assertIn('Soumission', page)
        self.assertNotIn('Forfait Demande Ylang', page)
