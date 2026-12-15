import base64

from odoo.exceptions import UserError
from odoo.fields import Command
from odoo.tests import HttpCase, new_test_user, tagged
from odoo.tools import mute_logger

from odoo.addons.funeral_deceased.tests.common import EMPLOYEE_ROLE, create_funeral_case, staff_groups

# A 1x1 white PNG, as the signature pad sends it (base64, without the data: prefix).
SIGNATURE = (
    'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8/x8AAwMCAO+ip1sAAAAASUVORK5CYII='
)


@tagged('post_install', '-at_install')
class TestContractSign(HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env.company.email = 'salon@example.com'
        cls.buyer_user = new_test_user(
            cls.env, login='acheteur', password='acheteur-password', groups='base.group_portal',
            name='Jean Acheteur', email='jean@example.com')
        cls.buyer = cls.buyer_user.partner_id
        cls.relative_user = new_test_user(
            cls.env, login='proche', password='proche-password', groups='base.group_portal',
            name='Marie Proche', email='marie@example.com')
        cls.salesman = new_test_user(
            cls.env, login='conseiller', password='conseiller-password',
            groups='sales_team.group_sale_salesman_all_leads', name='Conseiller Test')
        Product = cls.env['product.product']
        cls.service = Product.create({
            'name': 'Transfert test', 'list_price': 1000, 'type': 'service', 'funeral_item_type': 'service',
            'taxes_id': [Command.clear()],
        })
        cls.good = Product.create({
            'name': 'Urne test', 'list_price': 500, 'type': 'service', 'funeral_item_type': 'good',
            'taxes_id': [Command.clear()],
        })
        # Pre-arrangement: the beneficiary is alive; the buyer is a relative.
        cls.pre_case = create_funeral_case(
            cls.env, 'Huguette Prévoyante', death_date=False, case_type='prearrangement',
            responsible_partner_id=cls.buyer.id)
        cls.pre_order = cls._create_order(cls.pre_case, is_prearrangement=True)
        # At need: the deceased, the respondent signs.
        cls.at_need_case = create_funeral_case(
            cls.env, 'Paul Défunt', responsible_partner_id=cls.buyer.id)
        cls.at_need_order = cls._create_order(cls.at_need_case)
        Member = cls.env['ofunero.family.member']
        for case in (cls.pre_case, cls.at_need_case):
            Member.create({'case_id': case.id, 'partner_id': cls.buyer.id, 'relation': 'child',
                           'portal_role': 'manager'})
            Member.create({'case_id': case.id, 'partner_id': cls.relative_user.partner_id.id,
                           'relation': 'child', 'portal_role': 'reader'})

    @classmethod
    def _create_order(cls, case, **values):
        return cls.env['sale.order'].create({
            'note': '<p>Conditions écrites au contrat.</p>',
            'partner_id': cls.buyer.id,
            'case_id': case.id,
            'require_signature': True,
            'order_line': [
                Command.create({'product_id': cls.service.id}),
                Command.create({'product_id': cls.good.id}),
            ],
            **values,
        })

    def _seller_sign(self, order):
        order.with_user(self.salesman)._sign_as_seller('Conseiller Test', SIGNATURE)

    def _url(self, order, suffix=''):
        return '/my/contrat/%d%s' % (order.id, suffix)

    def _post(self, order, suffix, **data):
        return self.url_open(self._url(order, suffix), data={'csrf_token': self.csrf_token(), **data})

    def _sign_online(self, order, waive_copy=True):
        """The buyer goes through every screen, signed in."""
        self.authenticate('acheteur', 'acheteur-password')
        self._post(order, '/consentement', choix='oui', email='jean.copie@example.com')
        if order.is_prearrangement:
            if waive_copy:
                self._post(order, '/copie', choix='aucune')
                self.make_jsonrpc_request(self._url(order, '/renonciation'), {'name': 'Jean', 'signature': SIGNATURE})
            else:
                self._post(order, '/copie', choix='personne', name='Luc Confiance', street='1 rue Test',
                           city='Sherbrooke', zip='J1H 1A1')
        return self.make_jsonrpc_request(self._url(order, '/signer'), {'name': 'Jean Acheteur', 'signature': SIGNATURE})

    # The funeral home signs first (LPC art. 27)

    def test_seller_signs_before_sending(self):
        with self.assertRaises(UserError):
            self.pre_order.with_user(self.salesman).action_quotation_send()
        self.assertEqual(self.pre_order.contract_sign_state, 'seller')
        self.assertFalse(self.pre_order._has_to_be_signed())
        self._seller_sign(self.pre_order)
        self.assertEqual(self.pre_order.contract_sign_state, 'buyer')
        self.assertTrue(self.pre_order.concluded_off_premises, "Signed online: off premises (art. 10).")
        self.assertTrue(self.pre_order._has_to_be_signed())
        self.pre_order.with_user(self.salesman).action_quotation_send()

    def test_terms_behind_a_link_are_refused(self):
        self.at_need_order.note = '<p>Conditions : <a href="https://example.com/terms">ici</a></p>'
        with self.assertRaises(UserError):
            self._seller_sign(self.at_need_order)

    def test_change_after_seller_signature_needs_new_signature(self):
        self._seller_sign(self.at_need_order)
        self.at_need_order.write({'order_line': [Command.update(self.at_need_order.order_line[0].id, {'price_unit': 900})]})
        self.assertFalse(self.at_need_order.seller_signed_on)
        self.assertEqual(self.at_need_order.contract_sign_state, 'seller')

    def test_portal_url_leads_to_the_contract_screens(self):
        self.assertEqual(self.pre_order.access_url, self._url(self.pre_order))
        self._seller_sign(self.pre_order)
        response = self.url_open('/my/orders/%d?access_token=%s' % (self.pre_order.id, self.pre_order._portal_ensure_token()))
        self.assertIn(self._url(self.pre_order), response.url)

    def test_standard_accept_route_is_refused(self):
        self._seller_sign(self.pre_order)
        token = self.pre_order._portal_ensure_token()
        result = self.make_jsonrpc_request('/my/orders/%d/accept' % self.pre_order.id,
                                           {'access_token': token, 'name': 'X', 'signature': SIGNATURE})
        self.assertIn('error', result)
        self.assertFalse(self.pre_order.signature)

    # Only the buyer signs

    def test_buyer_signs_a_prearrangement(self):
        self._seller_sign(self.pre_order)
        result = self._sign_online(self.pre_order)
        self.assertEqual(result.get('redirect_url'), self._url(self.pre_order))
        order = self.pre_order
        self.assertEqual(order.state, 'sale')
        self.assertEqual(order.signed_by, 'Jean Acheteur')
        self.assertTrue(order.electronic_consent_date)
        self.assertTrue(order.copy_waived)
        self.assertTrue(order.copy_waiver_signature, "Art. 6: the waiver has its own signature.")
        self.assertTrue(order.signed_attachment_id)
        self.assertEqual(len(order.signed_pdf_checksum), 64)
        self.assertTrue(order.double_sent_date)
        mail = self.env['mail.mail'].sudo().search([('email_to', '=', 'jean.copie@example.com')])
        self.assertEqual(len(mail), 1, "LPC art. 32: the double goes to the address the buyer gave.")
        self.assertIn(order.signed_attachment_id.name, mail.attachment_ids.mapped('name'))
        account = order.trust_account_ids
        self.assertEqual(account.state, 'cooling_off')
        self.assertEqual(account.copy_received_date, order.double_sent_date.date())
        self.assertFalse(order._has_to_be_paid(), "Art. 12: no payment during the 30 days.")
        page = self.url_open(self._url(order)).text
        self.assertIn('Votre contrat est signé', page)
        self.assertIn('Mettre fin à mon contrat', page)

    def test_buyer_designates_the_copy_recipient(self):
        self._seller_sign(self.pre_order)
        self._sign_online(self.pre_order, waive_copy=False)
        self.assertEqual(self.pre_order.copy_recipient_id.name, 'Luc Confiance')
        self.assertFalse(self.pre_order.copy_waived)
        self.assertEqual(self.pre_order.state, 'sale')

    def test_buyer_cannot_skip_a_step(self):
        self._seller_sign(self.pre_order)
        self.authenticate('acheteur', 'acheteur-password')
        result = self.make_jsonrpc_request(self._url(self.pre_order, '/signer'),
                                           {'name': 'Jean', 'signature': SIGNATURE})
        self.assertIn('error', result)
        self.assertFalse(self.pre_order.signature)

    def _set_relative_role(self, case, role):
        self.env['ofunero.family.member'].search([
            ('case_id', '=', case.id), ('partner_id', '=', self.relative_user.partner_id.id),
        ]).portal_role = role

    def test_relative_sees_but_cannot_sign(self):
        # A manager of the family space who is not the buyer reads the contract.
        self._set_relative_role(self.at_need_case, 'manager')
        self._seller_sign(self.at_need_order)
        self.authenticate('proche', 'proche-password')
        page = self.url_open(self._url(self.at_need_order)).text
        self.assertIn('Seul', page)
        self.assertNotIn('Lire le contrat', page)
        with mute_logger('odoo.http'):
            response = self._post(self.at_need_order, '/consentement', choix='oui', email='marie@example.com')
        self.assertEqual(response.status_code, 404)
        with mute_logger('odoo.http'), self.assertRaises(Exception):
            self.make_jsonrpc_request(self._url(self.at_need_order, '/signer'),
                                      {'name': 'Marie', 'signature': SIGNATURE})
        self.assertFalse(self.at_need_order.signature)

    def test_reader_of_the_family_space_does_not_see_the_contract(self):
        self._seller_sign(self.at_need_order)
        self.authenticate('proche', 'proche-password')
        with mute_logger('odoo.http'):
            self.assertEqual(self.url_open(self._url(self.at_need_order)).status_code, 404)
        family = self.url_open('/my/defunt/%d' % self.at_need_case.id).text
        self.assertNotIn(self._url(self.at_need_order), family)

    def test_staff_preview_needs_the_family_papers(self):
        self._seller_sign(self.at_need_order)
        new_test_user(self.env, login='salon_conseil', password='salon_conseil-password',
                      groups=staff_groups(self.env, 'base.group_user'))
        self.authenticate('salon_conseil', 'salon_conseil-password')
        self.assertEqual(self.url_open(self._url(self.at_need_order)).status_code, 200)
        if self.env.ref(EMPLOYEE_ROLE, raise_if_not_found=False):
            new_test_user(self.env, login='salon_aide', password='salon_aide-password',
                          groups=staff_groups(self.env, 'base.group_user', EMPLOYEE_ROLE))
            self.authenticate('salon_aide', 'salon_aide-password')
            with mute_logger('odoo.http'):
                self.assertEqual(self.url_open(self._url(self.at_need_order)).status_code, 404)

    def test_stranger_gets_not_found(self):
        self._seller_sign(self.at_need_order)
        with mute_logger('odoo.http'):
            response = self.url_open(self._url(self.at_need_order))
        self.assertEqual(response.status_code, 404)

    def test_emailed_link_lets_the_buyer_sign_without_account(self):
        self._seller_sign(self.at_need_order)
        token = self.at_need_order._portal_ensure_token()
        response = self.url_open(self._url(self.at_need_order) + '?access_token=%s' % token)
        self.assertNotIn('access_token', response.url, "The token leaves the address bar.")
        self.assertIn('Votre contrat est prêt', response.text)
        self.authenticate(None, None)
        self.url_open(self._url(self.at_need_order) + '?access_token=%s' % token)
        self._post(self.at_need_order, '/consentement', choix='oui', email='jean@example.com')
        self.make_jsonrpc_request(self._url(self.at_need_order, '/signer'),
                                  {'name': 'Jean Acheteur', 'signature': SIGNATURE})
        self.assertEqual(self.at_need_order.state, 'sale')

    def test_family_space_shows_the_contract_to_its_buyer_only(self):
        self._seller_sign(self.at_need_order)
        self.authenticate('acheteur', 'acheteur-password')
        self.assertIn('Lire et signer le contrat', self.url_open('/my/defunt/%d' % self.at_need_case.id).text)
        self.authenticate('proche', 'proche-password')
        self.assertNotIn('Lire et signer le contrat', self.url_open('/my/defunt/%d' % self.at_need_case.id).text)

    def test_contract_does_not_hide_the_declaration(self):
        """Every thing waiting for the family shows on the home screen, in order."""
        self._seller_sign(self.at_need_order)
        self.authenticate('acheteur', 'acheteur-password')
        home = self.url_open('/my/defunt/%d' % self.at_need_case.id).text
        self.assertIn('2 choses vous attendent', home)
        self.assertIn('Remplir la déclaration de décès', home)
        self.assertLess(home.index('Lire et signer le contrat'), home.index('Remplir la déclaration de décès'))

    # Before concluding: paper, correction, refusal

    def test_buyer_prefers_paper(self):
        self._seller_sign(self.at_need_order)
        self.authenticate('acheteur', 'acheteur-password')
        self._post(self.at_need_order, '/consentement', choix='papier')
        self.assertEqual(self.at_need_order.contract_sign_state, 'paper')
        self.assertTrue(self.at_need_order.activity_ids)

    def test_buyer_asks_for_a_correction_then_refuses(self):
        self._seller_sign(self.at_need_order)
        self.authenticate('acheteur', 'acheteur-password')
        self._post(self.at_need_order, '/correction', texte="L'urne n'est pas la bonne.")
        self.assertEqual(self.at_need_order.correction_request, "L'urne n'est pas la bonne.")
        self._post(self.at_need_order, '/refus', texte='')
        self.assertEqual(self.at_need_order.state, 'cancel')

    # After the signature

    def test_buyer_ends_the_prearrangement_by_a_written_notice(self):
        self._seller_sign(self.pre_order)
        self._sign_online(self.pre_order)
        self.assertIn('sans frais', self.url_open(self._url(self.pre_order, '?etape=fin')).text)
        self._post(self.pre_order, '/fin', texte='Changement de plans.')
        order = self.pre_order
        self.assertTrue(order.resolution_notice_date)
        self.assertEqual(order.contract_sign_state, 'resolved')
        account = order.trust_account_ids
        self.assertEqual(account.state, 'resolved')
        self.assertEqual(account.resolution_type, 'free')
        self.assertTrue(self.env['mail.mail'].sudo().search([
            ('email_to', 'ilike', 'salon@example.com'), ('subject', 'ilike', 'Avis de résolution')]))

    def test_at_need_contract_has_its_mentions_and_no_resolution(self):
        self._seller_sign(self.at_need_order)
        self._sign_online(self.at_need_order)
        self.assertFalse(self.at_need_order._can_send_resolution_notice())
        html = self.env['ir.actions.report']._render_qweb_html(
            'sale.action_report_saleorder', self.at_need_order.ids)[0].decode()
        self.assertIn('Contrat de services funéraires', html)
        self.assertIn('liste à jour du prix', html)
        self.assertIn('o_funeral_contract_page', html)
        self.assertIn('Pour le vendeur', html)
        french = self.env['res.lang'].search([('code', '=like', 'fr%'), ('active', '=', True)], limit=1)
        if french:
            self.buyer.lang = 'en_US'
            self.assertTrue(self.at_need_order._get_contract_lang().startswith('fr'), "LPC art. 26: in French.")

    # On the spot, on the funeral home's device

    def test_buyer_signs_on_the_spot(self):
        order = self.at_need_order
        with self.assertRaises(UserError, msg="The funeral home signs first (LPC art. 27)."):
            order.with_user(self.salesman).action_open_onsite_sign()
        self._seller_sign(order)
        action = order.with_user(self.salesman).action_open_onsite_sign()
        self.assertEqual(action['url'], self._url(order, '/sur-place'))
        self.authenticate('conseiller', 'conseiller-password')
        response = self.url_open(action['url'])
        self.assertTrue(response.url.endswith(self._url(order)))
        self.assertIn('Signature sur place', response.text)
        self.assertIn('Votre contrat est prêt', response.text)
        # The same steps as online: the buyer consents to the electronic form first.
        result = self.make_jsonrpc_request(self._url(order, '/signer'), {'name': 'Jean Acheteur', 'signature': SIGNATURE})
        self.assertIn('error', result)
        self._post(order, '/consentement', choix='oui', email='jean@example.com')
        self.make_jsonrpc_request(self._url(order, '/signer'), {'name': 'Jean Acheteur', 'signature': SIGNATURE})
        self.assertEqual(order.state, 'sale')
        self.assertEqual(order.buyer_signed_on_site_by, self.salesman)
        self.assertTrue(order.double_sent_date)
        self.assertIn('rendre l', self.url_open(self._url(order)).text)
        response = self.url_open(self._url(order, '/telecharger'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers['Content-Type'], 'application/pdf')
        self.assertIn('attachment', response.headers['Content-Disposition'])
        # The device goes back to the employee: it no longer acts as the buyer.
        response = self.url_open(self._url(order, '/sur-place/fin'), allow_redirects=False)
        self.assertIn('/odoo/sale.order/%d' % order.id, response.headers['Location'])
        with mute_logger('odoo.http'):
            response = self.url_open(self._url(order, '/telecharger'))
        self.assertEqual(response.status_code, 404)

    def test_only_the_funeral_home_opens_the_spot_signature(self):
        self._seller_sign(self.at_need_order)
        self.authenticate('proche', 'proche-password')
        with mute_logger('odoo.http'):
            response = self.url_open(self._url(self.at_need_order, '/sur-place'))
        self.assertEqual(response.status_code, 404)
        with mute_logger('odoo.http'):
            response = self._post(self.at_need_order, '/consentement', choix='oui', email='marie@example.com')
        self.assertEqual(response.status_code, 404)
