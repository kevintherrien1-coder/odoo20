from psycopg2 import IntegrityError

from odoo.exceptions import AccessError, ValidationError
from odoo.tests import Form, new_test_user, tagged
from odoo.tools import mute_logger

from odoo.addons.base.tests.common import BaseCommon


@tagged('post_install', '-at_install')
class TestFamily(BaseCommon):
    _test_user_groups = ('base.group_user', 'base.group_partner_manager')

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.deceased = cls.env['res.partner'].create({
            'first_name': 'Jeanne',
            'last_name': 'Tremblay',
            'is_deceased': True,
        })
        cls.relative = cls.env['res.partner'].create({
            'first_name': 'Marc',
            'last_name': 'Gagnon',
        })
        cls.Member = cls.env['ofunero.family.member']

    def _add_member(self, partner=None, **values):
        return self.Member.create({
            'deceased_id': self.deceased.id,
            'partner_id': (partner or self.relative).id,
            'relation': 'child',
            **values,
        })

    def test_name_is_composed_from_its_parts(self):
        self.assertEqual(self.deceased.name, 'Jeanne Tremblay')
        partner = self.env['res.partner'].create({'last_name': ' Roy '})
        self.assertEqual(partner.name, 'Roy')
        partner = self.env['res.partner'].create({
            'name': 'Ignored', 'first_name': 'Paul', 'last_name': 'Roy',
        })
        self.assertEqual(partner.name, 'Paul Roy')

    def test_single_part_keeps_the_existing_name(self):
        partner = self.env['res.partner'].create({'name': 'Luc Fortin'})
        partner.first_name = 'Luc'
        self.assertEqual(partner.name, 'Luc Fortin')
        with Form(partner) as form:
            form.first_name = 'Lucien'
            self.assertEqual(form.name, 'Luc Fortin')
            form.last_name = 'Fortin'
            self.assertEqual(form.name, 'Lucien Fortin')
        self.assertEqual(partner.name, 'Lucien Fortin')

    def test_name_follows_its_parts_on_write(self):
        partners = self.deceased + self.relative
        partners.write({'last_name': 'Bouchard'})
        self.assertEqual(partners.mapped('name'), ['Jeanne Bouchard', 'Marc Bouchard'])

    def test_name_without_parts_is_kept(self):
        partner = self.env['res.partner'].create({'name': 'Luc Fortin'})
        partner.birth_name = 'Roy'
        self.assertEqual(partner.name, 'Luc Fortin')
        self.relative.write({'first_name': False, 'last_name': False})
        self.assertEqual(self.relative.name, 'Marc Gagnon')

    def test_form_composes_the_name(self):
        with Form(self.env['res.partner']) as form:
            form.first_name = 'Anne'
            form.last_name = 'Lavoie'
            self.assertEqual(form.name, 'Anne Lavoie')

    def test_family_is_listed_on_the_deceased(self):
        member = self._add_member()
        self.assertEqual(self.deceased.family_member_ids, member)
        self.assertEqual(member.portal_role, 'none')
        self.assertFalse(self.relative.is_deceased)
        self.assertFalse(self.relative.parent_id)

    def test_dates_are_saved_on_the_contact(self):
        member = self._add_member(relation='father', birth_date='1920-05-04', death_date='1990-01-02')
        self.assertEqual(str(self.relative.birth_date), '1920-05-04')
        self.assertEqual(str(self.relative.death_date), '1990-01-02')
        self.assertEqual(member.partner_id, self.relative)

    def test_one_link_per_relative(self):
        self._add_member()
        with self.assertRaises(IntegrityError), mute_logger('odoo.sql_db'):
            self._add_member(relation='sibling')

    def test_deceased_is_not_their_own_relative(self):
        with self.assertRaises(IntegrityError), mute_logger('odoo.sql_db'):
            self._add_member(partner=self.deceased)

    def test_dead_relative_cannot_access_the_portal(self):
        self.relative.death_date = '1990-01-02'
        with self.assertRaises(ValidationError):
            self._add_member(portal_role='reader')

    def test_portal_user_has_no_direct_access(self):
        self._add_member(portal_role='manager')
        portal_user = new_test_user(self.env, login='family_portal', groups='base.group_portal')
        with self.assertRaises(AccessError):
            self.Member.with_user(portal_user).search([])
