from unittest.mock import patch

from odoo.exceptions import UserError
from odoo.tests import HttpCase, tagged
from odoo.tools import mute_logger

from odoo.addons.funeral_condolences.controllers.obituary import (
    MAX_PENDING_PER_CASE,
    MAX_PER_EMAIL_PER_HOUR,
)


@tagged('post_install', '-at_install')
class TestObituaryCondolences(HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.deceased = cls.env['ofunero.funeral.case'].create({
            'first_name': 'Jeanne',
            'last_name': 'Tremblay',
            'death_date': '2026-11-20',
            'obituary_published': True,
        })
        # An existing contact a visitor could try to impersonate.
        cls.existing_contact = cls.env['res.partner'].create({
            'name': 'Contact Existant',
            'email': 'existant@example.com',
        })
        cls.Message = cls.env['ofunero.condolence']

    def setUp(self):
        super().setUp()
        # Anonymous visitor session, needed for the CSRF token.
        self.authenticate(None, None)

    def _submit(self, **values):
        data = {
            'csrf_token': self.csrf_token(),
            'author_name': 'Claire Morin',
            'author_email': 'claire@example.com',
            'message': 'Toutes nos pensées vous accompagnent.',
            **values,
        }
        return self.url_open(self.deceased.get_obituary_url() + '/message', data=data)

    def _messages(self):
        return self.Message.search([('case_id', '=', self.deceased.id)])

    def test_submit_creates_draft_without_partner(self):
        partner_count = self.env['res.partner'].search_count([])
        response = self._submit(author_email='Claire@Example.com')
        self.assertEqual(response.status_code, 200)
        self.assertIn('condolence=sent', response.url)
        message = self._messages()
        self.assertEqual(len(message), 1)
        self.assertRecordValues(message, [{
            'state': 'draft',
            'visibility': 'public',
            'author_name': 'Claire Morin',
            'author_email': 'claire@example.com',
            'author_id': False,
        }])
        self.assertEqual(self.env['res.partner'].search_count([]), partner_count)

    def test_existing_email_is_not_linked_to_contact(self):
        self._submit(author_name='Imposteur', author_email='existant@example.com')
        message = self._messages()
        self.assertEqual(message.author_name, 'Imposteur')
        self.assertFalse(message.author_id)

    def test_relation_is_stored_and_shown(self):
        self._submit(relation='neighbor')
        message = self._messages()
        self.assertEqual(message.relation, 'neighbor')
        message.action_publish()
        text = self.url_open(self.deceased.get_obituary_url()).text
        self.assertIn('<div class="o_funeral_mcard_rel">Voisin(e) / Connaissance</div>', text)

    def test_unknown_relation_is_ignored(self):
        response = self._submit(relation='admin')
        self.assertIn('condolence=sent', response.url)
        self.assertFalse(self._messages().relation)

    def test_other_relation_is_not_shown(self):
        self._submit(relation='other')
        self._messages().action_publish()
        text = self.url_open(self.deceased.get_obituary_url()).text
        self.assertNotIn('o_funeral_mcard_rel', text)

    def test_condolence_count(self):
        self._submit()
        self._submit(author_name='Luc')
        self.deceased.invalidate_recordset(['condolence_count'])
        self.assertEqual(self.deceased.condolence_count, 2)

    def test_private_message(self):
        self._submit(is_private='1')
        self.assertEqual(self._messages().visibility, 'family')

    def test_invalid_values_are_rejected(self):
        for values in (
            {'author_email': '%'},
            {'author_email': ''},
            {'author_name': ''},
            {'author_name': 'x' * 129},
            {'message': ''},
            {'message': 'x' * 5001},
        ):
            with self.subTest(values=values):
                response = self._submit(**values)
                self.assertIn('condolence=error', response.url)
                self.assertFalse(self._messages())

    def test_same_address_is_slowed_down(self):
        for _index in range(MAX_PER_EMAIL_PER_HOUR):
            self.assertIn('condolence=sent', self._submit().url)
        response = self._submit()
        self.assertIn('condolence=busy', response.url)
        self.assertIn('déjà reçu vos messages', response.text)
        self.assertEqual(len(self._messages()), MAX_PER_EMAIL_PER_HOUR)
        self.assertIn('condolence=sent', self._submit(author_email='autre@example.com').url)

    def test_pending_messages_are_capped(self):
        self.Message.create([{
            'case_id': self.deceased.id, 'author_name': 'Robot %d' % index,
            'author_email': 'robot%d@example.com' % index, 'message': 'Message', 'state': 'draft',
        } for index in range(MAX_PENDING_PER_CASE)])
        self.assertIn('condolence=busy', self._submit().url)
        self.assertEqual(len(self._messages()), MAX_PENDING_PER_CASE)

    def test_honeypot_creates_nothing(self):
        response = self._submit(website_url='http://spam.example.com')
        self.assertIn('condolence=sent', response.url)
        self.assertFalse(self._messages())

    def test_failed_captcha_creates_nothing(self):
        actions = []

        def _verify_request_recaptcha_token(self, action):
            actions.append(action)
            raise UserError("CAPTCHA test")

        with patch.object(self.env.registry['ir.http'], '_verify_request_recaptcha_token',
                          _verify_request_recaptcha_token):
            response = self._submit()
        self.assertEqual(actions, ['funeral_condolence'])
        self.assertIn('condolence=captcha', response.url)
        self.assertIn('La vérification anti-robot a échoué.', response.text)
        self.assertFalse(self._messages())

    def test_form_has_captcha_and_presets(self):
        text = self.url_open(self.deceased.get_obituary_url()).text
        self.assertIn('data-captcha="funeral_condolence"', text)
        self.assertIn('Sincères condoléances à toute la famille.', text)

    @mute_logger('odoo.http')
    def test_csrf_token_is_required(self):
        response = self._submit(csrf_token='invalid')
        self.assertEqual(response.status_code, 400)
        self.assertFalse(self._messages())

    def test_unpublished_obituary_rejects_messages(self):
        self.deceased.obituary_published = False
        response = self._submit()
        self.assertEqual(response.status_code, 404)
        self.assertFalse(self._messages())

    def test_page_shows_only_published_public_messages(self):
        self.Message.create([{
            'case_id': self.deceased.id,
            'author_name': 'Auteur Public',
            'message': 'Message public publié',
            'state': 'published',
        }, {
            'case_id': self.deceased.id,
            'author_name': 'Auteur Anonyme',
            'message': 'Message anonyme publié',
            'visibility': 'anonymous',
            'state': 'published',
        }, {
            'case_id': self.deceased.id,
            'author_name': 'Auteur Famille',
            'message': 'Message famille publié',
            'visibility': 'family',
            'state': 'published',
        }, {
            'case_id': self.deceased.id,
            'author_name': 'Auteur Brouillon',
            'message': 'Message en brouillon',
        }])
        text = self.url_open(self.deceased.get_obituary_url()).text
        self.assertIn('Message public publié', text)
        self.assertIn('Auteur Public', text)
        self.assertIn('Message anonyme publié', text)
        self.assertNotIn('Auteur Anonyme', text)
        self.assertIn('Un proche', text)
        self.assertNotIn('Message famille publié', text)
        self.assertNotIn('Message en brouillon', text)

    def test_hidden_message_leaves_the_page(self):
        message = self.Message.create({
            'case_id': self.deceased.id,
            'author_name': 'Auteur Masqué',
            'message': 'Message à masquer',
            'state': 'published',
        })
        message.action_hide_from_obituary()
        self.assertRecordValues(message, [{'obituary_hidden': True, 'obituary_hidden_by': self.env.uid}])
        self.assertNotIn('Message à masquer', self.url_open(self.deceased.get_obituary_url()).text)
        message.action_show_on_obituary()
        self.assertFalse(message.obituary_hidden_by)
        self.assertIn('Message à masquer', self.url_open(self.deceased.get_obituary_url()).text)

    def test_form_tells_the_email_may_be_used_by_the_family(self):
        text = self.url_open(self.deceased.get_obituary_url()).text
        self.assertIn('La famille pourra s’en servir pour vous répondre.', text)
