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

    # The deceased: the family checks, the funeral home corrects

    def test_family_checks_the_details(self):
        self.deceased.write({'birth_date': '1942-03-04', 'birth_place': 'Alma'})
        self._login(self.manager)
        page = self.url_open(self.url + '/verifier').text
        self.assertIn('Est-ce que c', page)
        self.assertIn('Alma', page)
        self.assertIn('/verifier?etape=erreur', page)
        self.assertIn('o_funeral_portal_correction_form', self.url_open(self.url + '/verifier?etape=erreur').text)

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

    def test_family_no_longer_edits_the_details(self):
        for path in ('/renseignements', '/avis/proches'):
            response = self._post(path, birth_place='Alma', first_name='A', last_name='B', relation='uncle')
            self.assertEqual(response.status_code, 404, path)
        self.assertFalse(self.deceased.birth_place)

    def test_reader_cannot_ask_or_invite(self):
        for path in ('/correction', '/proches'):
            response = self._post(path, user=self.reader, correction='x', first_name='A', last_name='B')
            self.assertEqual(response.status_code, 404, path)
        page = self.url_open(self.url + '/verifier?etape=erreur').text
        self.assertNotIn('o_funeral_portal_correction_form', page)
        self.assertIn('Parlez-en', page)
