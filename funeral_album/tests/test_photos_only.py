from odoo.tests import HttpCase, tagged

from odoo.addons.funeral_portal.tests.common import FamilyCommon


@tagged('post_install', '-at_install')
class TestPhotosOnly(HttpCase, FamilyCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._create_family_records()
        cls.user, cls.member = cls._create_portal_relative('amie', 'photos')
        cls.url = '/my/defunt/%d' % cls.deceased.id

    def test_only_the_photos_are_open(self):
        self.authenticate('amie', 'amie-password')
        self.assertTrue(self.url_open(self.url).url.endswith(self.url + '/photos'))
        for path in ('/photos', '/album', '/aide'):
            self.assertEqual(self.url_open(self.url + path).status_code, 200, path)
        for path in ('/messages', '/quand', '/autres', '/verifier', '/avis', '/personnes',
                     '/avis/proches', '/declaration', '/demarches', '/inviter', '/formulaires'):
            self.assertEqual(self.url_open(self.url + path).status_code, 404, path)

    def test_may_add_photos(self):
        self.assertTrue(self.member._can_add_photos())

    def test_first_password_sends_no_email(self):
        partner = self.user.partner_id
        before = self._mails_to(partner)
        self.user.write({'password': 'amie-new-password'})
        template = self.env.ref('auth_signup.mail_template_user_signup_account_created')
        self.assertFalse(template.send_mail(self.user.id))
        self.assertEqual(self._mails_to(partner), before)
        notes = self.env['mail.message'].search([('subject', 'ilike', 'password')])
        self.assertNotIn(partner, notes.partner_ids)
