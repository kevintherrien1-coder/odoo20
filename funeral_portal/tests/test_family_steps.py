from odoo.tests import HttpCase, tagged

from .common import FamilyCommon


@tagged('post_install', '-at_install')
class TestFamilySteps(FamilyCommon, HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._create_family_records()
        cls.manager, _member = cls._create_portal_relative('manon', 'manager')
        cls.reader, _member = cls._create_portal_relative('remi', 'contributor')
        cls.url = '/my/defunt/%d' % cls.deceased.id
        cls.step = cls.env['ofunero.family.step'].create({
            'name': 'Prévenir <le club>', 'url': 'https://exemple.test/club',
        })

    def _login(self, user):
        self.authenticate(user.login, user.login + '-password')

    def _tick(self, user, step=None, done='1', url=None):
        self._login(user)
        return self.url_open('%s/demarches/%d' % (url or self.url, (step or self.step).id),
                             data={'csrf_token': self.csrf_token(), 'done': done})

    def _done(self):
        return self.env['ofunero.family.step.done'].search([('case_id', '=', self.deceased.id)])

    def test_manager_reads_and_ticks_the_list(self):
        self._login(self.manager)
        page = self.url_open(self.url + '/demarches?liste=1').text
        self.assertIn('Prévenir &lt;le club&gt;', page)
        self.assertIn('href="https://exemple.test/club"', page)
        self.assertIn(self.url + '/demarches', self.url_open(self.url + '/autres').text)
        response = self._tick(self.manager)
        # Back to the next step left to do.
        self.assertTrue(response.url.endswith('/demarches'))
        self._tick(self.manager)
        self.assertEqual(self._done().step_id, self.step)
        self.assertEqual(self._done().done_by_id, self.manager.partner_id)
        self.assertIn('1 faite sur', ' '.join(self.url_open(self.url + '/autres').text.split()))
        self._tick(self.manager, done='0')
        self.assertFalse(self._done())

    def test_only_the_manager_sees_the_list(self):
        self._login(self.reader)
        self.assertEqual(self.url_open(self.url + '/demarches').status_code, 404)
        self.assertEqual(self._tick(self.reader).status_code, 404)
        self.assertNotIn('/demarches', self.url_open(self.url + '/autres').text)
        self.assertFalse(self._done())

    def test_steps_come_one_at_a_time(self):
        second = self.env['ofunero.family.step'].create({'name': 'Aviser la banque', 'sequence': 999})
        self._login(self.manager)
        steps = self.env['ofunero.family.step'].search([])
        first = steps[0]
        page = self.url_open(self.url + '/demarches').text
        self.assertIn('Prochaine démarche', page)
        self.assertIn('/demarches?n=%d' % steps[1].id, page)
        self.assertIn('/demarches?liste=1', page)
        self._tick(self.manager, step=first)
        page = ' '.join(self.url_open(self.url + '/demarches').text.split())
        self.assertIn('/demarches/%d' % steps[1].id, page)
        # Its place in the list, apart from what is done.
        self.assertIn('Démarche 2 sur %d · 1 déjà faite' % len(steps), page)
        later = ' '.join(self.url_open(self.url + '/demarches?n=%d' % second.id).text.split())
        self.assertIn('Démarche %d sur %d' % (steps.ids.index(second.id) + 1, len(steps)), later)
        list_page = self.url_open(self.url + '/demarches?liste=1').text
        self.assertIn('Aviser la banque', list_page)
        self.assertIn('/demarches/%d' % second.id, list_page)

    def test_other_family_is_not_found(self):
        other = '/my/defunt/%d' % self.other_deceased.id
        self.assertEqual(self._tick(self.manager, url=other).status_code, 404)
        self.assertEqual(self.url_open(other + '/demarches').status_code, 404)

    def test_inactive_step_is_hidden(self):
        self.step.active = False
        self.assertEqual(self._tick(self.manager).status_code, 404)
        self.assertNotIn('Prévenir', self.url_open(self.url + '/demarches').text)
        self.assertFalse(self._done())

    def test_csrf_token_is_required(self):
        self._login(self.manager)
        response = self.url_open('%s/demarches/%d' % (self.url, self.step.id), data={'done': '1'})
        self.assertEqual(response.status_code, 400)
        self.assertFalse(self._done())
