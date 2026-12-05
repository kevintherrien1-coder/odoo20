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

    def _login(self, user):
        self.authenticate(user.login, user.login + '-password')

    def _post(self, path, user=None, **data):
        self._login(user or self.manager)
        return self.url_open(self.url + path, data={'csrf_token': self.csrf_token(), **data})

    def _logs(self):
        return ' '.join(self.deceased.message_ids.mapped('body'))

    # The deceased: the manager corrects, one screen at a time

    def test_family_checks_the_details(self):
        self.deceased.write({'birth_date': '1942-03-04', 'birth_place': 'Alma'})
        self._login(self.manager)
        page = self.url_open(self.url + '/verifier').text
        self.assertIn('Est-ce que c', page)
        self.assertIn('Alma', page)
        self.assertIn(self.url + '/renseignements', page)
        self.assertIn('o_funeral_portal_correction_form', self.url_open(self.url + '/verifier?etape=erreur').text)

    def test_manager_edits_the_deceased_one_screen_at_a_time(self):
        response = self._post('/renseignements', etape='1', first_name='Jeanne', last_name='Roy',
                              birth_name='Tremblay')
        self.assertTrue(response.url.endswith('/renseignements?etape=2'))
        self.assertIn('Question 2 sur 3', response.text)
        self.assertEqual(self.deceased.deceased_name, 'Jeanne Roy')
        self.assertEqual(self.deceased.birth_name, 'Tremblay')
        self._post('/renseignements', etape='2', birth_date='1942-03-04', birth_place='Alma')
        response = self._post('/renseignements', etape='3', death_date='2026-11-20', death_place='Québec')
        self.assertTrue(response.url.endswith('/merci'))
        self.assertIn('Les renseignements sont à jour', response.text)
        self.assertEqual(str(self.deceased.birth_date), '1942-03-04')
        self.assertEqual(self.deceased.death_place, 'Québec')
        self.assertIn('1942-03-04', self._logs())
        # Back keeps the answers and saves nothing.
        response = self._post('/renseignements', etape='2', back='1', birth_place='Ailleurs')
        self.assertTrue(response.url.endswith('/renseignements?etape=1'))
        self.assertEqual(self.deceased.birth_place, 'Alma')

    def test_a_screen_saves_only_its_own_fields(self):
        self.deceased.birth_place = 'Alma'
        self._post('/renseignements', etape='3', death_place='Québec', birth_place='Ailleurs',
                   first_name='Autre', last_name='Nom')
        self.assertEqual(self.deceased.birth_place, 'Alma')
        self.assertEqual(self.deceased.death_place, 'Québec')
        self.assertEqual(self.deceased.deceased_name, 'Jeanne Tremblay')

    def test_published_obituary_locks_names_and_dates(self):
        self.deceased.write({'obituary_published': True, 'birth_date': '1942-03-04'})
        self._login(self.manager)
        page = self.url_open(self.url + '/renseignements?etape=1').text
        self.assertNotIn('name="first_name"', page)
        self.assertIn('/verifier?etape=erreur', page)
        self._post('/renseignements', etape='1', first_name='Autre', last_name='Nom')
        self._post('/renseignements', etape='2', birth_date='1950-01-01', birth_place='Alma')
        self.assertEqual(self.deceased.deceased_name, 'Jeanne Tremblay')
        self.assertEqual(str(self.deceased.birth_date), '1942-03-04')
        self.assertEqual(self.deceased.birth_place, 'Alma')

    def test_invalid_details_change_nothing_and_keep_what_was_typed(self):
        for etape, values in (
            ('2', {'birth_date': '2999-01-01'}),
            ('2', {'birth_date': 'hier'}),
            ('1', {'first_name': 'Jeanne', 'last_name': ''}),
            ('1', {'first_name': 'Jeanne', 'last_name': 'www.exemple.test'}),
            ('2', {'birth_place': 'x' * 200}),
        ):
            response = self._post('/renseignements', etape=etape, **{'birth_name': 'Gardé', 'birth_place': 'Gardé', **values})
            self.assertIn('alert-danger', response.text, values)
            if 'birth_place' not in values:
                self.assertIn('Gardé', response.text, values)
            self.assertEqual(self.deceased.deceased_name, 'Jeanne Tremblay', values)
            self.assertFalse(self.deceased.birth_date, values)
            self.assertFalse(self.deceased.birth_place, values)
        self.deceased.death_date = '1990-01-01'
        response = self._post('/renseignements', etape='2', birth_date='2000-01-01')
        self.assertIn('alert-danger', response.text)
        self.assertFalse(self.deceased.birth_date)

    def test_only_listed_fields_are_written(self):
        self._post('/renseignements', etape='1', obituary_published='1', is_deceased='', email='x@example.com',
                   name='Pirate', first_name='Jeanne', last_name='Tremblay')
        self.assertFalse(self.deceased.obituary_published)
        self.assertTrue(self.deceased.is_deceased)
        self.assertFalse(self.deceased.partner_id.email)
        self.assertEqual(self.deceased.deceased_name, 'Jeanne Tremblay')

    def test_correction_request_reaches_the_funeral_home(self):
        response = self._post('/correction', correction='La date de naissance est le 5 <b>mars</b>.')
        self.assertIn('envoyé au salon', response.text)
        self.assertTrue(response.url.endswith('/merci'))
        activity = self.deceased.activity_ids
        self.assertEqual(len(activity), 1)
        self.assertIn('&lt;b&gt;mars', activity.note)

    def test_empty_correction_is_refused(self):
        response = self._post('/correction', correction='  ')
        self.assertTrue(response.url.endswith('/verifier'))
        self.assertIn('alert-danger', response.text)
        self.assertFalse(self.deceased.activity_ids)

    def test_reader_cannot_edit_ask_or_invite(self):
        for path in ('/renseignements', '/correction', '/proches'):
            response = self._post(path, user=self.reader, correction='x', first_name='A', last_name='B',
                                  birth_place='Alma', etape='2')
            self.assertEqual(response.status_code, 404, path)
        self.assertFalse(self.deceased.birth_place)
        self.assertEqual(self.url_open(self.url + '/renseignements').status_code, 404)
        self.assertNotIn('/renseignements', self.url_open(self.url + '/verifier').text)
        page = self.url_open(self.url + '/verifier?etape=erreur').text
        self.assertNotIn('o_funeral_portal_correction_form', page)
        self.assertIn('Parlez-en', page)
