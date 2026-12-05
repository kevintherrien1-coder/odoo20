from datetime import timedelta

from odoo import fields
from odoo.tests import HttpCase, tagged

from .common import FamilyCommon


@tagged('post_install', '-at_install')
class TestFamilyDigest(FamilyCommon, HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._create_family_records()
        cls.reader, cls.member = cls._create_portal_relative('remi', 'reader')
        cls.member.invitation_date = fields.Datetime.now() - timedelta(days=1)
        cls.url = '/my/defunt/%d' % cls.deceased.id

    def _message(self, state='published', deceased=None):
        return self.env['ofunero.condolence'].create({
            'case_id': (deceased or self.deceased).id, 'author_name': 'Voisine',
            'author_email': 'voisine@example.com', 'message': 'Texte secret du message',
            'state': state,
        })

    def _run(self):
        self.Member._cron_send_family_digests()
        return self.env['mail.mail'].sudo().search([
            ('recipient_ids', 'in', self.reader.partner_id.ids),
        ])

    def test_summary_is_off_by_default(self):
        self.assertFalse(self.env.ref('funeral_portal.ir_cron_family_digest').active)
        self.assertTrue(self.member.digest_enabled)

    def test_summary_counts_without_content(self):
        self._message()
        self._message()
        mail = self._run()
        self.assertEqual(len(mail), 1)
        self.assertIn('Nouveaux messages de sympathie : 2', mail.body_html)
        self.assertIn(self.url, mail.body_html)
        self.assertNotIn('Texte secret', mail.body_html)
        self.assertNotIn('Voisine', mail.body_html)
        self.assertNotIn('token=', mail.body_html)
        self.assertTrue(self.member.digest_date)

    def test_nothing_new_sends_nothing(self):
        self._message('draft')
        self._message(deceased=self.other_deceased)
        self.assertFalse(self._run())
        self.assertFalse(self.member.digest_date)

    def test_each_novelty_is_announced_once(self):
        message = self._message()
        message.family_published_date -= timedelta(hours=1)
        self.assertEqual(len(self._run()), 1)
        self.assertEqual(len(self._run()), 1)

    def test_a_message_counts_when_it_is_published(self):
        message = self._message('draft')
        self.member.digest_date = fields.Datetime.now() - timedelta(minutes=5)
        message.date -= timedelta(days=10)
        message.action_publish()
        self.assertEqual(len(self._run()), 1)

    def test_those_who_get_none(self):
        self._message()
        _user, optout = self._create_portal_relative('olga', 'reader')
        optout.digest_enabled = False
        removed = self._add_relative(role='reader')
        removed.portal_role = 'none'
        no_account = self._add_relative(role='reader', name='Sans Compte', email='sans@example.com')
        dead_user, dead = self._create_portal_relative('denis', 'reader')
        dead.partner_id.death_date = '2026-01-01'
        for member in (optout, removed, no_account, dead):
            member.invitation_date = self.member.invitation_date
        self._run()
        for member in (optout, removed, no_account, dead):
            self.assertFalse(self._mails_to(member.partner_id), member.partner_id.name)

    def test_relative_chooses_to_receive_it(self):
        self.authenticate(self.reader.login, self.reader.login + '-password')
        self.assertIn('Ne plus le recevoir', self.url_open(self.url + '/autres').text)
        self.url_open(self.url + '/courriels', data={'csrf_token': self.csrf_token(), 'digest': '0'})
        self.assertFalse(self.member.digest_enabled)
        self.url_open(self.url + '/courriels', data={'csrf_token': self.csrf_token(), 'digest': '1'})
        self.assertTrue(self.member.digest_enabled)
        other = '/my/defunt/%d/courriels' % self.other_deceased.id
        response = self.url_open(other, data={'csrf_token': self.csrf_token(), 'digest': '0'})
        self.assertEqual(response.status_code, 404)
