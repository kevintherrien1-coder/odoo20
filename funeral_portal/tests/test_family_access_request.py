from odoo.exceptions import AccessError, UserError
from odoo.tests import HttpCase, new_test_user, tagged
from odoo.tools import mute_logger

from odoo.addons.funeral_deceased.tests.common import staff_groups
from odoo.addons.funeral_portal.models.ofunero_family_access_request import MAX_PENDING_REQUESTS

from .common import FamilyCommon


@tagged('post_install', '-at_install')
class TestFamilyAccessRequest(FamilyCommon, HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._create_family_records()
        cls.manager, cls.manager_member = cls._create_portal_relative('manon', 'manager')
        cls.helper, cls.helper_member = cls._create_portal_relative('carl', 'contributor')
        cls.Request = cls.env['ofunero.family.access.request']
        cls.url = cls.deceased._get_access_request_path()
        cls.family_url = '/my/defunt/%d' % cls.deceased.id

    def _ask(self, url=None, **values):
        self.authenticate(None, None)
        return self.url_open(url or self.url, data={
            'csrf_token': self.csrf_token(),
            'first_name': 'Sophie', 'last_name': 'Roy', 'email': 'Sophie@Example.com',
            'relation': 'grandchild', 'message': 'J\'ai des photos du chalet.',
            **values,
        })

    def _requests(self):
        return self.Request.search([('case_id', '=', self.deceased.id)])

    def _create_request(self, email='sophie@example.com'):
        return self.Request.create({
            'case_id': self.deceased.id, 'first_name': 'Sophie', 'last_name': 'Roy',
            'email': email, 'relation': 'grandchild',
        })

    # The public page

    def test_page_needs_the_key_and_a_death(self):
        self.assertEqual(self.url_open(self.url).status_code, 200)
        wrong = self.url[:-4] + 'abcd'
        self.assertEqual(self.url_open(wrong).status_code, 404)
        other = '/defunt/%d/demande-acces/%s' % (
            self.other_deceased.id, self.deceased.access_request_token)
        self.assertEqual(self.url_open(other).status_code, 404)
        # Without a published obituary too.
        self.assertFalse(self.deceased.obituary_published)
        self.assertEqual(self.url_open(self.url).status_code, 200)
        self.deceased.partner_id.death_date = False
        self.assertEqual(self.url_open(self.url).status_code, 404)

    def test_new_key_replaces_the_old_one(self):
        self.deceased.action_renew_access_request_token()
        self.assertEqual(self.url_open(self.url).status_code, 404)
        self.assertEqual(self.url_open(self.deceased._get_access_request_path()).status_code, 200)

    def test_page_is_private(self):
        page = self.url_open(self.url)
        self.assertEqual(page.headers['Referrer-Policy'], 'no-referrer')
        self.assertIn('noindex', page.headers['X-Robots-Tag'])
        self.assertIn('Jeanne', page.text)

    def test_request_is_created_and_the_manager_is_told(self):
        response = self._ask()
        self.assertEqual(response.status_code, 200)
        self.assertIn('envoye=1', response.url)
        self.assertIn('votre demande est envoyée', response.text)
        access = self._requests()
        self.assertEqual(access.state, 'pending')
        self.assertEqual(access.email, 'sophie@example.com')
        self.assertEqual(access.relation, 'grandchild')
        mail = self._mails_to(self.manager.partner_id)
        self.assertEqual(len(mail), 1)
        self.assertIn('Sophie Roy', mail.subject)
        self.assertIn('%s/demandes' % self.family_url, mail.body_html)
        self.assertFalse(self._mails_to(self.helper.partner_id))

    def test_funeral_home_is_asked_without_a_manager(self):
        self.manager_member.portal_role = 'reader'
        self._ask()
        self.assertTrue(self._requests())
        self.assertIn("Portail famille : demande d'accès", self.deceased.activity_ids.mapped('summary'))

    def test_same_email_waits_once(self):
        self._ask()
        self._ask(first_name='Autre')
        self.assertEqual(len(self._requests()), 1)

    def test_relative_with_access_is_not_asked_again(self):
        response = self._ask(email='carl@example.com')
        self.assertIn('envoye=1', response.url)
        self.assertFalse(self._requests())

    def test_honeypot_creates_nothing(self):
        response = self._ask(website_url='http://spam.example.com')
        self.assertIn('envoye=1', response.url)
        self.assertFalse(self._requests())

    def test_invalid_answers_are_refused(self):
        for values in (
            {'first_name': 'http://spam'},
            {'last_name': ''},
            {'email': 'pas-un-courriel'},
            {'relation': 'boss'},
            {'message': 'x' * 501},
            {'first_name': 'x' * 65},
        ):
            response = self._ask(**values)
            self.assertEqual(response.status_code, 200)
            self.assertNotIn('envoye=1', response.url)
            self.assertIn('alert-danger', response.text)
        self.assertFalse(self._requests())

    def test_pending_requests_are_limited(self):
        for number in range(MAX_PENDING_REQUESTS):
            self._create_request('proche%d@example.com' % number)
        response = self._ask()
        self.assertIn('beaucoup de demandes', response.text)
        self.assertEqual(len(self._requests()), MAX_PENDING_REQUESTS)

    # The family manager

    def _post_as(self, user, path):
        self.authenticate(user.login, user.login + '-password')
        return self.url_open(self.family_url + path, data={'csrf_token': self.csrf_token()})

    def test_manager_sees_the_requests(self):
        access = self._create_request()
        self.authenticate(self.manager.login, self.manager.login + '-password')
        home = self.url_open(self.family_url).text
        self.assertIn('%s/demandes' % self.family_url, home)
        page = self.url_open(self.family_url + '/demandes').text
        self.assertIn('Sophie Roy', page)
        self.assertIn('/demandes/%d/accepter' % access.id, page)

    def test_manager_accepts_a_request(self):
        access = self._create_request()
        self._post_as(self.manager, '/demandes/%d/accepter' % access.id)
        self.assertEqual(access.state, 'accepted')
        self.assertEqual(access.decided_by_id, self.manager.partner_id)
        member = access.member_id
        self.assertEqual(member.portal_role, 'contributor')
        self.assertEqual(member.relation, 'grandchild')
        self.assertFalse(member.in_obituary)
        self.assertTrue(member.partner_id.user_ids)
        self.assertTrue(self._mails_to(member.partner_id))

    def test_accepted_email_with_an_account_goes_to_the_funeral_home(self):
        new_test_user(self.env, login='sophie@example.com', email='sophie@example.com', groups='base.group_portal')
        access = self._create_request()
        self._post_as(self.manager, '/demandes/%d/accepter' % access.id)
        self.assertEqual(access.state, 'accepted')
        self.assertFalse(access.member_id)
        self.assertIn('Portail famille : invitation à compléter', self.deceased.activity_ids.mapped('summary'))

    def test_manager_refuses_a_request(self):
        access = self._create_request()
        self._post_as(self.manager, '/demandes/%d/refuser' % access.id)
        self.assertEqual(access.state, 'refused')
        self.assertFalse(access.member_id)
        self.assertFalse(self.env['res.partner'].search([('email', '=', 'sophie@example.com')]))

    def test_request_is_answered_once(self):
        access = self._create_request()
        self._post_as(self.manager, '/demandes/%d/refuser' % access.id)
        self._post_as(self.manager, '/demandes/%d/accepter' % access.id)
        self.assertEqual(access.state, 'refused')
        self.assertFalse(access.member_id)

    @mute_logger('odoo.http')
    def test_only_the_manager_answers(self):
        access = self._create_request()
        self.authenticate(self.helper.login, self.helper.login + '-password')
        self.assertEqual(self.url_open(self.family_url + '/demandes').status_code, 404)
        response = self._post_as(self.helper, '/demandes/%d/accepter' % access.id)
        self.assertEqual(response.status_code, 404)
        self.assertEqual(access.state, 'pending')

    def test_manager_of_another_deceased_cannot_answer(self):
        other_manager, other_member = self._create_portal_relative(
            'odile', 'manager', deceased=self.other_deceased)
        access = self._create_request()
        with self.assertRaises(UserError):
            other_member.sudo()._manager_accept_access_request(access.id)
        self.assertEqual(access.state, 'pending')

    # The funeral home

    def test_employee_accepts_from_the_case(self):
        access = self._create_request()
        employee = new_test_user(
            self.env, login='conseiller', groups=staff_groups(self.env, 'base.group_user,base.group_partner_manager'))
        access.with_user(employee).action_accept()
        self.assertEqual(access.state, 'accepted')
        self.assertEqual(access.member_id.portal_role, 'contributor')
        self.assertTrue(access.member_id.invitation_date)

    def test_accepting_from_the_case_needs_contact_rights(self):
        access = self._create_request()
        employee = new_test_user(self.env, login='aide', groups=staff_groups(self.env, 'base.group_user'))
        with self.assertRaises(AccessError):
            access.with_user(employee).action_accept()
        access.with_user(employee).action_refuse()
        self.assertEqual(access.state, 'refused')
