from odoo.tests import HttpCase, tagged

from .common import FamilyCommon


@tagged('post_install', '-at_install')
class TestFamilyObituaryRelatives(FamilyCommon, HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._create_family_records()
        cls.manager, _member = cls._create_portal_relative('manon', 'manager')
        cls.reader, _member = cls._create_portal_relative('remi', 'contributor')
        cls.url = '/my/defunt/%d' % cls.deceased.id
        cls.Relative = cls.env['ofunero.family.member']

    def _create(self, first_name='Léa', relation='grandchild', deceased=None):
        return self.Relative.create({
            'case_id': (deceased or self.deceased).id,
            'first_name': first_name, 'last_name': 'Roy', 'relation': relation,
        })

    def _post(self, path, user=None, **data):
        user = user or self.manager
        self.authenticate(user.login, user.login + '-password')
        return self.url_open(self.url + '/avis/proches' + path, data={'csrf_token': self.csrf_token(), **data})

    def _add(self, **values):
        return self._post('', **{
            'first_name': 'Gaston', 'last_name': 'Roy', 'relation': 'uncle', **values,
        })

    def _listed(self):
        # The portal accesses of the tests are contacts: left out.
        return self.deceased.family_member_ids.filtered(lambda m: m.in_obituary and not m.partner_id)

    def test_manager_adds_a_relative_without_contact(self):
        partners = self.env['res.partner'].search_count([])
        response = self._add(companion_name='Lise Côté', is_predeceased='1', case_id='999999')
        self.assertIn('Gaston Roy est dans la liste', response.text)
        relative = self._listed()
        self.assertEqual(relative.relation, 'uncle')
        self.assertEqual(relative.companion_name, 'Lise Côté')
        self.assertTrue(relative.is_predeceased)
        self.assertEqual(self.env['res.partner'].search_count([]), partners)
        self.assertTrue(response.url.endswith('/avis/proches'))
        # The next addition proposes the same relation.
        page = self.url_open(self.url + '/avis/proches/ajouter').text
        self.assertIn('value="uncle" selected="selected"', page)

    def test_manager_adds_a_relative_in_two_questions(self):
        self.authenticate(self.manager.login, self.manager.login + '-password')
        add = self.url + '/avis/proches/ajouter'
        first = {'csrf_token': self.csrf_token(), 'step': '1', 'first_name': 'Gaston', 'last_name': 'Roy'}
        response = self.url_open(add, data=first)
        self.assertIn('alert-danger', response.text)
        self.assertIn('value="Gaston"', response.text)
        response = self.url_open(add, data={**first, 'relation': 'uncle'})
        self.assertIn('Quelques précisions sur Gaston', response.text)
        self.assertFalse(self._listed())
        response = self.url_open(add, data={
            'csrf_token': self.csrf_token(), 'step': '2', 'first_name': 'Gaston', 'last_name': 'Roy',
            'relation': 'uncle', 'companion_name': 'Lise Côté', 'is_predeceased': '1'})
        self.assertTrue(response.url.endswith('/avis/proches'))
        self.assertIn('Gaston Roy est dans la liste', response.text)
        self.assertEqual(self._listed().companion_name, 'Lise Côté')
        self.assertTrue(self._listed().is_predeceased)

    def test_invalid_relative_is_refused(self):
        for values in ({'first_name': ''}, {'last_name': ''}, {'relation': 'x'},
                       {'last_name': 'http://exemple.test'}, {'companion_name': 'x' * 200}):
            self._add(**values)
            self.assertFalse(self._listed(), values)

    def test_other_relation_keeps_its_precision(self):
        self._add(relation='other', relation_other='Filleul')
        self.assertEqual(self._listed().relation_other, 'Filleul')
        self._post('/%d' % self._listed().id, first_name='Gaston', last_name='Roy',
                   relation='cousin', relation_other='Filleul')
        self.assertFalse(self._listed().relation_other)

    def test_manager_edits_and_removes(self):
        relative = self._create()
        self.authenticate(self.manager.login, self.manager.login + '-password')
        list_page = self.url_open(self.url + '/avis/proches').text
        self.assertIn('/avis/proches/%d' % relative.id, list_page)
        self.assertIn('value="Léa"', self.url_open(self.url + '/avis/proches/%d' % relative.id).text)
        response = self._post('/%d' % relative.id, first_name='', last_name='Roy', relation='grandchild')
        self.assertIn('alert-danger', response.text)
        self.assertEqual(relative.first_name, 'Léa')
        self._post('/%d' % relative.id, first_name='Léonie', last_name='Roy', relation='grandchild')
        self.assertEqual(relative.first_name, 'Léonie')
        self.assertIn('Léa -&gt; Léonie', ' '.join(self.deceased.message_ids.mapped('body')))
        confirm = self.url_open(self.url + '/avis/proches/%d?etape=retirer' % relative.id).text
        self.assertIn('/avis/proches/%d/retrait' % relative.id, confirm)
        self.assertTrue(relative.exists())
        self._post('/%d/retrait' % relative.id)
        self.assertFalse(relative.exists())
        self.assertIn('a retiré Léonie Roy', ' '.join(self.deceased.message_ids.mapped('body')))

    def test_manager_changes_the_order(self):
        first = self._create('Anne')
        second = self._create('Bruno')
        self._post('/%d/ordre' % second.id, direction='up')
        self.assertEqual(self._listed()._sort_for_obituary(), second + first)

    def test_family_reads_the_list_but_cannot_change_it(self):
        relative = self._create()
        self.authenticate(self.reader.login, self.reader.login + '-password')
        page = self.url_open(self.url + '/avis/proches').text
        self.assertIn('Léa Roy', page)
        self.assertNotIn('/avis/proches/', page)
        for path in ('/ajouter', '/%d' % relative.id):
            self.assertEqual(self.url_open(self.url + '/avis/proches' + path).status_code, 404, path)
        for path in ('', '/ajouter', '/%d' % relative.id, '/%d/retrait' % relative.id, '/%d/ordre' % relative.id):
            response = self._post(path, user=self.reader, first_name='A', last_name='B',
                                  relation='uncle', direction='up')
            self.assertEqual(response.status_code, 404, path)
        self.assertEqual(self._listed(), relative)
        self.assertEqual(relative.first_name, 'Léa')

    def test_other_family_is_not_found(self):
        stranger = self._create(deceased=self.other_deceased)
        for path in ('/%d' % stranger.id, '/%d/retrait' % stranger.id, '/%d/ordre' % stranger.id):
            self.assertEqual(self._post(path, direction='up').status_code, 404, path)
        self.assertTrue(stranger.exists())
        self.assertNotIn('/avis/proches/%d' % stranger.id, self.url_open(self.url + '/avis/proches').text)
        self.assertEqual(self.url_open(self.url + '/avis/proches/%d' % stranger.id).status_code, 404)

    def test_markup_in_names_is_escaped(self):
        self._add(companion_name='<script>alert(1)</script>')
        self.assertNotIn('<script>alert(1)', self.url_open(self.url + '/avis/proches').text)
