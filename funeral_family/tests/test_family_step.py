from psycopg2 import IntegrityError

from odoo.exceptions import ValidationError
from odoo.tests import tagged
from odoo.tools import mute_logger

from odoo.addons.base.tests.common import BaseCommon


@tagged('post_install', '-at_install')
class TestFamilyStep(BaseCommon):
    _test_user_groups = ('base.group_user', 'base.group_partner_manager', 'ofunero_roles.group_advisor')

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.deceased = cls.env['ofunero.funeral.case'].create({'first_name': 'Jeanne', 'last_name': 'Tremblay'})
        cls.step = cls.env['ofunero.family.step'].create({'name': 'Prévenir le club'})

    def test_starting_list_links_to_web_pages(self):
        step = self.env.ref('funeral_family.step_will')
        self.assertTrue(step.url.startswith('https://'))

    def test_only_web_links_are_accepted(self):
        for url in ('javascript:alert(1)', 'data:text/html,x', 'www.exemple.test'):
            with self.assertRaises(ValidationError, msg=url), self.env.cr.savepoint():
                self.step.url = url
        self.step.url = 'https://exemple.test'

    def test_a_step_is_done_once_per_deceased(self):
        values = {'case_id': self.deceased.id, 'step_id': self.step.id}
        done = self.env['ofunero.family.step.done'].create(values)
        self.assertEqual(done.done_by_id, self.env.user.partner_id)
        self.assertEqual(self.deceased.family_step_done_ids, done)
        with self.assertRaises(IntegrityError), mute_logger('odoo.sql_db'):
            self.env['ofunero.family.step.done'].create(values)
