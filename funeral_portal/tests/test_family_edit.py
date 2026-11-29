from odoo.tests import HttpCase, tagged

from .common import FamilyCommon


@tagged('post_install', '-at_install')
class TestFamilyEdit(FamilyCommon, HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._create_family_records()
        cls.manager, cls.manager_member = cls._create_portal_relative('manon', 'manager')
        cls.reader, cls.reader_member = cls._create_portal_relative('remi', 'reader')
        cls.url = '/my/defunt/%d' % cls.deceased.id

    def _post(self, path, user=None, **data):
        user = user or self.manager
        self.authenticate(user.login, user.login + '-password')
        return self.url_open(self.url + path, data={'csrf_token': self.csrf_token(), **data})

    def _logs(self):
        return ' '.join(self.deceased.message_ids.mapped('body'))

    def _add(self, **values):
        return self._post('/proches', **{
            'first_name': 'Arthur', 'last_name': 'Tremblay', 'relation': 'father',
            'portal_role': 'none', **values,
        })

    def _relative_named(self, name):
        return self.deceased.family_member_ids.filtered(lambda member: member.partner_id.name == name)

    def _edit(self, member, **values):
        return self._post('/proches/%d/fiche' % member.id, **values)

    # The deceased

    def test_manager_edits_the_deceased_before_publication(self):
        response = self._post(
            '/renseignements', first_name='Jeanne', last_name='Roy', birth_name='Tremblay',
            birth_date='1942-03-04', death_date='2026-11-20', birth_place='Alma', death_place='Québec')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.deceased.name, 'Jeanne Roy')
        self.assertEqual(self.deceased.birth_name, 'Tremblay')
        self.assertEqual(str(self.deceased.birth_date), '1942-03-04')
        self.assertEqual(self.deceased.death_place, 'Québec')
        self.assertIn('1942-03-04', self._logs())
        self.assertIn('Les changements sont enregistrés', response.text)

    def test_published_obituary_locks_names_and_dates(self):
        self.deceased.write({'obituary_published': True, 'birth_date': '1942-03-04'})
        self._post('/renseignements', first_name='Autre', last_name='Nom', birth_date='1950-01-01',
                   birth_place='Alma')
        self.assertEqual(self.deceased.name, 'Jeanne Tremblay')
        self.assertEqual(str(self.deceased.birth_date), '1942-03-04')
        self.assertEqual(self.deceased.birth_place, 'Alma')

    def test_correction_request_reaches_the_funeral_home(self):
        self.deceased.obituary_published = True
        response = self._post('/correction', correction='La date de naissance est le 5 <b>mars</b>.')
        self.assertIn('transmise au salon', response.text)
        activity = self.deceased.activity_ids
        self.assertEqual(len(activity), 1)
        self.assertIn('&lt;b&gt;mars', activity.note)

    def test_invalid_details_change_nothing(self):
        for values in (
            {'birth_date': '2999-01-01'},
            {'birth_date': 'hier'},
            {'birth_date': '2000-01-01', 'death_date': '1990-01-01'},
            {'first_name': 'Jeanne'},
            {'first_name': 'Jeanne', 'last_name': 'www.exemple.test'},
            {'birth_place': 'x' * 200},
        ):
            self._post('/renseignements', **{'death_place': 'Alma', **values})
            self.assertEqual(self.deceased.name, 'Jeanne Tremblay', values)
            self.assertFalse(self.deceased.birth_date, values)
            self.assertFalse(self.deceased.death_place, values)

    def test_only_listed_fields_are_written(self):
        self._post('/renseignements', obituary_published='1', is_deceased='', email='x@example.com',
                   name='Pirate')
        self.assertFalse(self.deceased.obituary_published)
        self.assertTrue(self.deceased.is_deceased)
        self.assertFalse(self.deceased.email)
        self.assertEqual(self.deceased.name, 'Jeanne Tremblay')

    def test_reader_cannot_edit(self):
        member = self._add_relative(role='none')
        for path in ('/renseignements', '/correction', '/proches', '/proches/%d/fiche' % member.id):
            response = self._post(path, user=self.reader, birth_place='Alma', correction='x',
                                  first_name='A', last_name='B')
            self.assertEqual(response.status_code, 404, path)
        self.assertFalse(self.deceased.birth_place)
        self.assertEqual(member.partner_id.name, 'Marc Roy')
        page = self.url_open(self.url).text
        self.assertNotIn('o_funeral_portal_deceased_form', page)
        self.assertNotIn('/fiche', page)

    # The relatives

    def test_manager_adds_a_late_parent(self):
        response = self._add(birth_date='1915-06-01', death_date='1988-02-03')
        self.assertIn('Le proche est ajouté', response.text)
        member = self._relative_named('Arthur Tremblay')
        partner = member.partner_id
        self.assertEqual(member.relation, 'father')
        self.assertEqual(member.portal_role, 'none')
        self.assertTrue(member.is_family_editable)
        self.assertEqual(str(partner.death_date), '1988-02-03')
        self.assertFalse(partner.is_deceased)
        self.assertFalse(partner.parent_id)
        self.assertFalse(partner.user_ids)
        self.assertFalse(self._mails_to(partner))

    def test_dead_relative_gets_no_access(self):
        self._add(death_date='1988-02-03', portal_role='reader', email='arthur@example.com')
        self.assertFalse(self._relative_named('Arthur Tremblay'))

    def test_access_needs_an_email(self):
        self._add(portal_role='reader')
        self.assertFalse(self._relative_named('Arthur Tremblay'))

    def test_manager_edits_a_relative(self):
        self._add()
        member = self._relative_named('Arthur Tremblay')
        self._edit(member, first_name='Arthur', last_name='Gagnon', birth_date='1915-06-01',
                   death_date='', relation='other', email='x@example.com')
        self.assertEqual(member.partner_id.name, 'Arthur Gagnon')
        self.assertEqual(str(member.partner_id.birth_date), '1915-06-01')
        self.assertEqual(member.relation, 'other')
        self.assertFalse(member.partner_id.email)
        self.assertIn('Tremblay -&gt; Gagnon', self._logs())

    def test_death_date_removes_the_role(self):
        member = self._add_relative(role='reader')
        self._edit(member, death_date='2020-01-01')
        self.assertEqual(member.portal_role, 'none')

    def test_protected_relatives_are_left_alone(self):
        shared = self._add_relative(role='none')
        self.Member.create({
            'deceased_id': self.other_deceased.id, 'partner_id': shared.partner_id.id,
            'relation': 'other',
        })
        locked = self._add_relative(role='none', name='Luc Roy', email='luc@example.com')
        locked.is_family_editable = False
        _user, other_manager = self._create_portal_relative('michel', 'manager')
        for member in (shared, locked, other_manager, self.reader_member, self.manager_member):
            name = member.partner_id.name
            self.assertFalse(member._is_relative_editable(), name)
            self._edit(member, birth_date='1950-01-01')
            self.assertFalse(member.partner_id.birth_date, name)

    def test_account_makes_a_relative_protected(self):
        self.assertFalse(self.reader_member.is_family_editable)
        # Even when the box is checked by mistake.
        self.reader_member.is_family_editable = True
        self._edit(self.reader_member, first_name='Pirate', last_name='Pirate')
        self.assertEqual(self.reader.partner_id.name, 'Remi')

    def test_relative_of_another_family_is_not_found(self):
        stranger = self._add_relative(role='none', deceased=self.other_deceased)
        response = self._edit(stranger, birth_date='1950-01-01')
        self.assertEqual(response.status_code, 404)
        self.assertFalse(stranger.partner_id.birth_date)
