from odoo.tests import tagged

from odoo.addons.base.tests.common import BaseCommon
from odoo.addons.funeral_portal.tests.common import FamilyCommon


@tagged('post_install', '-at_install')
class TestMeetingInvitation(FamilyCommon, BaseCommon):
    _test_user_groups = ('base.group_user', 'base.group_partner_manager', 'ofunero_roles.group_advisor')

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._create_family_records()
        cls.place = cls.env['res.partner'].create({
            'name': 'Salon Les Trois-Saules', 'street': '12 rue des Érables', 'city': 'Lévis',
            'is_funeral_location': True, 'funeral_location_type': 'funeral_home'})

    def _invite(self, member, xmlid):
        wizard = self.env['ofunero.family.invite'].create({
            'case_id': self.deceased.id,
            'template_id': self.env.ref(xmlid).id,
        })
        wizard.member_ids = member
        wizard.action_send()
        return self._mails_to(member.partner_id)

    def test_templates_are_offered_in_the_wizard(self):
        domain = self.env['ofunero.family.invite']._fields['template_id'].domain
        offered = self.env['mail.template'].search(eval(domain, {}))
        self.assertIn(self.env.ref('funeral_meeting_portal.mail_template_family_invitation_meeting'), offered)
        self.assertIn(self.env.ref('funeral_meeting_portal.mail_template_family_invitation_documents'), offered)

    def test_invitation_confirms_the_meeting(self):
        self.deceased.write({
            'meeting_date': '2027-01-14', 'meeting_time': 14.0, 'meeting_location_id': self.place.id})
        member = self._add_relative()
        mail = self._invite(member, 'funeral_meeting_portal.mail_template_family_invitation_meeting')
        self.assertIn('jeudi 14 janvier 2027 à 14 h', mail.body_html)
        self.assertIn('Salon Les Trois-Saules', mail.body_html)
        self.assertIn('12 rue des Érables', mail.body_html)
        self.assertIn('/web/signup', mail.body_html, "The access button is still there.")
        self.assertTrue(member.invitation_date)

    def test_no_meeting_block_without_a_date(self):
        self.deceased.meeting_date = False
        member = self._add_relative()
        mail = self._invite(member, 'funeral_meeting_portal.mail_template_family_invitation_meeting')
        self.assertNotIn('Votre rencontre avec nous', mail.body_html)
        self.assertIn('/web/signup', mail.body_html)

    def test_documents_to_bring(self):
        self.deceased.write({'meeting_date': '2027-01-14', 'meeting_time': 9.5})
        member = self._add_relative()
        mail = self._invite(member, 'funeral_meeting_portal.mail_template_family_invitation_documents')
        self.assertIn("carte d'assurance maladie", mail.body_html.replace('&#39;', "'"))
        self.assertIn('jeudi 14 janvier 2027 à 9 h 30', mail.body_html)
        self.assertIn('/web/signup', mail.body_html)

    def test_wizard_message_shows_the_meeting(self):
        self.deceased.write({
            'meeting_date': '2027-01-14', 'meeting_time': 14.0, 'meeting_location_id': self.place.id})
        member = self._add_relative()
        wizard = self.env['ofunero.family.invite'].create({
            'case_id': self.deceased.id,
            'template_id': self.env.ref('funeral_meeting_portal.mail_template_family_invitation_meeting').id,
        })
        self.assertIn('jeudi 14 janvier 2027 à 14 h', wizard.body)
        self.assertIn('Salon Les Trois-Saules', wizard.preview_html)
        self.assertIn('Bonjour %s' % member.partner_id.name, wizard.preview_html)

    def test_meeting_and_documents_together(self):
        self.deceased.write({
            'meeting_date': '2027-01-14', 'meeting_time': 14.0, 'meeting_location_id': self.place.id})
        member = self._add_relative()
        wizard = self.env['ofunero.family.invite'].create({
            'case_id': self.deceased.id,
            'template_id': self.env.ref('funeral_meeting_portal.mail_template_family_invitation_meeting_documents').id,
        })
        preview = wizard.preview_html.replace('&#39;', "'")
        for text in ('jeudi 14 janvier 2027 à 14 h', 'Salon Les Trois-Saules', "carte d'assurance maladie"):
            self.assertIn(text, preview)
        mail = self._invite(member, 'funeral_meeting_portal.mail_template_family_invitation_meeting_documents')
        body = mail.body_html.replace('&#39;', "'")
        self.assertIn('jeudi 14 janvier 2027 à 14 h', body)
        self.assertIn('12 rue des Érables', body)
        self.assertIn("carte d'assurance maladie", body)
        self.assertIn('/web/signup', body)
