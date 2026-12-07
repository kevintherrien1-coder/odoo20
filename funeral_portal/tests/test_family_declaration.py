from odoo.exceptions import AccessError
from odoo.tests import HttpCase, tagged
from odoo.tools import mute_logger

from odoo.addons.funeral_deceased.tests.common import TRACKER_MARKERS, enable_website_trackers

from .common import FamilyCommon

COMPLETE_FORM = {
    'first_name': 'Jeanne', 'last_name': 'Tremblay', 'sex': 'female', 'birth_date': '1942-03-04',
    'birth_place': 'Alma', 'last_address': '1, rue des Pins\r\nAlma', 'death_date': '2026-11-20',
    'death_time': '14:30', 'death_place': 'Alma', 'marital_status': 'widowed',
    'declarant_name': 'Manon Roy', 'declarant_phone': '418 555-0100',
}


@tagged('post_install', '-at_install')
class TestFamilyDeclaration(FamilyCommon, HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._create_family_records()
        cls.manager, _member = cls._create_portal_relative('manon', 'manager')
        cls.reader, _member = cls._create_portal_relative('remi', 'contributor')
        cls.url = '/my/defunt/%d/declaration' % cls.deceased.id
        cls.Declaration = cls.env['ofunero.death.declaration']

    def _login(self, user=None):
        user = user or self.manager
        self.authenticate(user.login, user.login + '-password')

    def _post(self, user=None, action='save', **values):
        self._login(user)
        return self.url_open(self.url, data={'csrf_token': self.csrf_token(), 'action': action, **values})

    def _declaration(self):
        return self.Declaration.search([('case_id', '=', self.deceased.id)])

    def test_family_pages_load_no_third_party_code(self):
        enable_website_trackers(self.env)
        self._login()
        base = '/my/defunt/%d' % self.deceased.id
        for url in (base, base + '/declaration', base + '/demarches'):
            page = self.url_open(url)
            self.assertEqual(page.status_code, 200, url)
            for marker in TRACKER_MARKERS:
                self.assertNotIn(marker, page.text, url)

    def test_opening_the_page_saves_nothing(self):
        self._login()
        response = self.url_open(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertIn('Commencer', response.text)
        response = self.url_open(self.url + '?etape=6')
        self.assertEqual(response.headers['Cache-Control'], 'no-store')
        # Proposed from the manager's own contact.
        self.assertIn('value="manon@example.com"', response.text)
        self.assertFalse(self._declaration())
        self.assertIn(self.url, self.url_open('/my/defunt/%d' % self.deceased.id).text)

    def test_names_of_the_deceased_are_not_asked_again(self):
        self._login()
        for expected in ('value="Jeanne"', 'value="Tremblay"'):
            self.assertIn(expected, self.url_open(self.url + '?etape=1').text)
        # A draft saved without them still proposes them.
        self._post(birth_place='Alma')
        page = self.url_open(self.url + '?etape=1').text
        self.assertIn('value="Jeanne"', page)
        self.assertIn('value="Tremblay"', page)
        self.assertFalse(self._declaration().first_name)

    def test_manager_saves_a_draft(self):
        response = self._post(**COMPLETE_FORM)
        self.assertIn('Le brouillon est enregistré', response.text)
        declaration = self._declaration()
        self.assertEqual(declaration.state, 'draft')
        self.assertEqual(declaration.last_address, '1, rue des Pins\nAlma')
        self.assertEqual(declaration.death_time, '14:30')
        logs = ' '.join(self.deceased.message_ids.mapped('body'))
        self.assertIn('a enregistré la déclaration', logs)
        self.assertNotIn('rue des Pins', logs)

    def test_manager_submits_a_complete_declaration(self):
        response = self._post(action='submit', **COMPLETE_FORM)
        self.assertIn('transmise au salon', response.text)
        self.assertEqual(self._declaration().state, 'submitted')
        self.assertEqual(len(self.deceased.activity_ids), 1)
        self._post(first_name='Autre')
        self.assertEqual(self._declaration().first_name, 'Jeanne')

    def test_incomplete_declaration_stays_a_draft(self):
        response = self._post(action='submit', etape='7', first_name='Jeanne')
        self.assertTrue(response.url.endswith('?etape=7'))
        self.assertIn('il en manque encore', response.text)
        self.assertEqual(self._declaration().state, 'draft')
        self.assertEqual(self._declaration().first_name, 'Jeanne')
        self.assertFalse(self.deceased.activity_ids)
        # Each missing answer leads to its own screen and box.
        self.assertIn('o_funeral_declaration_missing', response.text)
        self.assertIn('?etape=1&amp;champ=birth_date&amp;retour=1', response.text)
        self.assertIn('?etape=6&amp;champ=declarant_phone&amp;retour=1', response.text)
        self.assertNotIn('champ=first_name', response.text)

    def test_missing_answer_link_brings_back_to_the_review(self):
        self._post(action='submit', etape='7', first_name='Jeanne')
        page = self.url_open(self.url + '?etape=2&champ=death_place&retour=1').text
        self.assertIn('Il manque cette réponse', page)
        self.assertIn('Enregistrer et revenir', page)
        self.assertIn('name="retour"', page)
        self.assertRegex(page, r'id="o_funeral_declaration_death_place"[^>]*autofocus')
        response = self._post(action='next', etape='2', retour='1', death_place='Alma')
        self.assertTrue(response.url.endswith('?etape=7'))
        self.assertEqual(self._declaration().death_place, 'Alma')
        self.assertNotIn('champ=death_place', response.text)
        # Without it, the screens follow one another.
        response = self._post(action='next', etape='2', death_place='Alma')
        self.assertTrue(response.url.endswith('?etape=3'))

    def test_required_answers_are_marked(self):
        self._login()
        page = self.url_open(self.url + '?etape=1').text
        self.assertEqual(page.count('o_funeral_portal_required'), 5)
        self.assertNotIn('Il manque cette réponse', page)
        # Complete: nothing is missing on the last screen.
        self._post(**COMPLETE_FORM)
        review = self.url_open(self.url + '?etape=7').text
        self.assertNotIn('o_funeral_declaration_missing', review)
        self.assertNotIn('À remplir', review)

    def test_errors_keep_what_was_typed(self):
        for values in (
            {'birth_date': '2999-01-01'}, {'death_time': '99:99'}, {'sex': 'z'},
            {'declarant_email': 'pas-un-courriel'}, {'birth_place': 'x' * 200},
            {'birth_date': '2000-01-01', 'death_date': '1990-01-01'},
        ):
            response = self._post(action='next', etape='4', **{'spouse_first_name': 'Gardé', **values})
            self.assertIn('alert-danger', response.text, values)
            self.assertIn('value="Gardé"', response.text, values)
            self.assertFalse(self._declaration(), values)

    def test_one_question_at_a_time(self):
        response = self._post(action='next', etape='1', first_name='Jeanne', birth_place='Alma')
        self.assertTrue(response.url.endswith('?etape=2'))
        self.assertIn('Question 2 sur 6', response.text)
        response = self._post(action='back', etape='2', death_place='Alma')
        self.assertTrue(response.url.endswith('?etape=1'))
        declaration = self._declaration()
        self.assertEqual(declaration.birth_place, 'Alma')
        self.assertEqual(declaration.death_place, 'Alma')
        # A screen saves only its own answers.
        self._post(action='next', etape='3', marital_status='widowed')
        self.assertEqual(self._declaration().birth_place, 'Alma')
        response = self._post(action='stop', etape='3')
        self.assertTrue(response.url.endswith('/merci'))
        self.assertIn('Vos réponses sont gardées', response.text)
        review = self.url_open(self.url + '?etape=7').text
        self.assertIn('Envoyer au salon', review)
        self.assertIn('Veuf', review)

    def test_funeral_home_fields_are_ignored(self):
        self._post(state='validated', disposition_mode='burial', disposition_place='Ailleurs',
                   case_id=str(self.other_deceased.id), first_name='Jeanne')
        declaration = self._declaration()
        self.assertEqual(declaration.state, 'draft')
        self.assertFalse(declaration.disposition_mode)
        self.assertFalse(declaration.disposition_place)

    def test_names_come_from_the_obituary_list(self):
        self.env['ofunero.family.member'].create({
            'case_id': self.deceased.id, 'first_name': 'Arthur', 'last_name': 'Tremblay',
            'relation': 'father',
        })
        self._post(action='fill', father_first_name='', mother_first_name='Rose')
        self.assertEqual(self._declaration().father_first_name, 'Arthur')
        self.assertEqual(self._declaration().mother_first_name, 'Rose')

    def test_only_the_manager_reaches_the_declaration(self):
        self._login(self.reader)
        self.assertEqual(self.url_open(self.url).status_code, 404)
        self.assertEqual(self._post(self.reader, **COMPLETE_FORM).status_code, 404)
        self.assertFalse(self._declaration())
        self.assertNotIn('/declaration', self.url_open('/my/defunt/%d' % self.deceased.id).text)
        self._login()
        other = '/my/defunt/%d/declaration' % self.other_deceased.id
        self.assertEqual(self.url_open(other).status_code, 404)

    def test_no_direct_access_for_the_manager(self):
        self._post(**COMPLETE_FORM)
        with self.assertRaises(AccessError), mute_logger('odoo.addons.base.models.ir_access'):
            self.Declaration.with_user(self.manager).search([])

    def test_csrf_token_is_required(self):
        self._login()
        response = self.url_open(self.url, data={'first_name': 'Jeanne'})
        self.assertEqual(response.status_code, 400)
        self.assertFalse(self._declaration())

    def test_markup_is_escaped(self):
        response = self._post(declarant_name='"><script>alert(1)</script>')
        self.assertNotIn('<script>alert(1)', response.text)
