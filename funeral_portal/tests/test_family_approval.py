from odoo.exceptions import UserError
from odoo.tests import HttpCase, tagged

from .common import FamilyCommon


@tagged('post_install', '-at_install')
class TestFamilyObituaryApproval(FamilyCommon, HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._create_family_records()
        cls.manager, cls.manager_member = cls._create_portal_relative('manon', 'manager')
        cls.reader, _member = cls._create_portal_relative('remi', 'reader')
        cls.deceased.obituary_html = '<p>Texte de l avis.</p>'
        cls.url = '/my/defunt/%d' % cls.deceased.id

    def _post(self, user, path, **data):
        self.authenticate(user.login, user.login + '-password')
        return self.url_open(self.url + path, data={'csrf_token': self.csrf_token(), **data})

    def test_funeral_home_asks_and_family_approves(self):
        self.deceased.action_request_obituary_approval()
        self.assertEqual(self.deceased.obituary_approval_state, 'requested')
        self.assertTrue(self._mails_to(self.manager.partner_id))
        self.authenticate(self.manager.login, self.manager.login + '-password')
        home = self.url_open(self.url).text
        self.assertIn('Une chose vous attend', home)
        self.assertIn('href="%s/avis"' % self.url, home)
        page = self.url_open(self.url + '/avis').text
        self.assertIn('Texte de l avis.', page)
        self.assertIn('Oui, tout est correct', page)
        self.assertIn('/avis/approbation', self.url_open(self.url + '/avis?etape=confirmer').text)
        self.assertFalse(self.deceased.obituary_published)
        response = self._post(self.manager, '/avis/approbation')
        self.assertTrue(response.url.endswith('/merci'))
        self.assertIn('avis est publié', response.text)
        self.assertNotIn('href="%s/avis"' % self.url, self.url_open(self.url).text)
        self.assertEqual(self.deceased.obituary_approval_state, 'approved')
        self.assertEqual(self.deceased.obituary_approved_by_id, self.manager.partner_id)
        # The approval publishes it.
        self.assertTrue(self.deceased.obituary_published)
        self.assertIn('Avis approuvé et publié par la famille', self.deceased.activity_ids.mapped('summary'))

    def test_family_asks_for_changes(self):
        self.deceased.action_request_obituary_approval()
        self._post(self.manager, '/avis/changements', note='Ajouter sa sœur Lise.')
        self.assertEqual(self.deceased.obituary_approval_state, 'changes')
        self.assertEqual(self.deceased.obituary_approval_note, 'Ajouter sa sœur Lise.')
        # The new text is asked again.
        self.deceased.obituary_html = '<p>Texte corrigé.</p>'
        self.assertEqual(self.deceased.obituary_approval_state, 'none')

    def test_only_the_manager_answers_and_only_when_asked(self):
        self._post(self.manager, '/avis/approbation')
        self.assertEqual(self.deceased.obituary_approval_state, 'none')
        self.deceased.action_request_obituary_approval()
        response = self._post(self.reader, '/avis/approbation')
        self.assertEqual(response.status_code, 404)
        self.assertEqual(self.deceased.obituary_approval_state, 'requested')

    def test_request_needs_a_text_and_a_manager(self):
        self.other_deceased.obituary_html = '<p>Autre</p>'
        with self.assertRaises(UserError):
            self.other_deceased.action_request_obituary_approval()
        self.deceased.obituary_html = False
        with self.assertRaises(UserError):
            self.deceased.action_request_obituary_approval()

    def test_publishing_stays_possible(self):
        self.deceased.action_request_obituary_approval()
        self.deceased.obituary_published = True
        self.assertTrue(self.deceased.obituary_published)

    def test_employee_invites_an_email_that_already_has_an_account(self):
        # Typed on another case, without contact, with the email of an existing account.
        member = self.Member.create({
            'case_id': self.other_deceased.id, 'first_name': 'Rémi', 'last_name': 'Roy',
            'email': self.reader.email, 'relation': 'grandchild', 'portal_role': 'reader',
            'in_obituary': False,
        })
        users = self.env['res.users'].with_context(active_test=False).search_count([])
        member.with_user(self.env.ref('base.user_admin')).action_send_invitation()
        self.assertEqual(member.partner_id, self.reader.partner_id)
        self.assertTrue(member.invitation_date)
        self.assertEqual(self.env['res.users'].with_context(active_test=False).search_count([]), users)

    def test_account_state_and_invitation_from_the_case(self):
        self.assertEqual(self.manager_member.portal_account_state, 'none')
        member = self._add_relative(role='reader')
        member.with_user(self.env.ref('base.user_admin')).action_send_invitation()
        self.assertEqual(member.portal_account_state, 'invited')
        with self.assertRaises(UserError):
            member.action_send_invitation()
        self.authenticate(self.manager.login, self.manager.login + '-password')
        self.manager_member.invalidate_recordset(['portal_account_state', 'portal_login_date'])
        self.assertEqual(self.manager_member.portal_account_state, 'active')
        self.assertTrue(self.manager_member.portal_login_date)
