from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import new_test_user, tagged

from odoo.addons.base.tests.common import BaseCommon
from odoo.addons.funeral_deceased.tests.common import staff_groups

from .common import FamilyCommon


@tagged('post_install', '-at_install')
class TestFamilyInvitation(FamilyCommon, BaseCommon):
    _test_user_groups = ('base.group_user', 'base.group_partner_manager', 'ofunero_roles.group_advisor')

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._create_family_records()

    def _invite(self, members, **values):
        wizard = self.env['ofunero.family.invite'].create({
            'case_id': self.deceased.id,
            **values,
        })
        wizard.member_ids = members
        return wizard.action_send()

    def test_wizard_proposes_relatives_never_invited(self):
        reader = self._add_relative()
        self._add_relative(role='none', email='nobody@example.com')
        wizard = self.env['ofunero.family.invite'].create({'case_id': self.deceased.id})
        self.assertEqual(wizard.member_ids, reader)
        self.assertIn('Jeanne Tremblay', wizard.body)

    def test_invitation_creates_a_portal_account(self):
        member = self._add_relative()
        self._invite(member, body="<p>Bienvenue chez nous.</p>")
        user = member.partner_id.user_ids
        self.assertEqual(user.login, 'marc@example.com')
        self.assertTrue(user.sudo()._is_portal())
        self.assertTrue(member.invitation_date)
        mail = self._mails_to(member.partner_id)
        self.assertIn('Bienvenue chez nous.', mail.body_html)
        self.assertIn('/web/signup', mail.body_html)
        self.assertIn('token=', mail.body_html)

    def test_used_account_gets_no_signup_token(self):
        user, member = self._create_portal_relative('claire', 'reader')
        user.with_user(user).sudo()._update_last_login()
        self._invite(member)
        mail = self._mails_to(user.partner_id)
        self.assertIn('/my/defunt/%d' % self.deceased.id, mail.body_html)
        self.assertNotIn('token=', mail.body_html)

    def test_relative_without_email_is_refused(self):
        member = self._add_relative(email=False)
        with self.assertRaises(UserError):
            self._invite(member)

    def test_relative_without_role_is_refused(self):
        member = self._add_relative(role='none')
        with self.assertRaises(UserError):
            self._invite(member)

    def test_dead_relative_is_refused_and_loses_access(self):
        user, member = self._create_portal_relative('luc', 'manager')
        self.assertTrue(self.Member._get_portal_member(user, self.deceased.id))
        member.partner_id.death_date = '2026-01-02'
        self.assertFalse(self.Member._get_portal_member(user, self.deceased.id))
        with self.assertRaises(UserError):
            self._invite(member)

    def test_email_of_another_account_is_linked(self):
        # The employee invites someone who already has an account: it is reused.
        account = new_test_user(self.env, login='marc@example.com', groups='base.group_portal')
        member = self._add_relative()
        self._invite(member)
        self.assertEqual(member.partner_id, account.partner_id)

    def test_existing_contact_is_reused(self):
        # A relative typed without a contact: the one contact with that email is reused.
        contact = self.env['res.partner'].create({'name': 'Marc Roy', 'email': 'Marc@Example.com'})
        member = self.Member.create({
            'case_id': self.deceased.id, 'first_name': 'Marc', 'last_name': 'Roy',
            'email': 'marc@example.com', 'relation': 'sibling', 'portal_role': 'reader',
        })
        self._invite(member)
        self.assertEqual(member.partner_id, contact)
        self.assertEqual(contact.user_ids.login, 'marc@example.com')

    def test_ambiguous_contact_is_not_guessed(self):
        Partner = self.env['res.partner']
        twins = Partner.create([{'name': 'Marc Roy', 'email': 'marc@example.com'}] * 2)
        member = self.Member.create({
            'case_id': self.deceased.id, 'first_name': 'Marc', 'last_name': 'Roy',
            'email': 'marc@example.com', 'relation': 'sibling', 'portal_role': 'reader',
        })
        self._invite(member)
        self.assertNotIn(member.partner_id, twins)

    def test_chosen_contact_fills_the_line(self):
        contact = self.env['res.partner'].create({'name': 'Marc Roy', 'email': 'marc@example.com'})
        member = self.Member.create({
            'case_id': self.deceased.id, 'partner_id': contact.id, 'relation': 'sibling',
        })
        self.assertEqual((member.first_name, member.last_name, member.email), ('Marc', 'Roy', 'marc@example.com'))

    def test_email_of_two_accounts_is_refused(self):
        new_test_user(self.env, login='marc@example.com', groups='base.group_portal')
        new_test_user(self.env, login='marc.bis', email='marc@example.com', groups='base.group_portal')
        member = self._add_relative()
        with self.assertRaises(UserError):
            self._invite(member)
        self.assertFalse(member.partner_id.user_ids)

    def test_access_follows_the_role_and_the_deceased(self):
        user, member = self._create_portal_relative('anne', 'reader')
        self.assertEqual(self.Member._get_portal_member(user, self.deceased.id), member)
        self.assertFalse(self.Member._get_portal_member(user, self.other_deceased.id))
        member.portal_role = 'none'
        self.assertFalse(self.Member._get_portal_member(user, self.deceased.id))

    def test_space_opens_before_the_death(self):
        # End of life: the person is alive, the family prepares with the funeral home.
        self.deceased.death_date = False
        user, member = self._create_portal_relative('anne', 'reader')
        self.assertEqual(self.Member._get_portal_member(user, self.deceased.id), member)
        self.assertIn('préparer avec nous', self.Member._get_default_welcome_message(self.deceased))

    def test_inviting_needs_contact_management_rights(self):
        member = self._add_relative()
        wizard = self.env['ofunero.family.invite'].create({'case_id': self.deceased.id})
        employee = new_test_user(self.env, login='employee', groups=staff_groups(self.env, 'base.group_user'))
        with self.assertRaises(AccessError):
            wizard.with_user(employee).action_send()
        self.assertFalse(member.partner_id.user_ids)

    def _invitation_template(self, **values):
        # sudo: marking a template as an invitation is for template editors.
        return self.env['mail.template'].sudo().create({
            'name': 'Invitation + rendez-vous',
            'model_id': self.env['ir.model']._get_id('ofunero.family.member'),
            'is_family_invitation': True,
            'subject': 'Votre rendez-vous',
            'partner_to': '{{ object.partner_id.id }}',
            'use_default_to': False,
            'body_html': '<p>Rendez-vous.</p><a t-att-href="ctx.get(\'invitation_url\')">Accès</a>',
            **values,
        })

    def test_wizard_uses_the_standard_invitation_by_default(self):
        member = self._add_relative()
        wizard = self.env['ofunero.family.invite'].create({'case_id': self.deceased.id})
        self.assertEqual(wizard.template_id, self.env.ref('funeral_portal.mail_template_family_invitation'))
        self.assertTrue(wizard.template_id.is_family_invitation)
        self._invite(member)
        self.assertIn('Espace famille', self._mails_to(member.partner_id).subject)

    def test_invitation_with_another_template(self):
        template = self._invitation_template()
        member = self._add_relative()
        self._invite(member, template_id=template.id)
        mail = self._mails_to(member.partner_id)
        self.assertEqual(mail.subject, 'Votre rendez-vous')
        self.assertIn('Rendez-vous.', mail.body_html)
        self.assertIn('/web/signup', mail.body_html, "The access link is still sent.")
        self.assertTrue(member.partner_id.user_ids)
        self.assertTrue(member.invitation_date)

    def test_template_that_is_not_an_invitation_is_refused(self):
        template = self._invitation_template(is_family_invitation=False)
        member = self._add_relative()
        with self.assertRaises(UserError):
            self._invite(member, template_id=template.id)
        self.assertFalse(member.invitation_date)
        with self.assertRaises(UserError):
            member._send_portal_invitation(template=self.env.ref('funeral_portal.mail_template_obituary_approval'))

    def test_invitation_template_must_be_on_the_relatives(self):
        with self.assertRaises(ValidationError):
            self._invitation_template(model_id=self.env['ir.model']._get_id('res.partner'))

    def test_only_template_editors_mark_invitations(self):
        # The "restrict template rendering" setting takes the editor group away from employees.
        editors = self.env.ref('mail.group_mail_template_editor')
        self.env.ref('base.group_user').sudo().implied_ids -= editors
        employee = new_test_user(self.env, login='writer', groups='base.group_user')
        self.assertFalse(employee.has_group('mail.group_mail_template_editor'))
        template = self._invitation_template(is_family_invitation=False)
        with self.assertRaises(AccessError):
            self.env['mail.template'].with_user(employee).create({
                'name': 'Faux', 'model_id': template.model_id.id, 'is_family_invitation': True})

    def test_wizard_shows_the_message_and_a_preview(self):
        member = self._add_relative()
        wizard = self.env['ofunero.family.invite'].create({'case_id': self.deceased.id})
        self.assertIn('Espace famille', wizard.subject)
        self.assertIn('Jeanne Tremblay', wizard.body)
        self.assertNotIn('Bonjour', wizard.body, "The greeting is added for each relative.")
        self.assertIn('Bonjour %s' % member.partner_id.name, wizard.preview_html)
        self.assertIn('Activer mon accès', wizard.preview_html)
        self.assertIn('Jeanne Tremblay', wizard.preview_html)
        wizard.template_id = self._invitation_template()
        self.assertEqual(wizard.subject, 'Votre rendez-vous', "Another template brings its own text.")
        self.assertIn('Rendez-vous.', wizard.body)

    def test_corrected_message_is_sent_to_each_relative(self):
        marc = self._add_relative()
        luc = self._add_relative(email='luc@example.com', name='Luc Roy')
        wizard = self.env['ofunero.family.invite'].create({'case_id': self.deceased.id})
        wizard.member_ids = marc | luc
        wizard.write({'subject': 'Bienvenue, la famille', 'body': '<p>Texte <b>corrigé</b> par le salon.</p>'})
        wizard.action_send()
        mails = {}
        for member in marc | luc:
            mail = self._mails_to(member.partner_id)
            self.assertEqual(mail.subject, 'Bienvenue, la famille')
            self.assertIn('Texte <b>corrigé</b> par le salon.', mail.body_html)
            self.assertIn('Bonjour %s' % member.partner_id.name, mail.body_html)
            self.assertIn('/web/signup', mail.body_html)
            mails[member] = mail
        self.assertNotIn('Bonjour Luc Roy', mails[marc].body_html)
        token = lambda mail: mail.body_html.split('token=')[1].split('"')[0].split('&')[0]
        self.assertNotEqual(token(mails[marc]), token(mails[luc]), "Each relative gets their own link.")

    def test_typed_message_is_not_rendered_as_a_template(self):
        member = self._add_relative()
        self._invite(member, body=(
            '<p>{{ object.partner_id.email }}</p>'
            '<p t-out="object.env.company.name">x</p>'
            '<script>alert(1)</script>'))
        mail = self._mails_to(member.partner_id)
        self.assertIn('{{ object.partner_id.email }}', mail.body_html)
        self.assertNotIn('marc@example.com</p>', mail.body_html)
        self.assertNotIn('<script', mail.body_html)
        self.assertIn('/web/signup', mail.body_html)

    def test_wizard_lists_every_relative_with_a_role(self):
        user, invited = self._create_portal_relative('claire', 'reader')
        invited.invitation_date = '2026-12-01 10:00:00'
        new = self._add_relative()
        no_email = self._add_relative(email=False, name='Sans Courriel')
        no_role = self._add_relative(role='none', email='nobody@example.com', name='Paul Sansrole')
        wizard = self.env['ofunero.family.invite'].create({'case_id': self.deceased.id})
        lines = {line.member_id: line for line in wizard.line_ids}
        self.assertNotIn(no_role, lines)
        self.assertIn('Paul Sansrole', wizard.excluded_note)
        self.assertTrue(lines[new].selected)
        self.assertFalse(lines[invited].selected, "Already invited: shown, not checked.")
        self.assertFalse(lines[no_email].selected)
        self.assertTrue(lines[no_email].blocker)
        self.assertEqual(wizard.member_ids, new)

        # The already invited relative can get another email: no new account.
        user.with_user(user).sudo()._update_last_login()
        lines[invited].selected = True
        lines[new].selected = False
        wizard.action_send()
        mail = self._mails_to(user.partner_id)
        self.assertIn("Ouvrir l'espace famille", mail.body_html.replace('&#39;', "'"))
        self.assertNotIn('token=', mail.body_html)
        self.assertEqual(invited.partner_id.user_ids, user)
        self.assertFalse(self._mails_to(new.partner_id))

    def test_checked_relative_without_email_is_refused(self):
        member = self._add_relative(email=False)
        wizard = self.env['ofunero.family.invite'].create({'case_id': self.deceased.id})
        wizard.line_ids.filtered(lambda line: line.member_id == member).selected = True
        with self.assertRaises(UserError):
            wizard.action_send()
