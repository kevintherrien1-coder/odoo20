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

    # The deceased

    def test_manager_edits_the_deceased_before_publication(self):
        response = self._post(
            '/renseignements', first_name='Jeanne', last_name='Roy', birth_name='Tremblay',
            birth_date='1942-03-04', death_date='2026-11-20', birth_place='Alma', death_place='Québec')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.deceased.deceased_name, 'Jeanne Roy')
        self.assertEqual(self.deceased.birth_name, 'Tremblay')
        self.assertEqual(str(self.deceased.birth_date), '1942-03-04')
        self.assertEqual(self.deceased.death_place, 'Québec')
        self.assertIn('1942-03-04', self._logs())
        self.assertIn('Les changements sont enregistrés', response.text)

    def test_published_obituary_locks_names_and_dates(self):
        self.deceased.write({'obituary_published': True, 'birth_date': '1942-03-04'})
        self._post('/renseignements', first_name='Autre', last_name='Nom', birth_date='1950-01-01',
                   birth_place='Alma')
        self.assertEqual(self.deceased.deceased_name, 'Jeanne Tremblay')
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
            {'first_name': 'Jeanne', 'last_name': ''},
            {'first_name': 'Jeanne', 'last_name': 'www.exemple.test'},
            {'birth_place': 'x' * 200},
        ):
            self._post('/renseignements', **{'death_place': 'Alma', **values})
            self.assertEqual(self.deceased.deceased_name, 'Jeanne Tremblay', values)
            self.assertFalse(self.deceased.birth_date, values)
            self.assertFalse(self.deceased.death_place, values)

    def test_only_listed_fields_are_written(self):
        self._post('/renseignements', obituary_published='1', is_deceased='', email='x@example.com',
                   name='Pirate')
        self.assertFalse(self.deceased.obituary_published)
        self.assertTrue(self.deceased.is_deceased)
        self.assertFalse(self.deceased.partner_id.email)
        self.assertEqual(self.deceased.deceased_name, 'Jeanne Tremblay')

    def test_reader_cannot_edit(self):
        for path in ('/renseignements', '/correction', '/proches'):
            response = self._post(path, user=self.reader, birth_place='Alma', correction='x',
                                  first_name='A', last_name='B')
            self.assertEqual(response.status_code, 404, path)
        self.assertFalse(self.deceased.birth_place)
        page = self.url_open(self.url).text
        self.assertNotIn('o_funeral_portal_deceased_form', page)
        self.assertNotIn('o_funeral_portal_family', page)
