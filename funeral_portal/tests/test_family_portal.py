from datetime import timedelta

from odoo import fields
from odoo.exceptions import AccessError
from odoo.tests import HttpCase, new_test_user, tagged
from odoo.tools import mute_logger

from .common import FamilyCommon


@tagged('post_install', '-at_install')
class TestFamilyPortal(FamilyCommon, HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._create_family_records()
        cls.manager, cls.manager_member = cls._create_portal_relative('manon', 'manager')
        cls.reader, cls.reader_member = cls._create_portal_relative('remi', 'reader')
        cls.url = '/my/defunt/%d' % cls.deceased.id
        location = cls.env['res.partner'].create({
            'name': 'Salon des Pins', 'is_funeral_location': True,
        })
        now = fields.Datetime.now()
        Booking = cls.env['ofunero.room.booking']
        values = {'location_id': location.id, 'case_id': cls.deceased.id, 'event_type': 'funeral'}
        cls.upcoming = Booking.create({
            **values, 'name': 'Objet interne', 'notes': 'Note interne',
            'date_start': now + timedelta(days=3), 'date_end': now + timedelta(days=3, hours=2),
        })
        cls.past = Booking.create({
            **values, 'name': 'Passé',
            'date_start': now - timedelta(days=3), 'date_end': now - timedelta(days=3, hours=-2),
        })
        cls.hidden = Booking.create({
            **values, 'name': 'Caché', 'show_on_obituary': False,
            'date_start': now + timedelta(days=5), 'date_end': now + timedelta(days=5, hours=2),
        })
        for text, state, visibility in (
            ('Message public', 'published', 'public'),
            ('Message pour la famille', 'published', 'family'),
            ('Message en attente', 'draft', 'public'),
        ):
            cls.env['ofunero.condolence'].create({
                'case_id': cls.deceased.id, 'author_name': 'Voisine',
                'author_email': 'voisine@example.com', 'message': text,
                'state': state, 'visibility': visibility,
            })

    def _login(self, user):
        self.authenticate(user.login, user.login + '-password')

    def _post(self, path, **data):
        return self.url_open(self.url + path, data={'csrf_token': self.csrf_token(), **data})

    def _invite(self, **values):
        return self._post('/proches', **{
            'first_name': 'Sophie', 'last_name': 'Roy', 'email': 'sophie@example.com',
            'relation': 'child', 'portal_role': 'contributor', **values,
        })

    def _new_relative(self):
        return self.env['res.partner'].search([('email', '=', 'sophie@example.com')])

    # Reading

    def test_family_space_shows_its_blocks(self):
        self._login(self.reader)
        response = self.url_open(self.url)
        self.assertEqual(response.status_code, 200)
        page = response.text
        self.assertIn('Jeanne Tremblay', page)
        self.assertIn('Salon des Pins', page)
        self.assertIn('/rassemblement/%d.ics' % self.upcoming.id, page)
        self.assertNotIn('/rassemblement/%d.ics' % self.past.id, page)
        self.assertNotIn('/rassemblement/%d.ics' % self.hidden.id, page)
        self.assertNotIn('Note interne', page)
        self.assertIn('Message public', page)
        self.assertIn('Message pour la famille', page)
        self.assertNotIn('Message en attente', page)
        self.assertNotIn('voisine@example.com', page)

    def test_reader_cannot_manage_access(self):
        self._login(self.reader)
        page = self.url_open(self.url).text
        self.assertNotIn('o_funeral_portal_invite', page)
        self.assertNotIn('manon@example.com', page)
        self.assertEqual(self._invite().status_code, 404)
        response = self._post('/proches/%d/role' % self.reader_member.id, portal_role='contributor')
        self.assertEqual(response.status_code, 404)
        self.assertFalse(self._new_relative())

    def test_other_family_space_is_not_found(self):
        self._login(self.manager)
        url = '/my/defunt/%d' % self.other_deceased.id
        for path in ('', '/photo', '/rassemblement/%d.ics' % self.upcoming.id):
            self.assertEqual(self.url_open(url + path).status_code, 404, path)

    def test_employee_previews_the_family_space_read_only(self):
        employee = new_test_user(self.env, login='salon_preview', password='salon_preview-password',
                                 groups='base.group_user')
        self.authenticate(employee.login, 'salon_preview-password')
        page = self.url_open(self.url)
        self.assertEqual(page.status_code, 200)
        self.assertIn('Aperçu employé', page.text)
        self.assertIn('Message public', page.text)
        # Nothing the family manager does is open to the preview.
        self.assertNotIn('/proches/', page.text)
        self.assertNotIn('Courriel récapitulatif', page.text)
        self.assertEqual(self.url_open(self.url + '/declaration').status_code, 404)
        response = self.url_open(self.url + '/renseignements', data={
            'csrf_token': self.csrf_token(), 'death_place': 'Ailleurs'})
        self.assertEqual(response.status_code, 404)
        self.assertFalse(self.deceased.death_place)
        self.assertFalse(self.Member.search([('partner_id', '=', employee.partner_id.id)]))

    def test_removed_access_is_effective_at_once(self):
        self._login(self.reader)
        self.assertEqual(self.url_open(self.url).status_code, 200)
        self.reader_member.portal_role = 'none'
        self.assertEqual(self.url_open(self.url).status_code, 404)

    def test_visitor_must_sign_in(self):
        response = self.url_open(self.url, allow_redirects=False)
        self.assertIn('/web/login', response.headers['Location'])

    def test_family_list(self):
        self._login(self.reader)
        self.assertTrue(self.url_open('/my/defunts').url.endswith(self.url))
        self.Member.create({
            'case_id': self.other_deceased.id, 'partner_id': self.reader.partner_id.id,
            'relation': 'other', 'portal_role': 'reader',
        })
        page = self.url_open('/my/defunts').text
        self.assertIn('Jeanne Tremblay', page)
        self.assertIn('Paul Gagnon', page)

    def test_home_counter(self):
        self._login(self.reader)
        self.assertEqual(self.url_open('/my').status_code, 200)
        result = self.make_jsonrpc_request(
            '/my/counters', {'counters': {'funeral_family_count': 'common_category'}})
        self.assertEqual(result['funeral_family_count'], 1)

    def test_calendar_file(self):
        self._login(self.reader)
        response = self.url_open(self.url + '/rassemblement/%d.ics' % self.upcoming.id)
        self.assertEqual(response.status_code, 200)
        self.assertIn('text/calendar', response.headers['Content-Type'])
        self.assertIn('BEGIN:VEVENT', response.text)
        self.assertNotIn('Objet interne', response.text)
        hidden = self.url_open(self.url + '/rassemblement/%d.ics' % self.hidden.id)
        self.assertEqual(hidden.status_code, 404)

    # Family manager

    def test_manager_invites_a_new_relative(self):
        self._login(self.manager)
        response = self._invite()
        self.assertEqual(response.status_code, 200)
        partner = self._new_relative()
        self.assertEqual(partner.name, 'Sophie Roy')
        self.assertTrue(partner.user_ids._is_portal())
        member = self.deceased.family_member_ids.filtered(lambda m: m.partner_id == partner)
        self.assertEqual(member.portal_role, 'contributor')
        self.assertTrue(self._mails_to(partner))
        self.assertIn('Sophie Roy', response.text)

    def test_manager_cannot_read_the_invitation(self):
        self._login(self.manager)
        self._invite()
        mail = self._mails_to(self._new_relative())
        self.assertIn('token=', mail.body_html)
        message = mail.mail_message_id
        self.assertNotEqual(message.create_uid, self.manager)
        self.assertNotEqual(message.author_id, self.manager.partner_id)
        Message = self.env['mail.message'].with_user(self.manager)
        self.assertFalse(Message.search([('id', '=', message.id)]))
        with self.assertRaises(AccessError), mute_logger('odoo.addons.base.models.ir_access'):
            Message.browse(message.id).read(['body'])

    def test_manager_cannot_name_a_manager(self):
        self._login(self.manager)
        self._invite(portal_role='manager')
        self.assertFalse(self._new_relative())
        self._post('/proches/%d/role' % self.reader_member.id, portal_role='manager')
        self.assertEqual(self.reader_member.portal_role, 'reader')

    def test_invalid_relative_is_refused(self):
        self._login(self.manager)
        for values in ({'first_name': ''}, {'email': 'pas-un-courriel'}, {'relation': 'x'},
                       {'portal_role': 'x'}, {'last_name': 'http://exemple.test'}):
            self._invite(**values)
        self.assertEqual(len(self.deceased.family_member_ids), 2)

    def test_manager_cannot_change_managers(self):
        _user, other_manager = self._create_portal_relative('michel', 'manager')
        self._login(self.manager)
        for member in (self.manager_member, other_manager):
            self._post('/proches/%d/role' % member.id, portal_role='none')
            self.assertEqual(member.portal_role, 'manager')

    def test_manager_cannot_touch_another_family(self):
        stranger = self._add_relative(deceased=self.other_deceased)
        self._login(self.manager)
        for path in ('role', 'invitation'):
            response = self._post('/proches/%d/%s' % (stranger.id, path), portal_role='none')
            self.assertEqual(response.status_code, 404)
        self.assertEqual(stranger.portal_role, 'reader')

    def test_manager_gives_and_removes_access(self):
        member = self._add_relative(role='none')
        self._login(self.manager)
        self._post('/proches/%d/role' % member.id, portal_role='reader')
        self.assertEqual(member.portal_role, 'reader')
        user = member.partner_id.user_ids
        self.assertTrue(user)
        self.assertEqual(len(self._mails_to(member.partner_id)), 1)
        self._post('/proches/%d/role' % member.id, portal_role='none')
        self.assertFalse(self.Member._get_portal_member(user, self.deceased.id))
        self.assertTrue(user.active)

    def test_role_without_email_changes_nothing(self):
        member = self._add_relative(role='none', email=False)
        self._login(self.manager)
        self._post('/proches/%d/role' % member.id, portal_role='reader')
        self.assertEqual(member.portal_role, 'none')

    def test_taken_email_is_left_to_the_funeral_home(self):
        self._create_portal_relative('sophie', 'reader', deceased=self.other_deceased)
        partners = self.env['res.partner'].search_count([])
        self._login(self.manager)
        response = self._invite()
        self.assertIn('Le salon fera le suivi', response.text)
        self.assertEqual(self.env['res.partner'].search_count([]), partners)
        self.assertTrue(self.deceased.activity_ids)

    def test_invitation_cannot_be_repeated_at_once(self):
        member = self._add_relative()
        self._login(self.manager)
        self._post('/proches/%d/invitation' % member.id)
        self._post('/proches/%d/invitation' % member.id)
        self.assertEqual(len(self._mails_to(member.partner_id)), 1)

    def test_csrf_token_is_required(self):
        self._login(self.manager)
        response = self.url_open(self.url + '/proches/%d/role' % self.reader_member.id,
                                 data={'portal_role': 'none'})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.reader_member.portal_role, 'reader')
