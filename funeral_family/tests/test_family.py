from psycopg2 import IntegrityError

from odoo.exceptions import AccessError, ValidationError
from odoo.tests import new_test_user, tagged
from odoo.tools import mute_logger

from odoo.addons.base.tests.common import BaseCommon


@tagged('post_install', '-at_install')
class TestFamily(BaseCommon):
    _test_user_groups = ('base.group_user', 'base.group_partner_manager', 'ofunero_roles.group_advisor')

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.case = cls.env['ofunero.funeral.case'].create({
            'first_name': 'Jeanne', 'last_name': 'Tremblay', 'death_date': '2026-11-20',
        })
        cls.relative = cls.env['res.partner'].create({'first_name': 'Marc', 'last_name': 'Gagnon'})
        cls.Member = cls.env['ofunero.family.member']

    def _add_member(self, partner=None, **values):
        return self.Member.create({
            'case_id': self.case.id,
            'partner_id': (partner or self.relative).id,
            'relation': 'child',
            **values,
        })

    def _add(self, first_name, relation='grandchild', **values):
        return self.Member.create({
            'case_id': self.case.id,
            'first_name': first_name,
            'last_name': 'Roy',
            'relation': relation,
            **values,
        })

    def _names(self):
        return self.case._get_obituary_relatives().mapped('first_name')

    def test_member_takes_the_names_of_its_contact(self):
        member = self._add_member()
        self.assertEqual(self.case.family_member_ids, member)
        self.assertEqual((member.first_name, member.last_name), ('Marc', 'Gagnon'))
        self.assertEqual(member.portal_role, 'none')
        self.assertTrue(member.in_obituary)

    def test_relative_of_the_obituary_creates_no_contact(self):
        partners = self.env['res.partner'].search_count([])
        relative = self._add('Léa', 'niece')
        self.assertEqual(relative.display_name, 'Léa Roy')
        self.assertFalse(relative.partner_id)
        self.assertEqual(self.env['res.partner'].search_count([]), partners)

    def test_relative_needs_a_name(self):
        with self.assertRaises(ValidationError):
            self.Member.create({'case_id': self.case.id, 'first_name': 'Léa', 'relation': 'niece'})

    def test_one_link_per_contact(self):
        self._add_member()
        with self.assertRaises(IntegrityError), mute_logger('odoo.sql_db'):
            self._add_member(relation='sibling')

    def test_person_is_not_their_own_relative(self):
        with self.assertRaises(ValidationError):
            self._add_member(partner=self.case.partner_id)

    def test_dead_relative_cannot_access_the_portal(self):
        self.relative.death_date = '1990-01-02'
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self._add_member(portal_role='reader')
        with self.assertRaises(ValidationError):
            self._add('Jean', 'uncle', is_predeceased=True, portal_role='reader')

    def test_portal_user_has_no_direct_access(self):
        self._add_member(portal_role='manager')
        portal_user = new_test_user(self.env, login='family_portal', groups='base.group_portal')
        with self.assertRaises(AccessError):
            self.Member.with_user(portal_user).search([])

    def test_relatives_are_ordered_by_relation(self):
        self._add('Oncle', 'uncle')
        self._add('Petit')
        self._add('Conjointe', 'spouse')
        self._add('Absent', in_obituary=False)
        self.assertEqual(self._names(), ['Conjointe', 'Petit', 'Oncle'])

    def test_draft_obituary_names_the_relatives(self):
        self.case.write({'birth_date': '1942-03-01', 'death_place': 'Alma'})
        self._add('Paul', 'spouse', last_name='Côté')
        self._add('Anne', 'child', companion_name='Marc <b>Tremblay</b>')
        self._add('Luc', 'child')
        self._add('Jean', 'sibling', is_predeceased=True)
        self._add('Absent', 'friend', in_obituary=False)
        self.case.action_generate_obituary()
        text = self.case.obituary_html
        self.assertIn('À Alma, le 20 novembre 2026, à l\'âge de 84 ans, est décédé(e) Jeanne Tremblay.', text)
        self.assertIn('son conjoint ou sa conjointe Paul Côté', text)
        self.assertIn('ses enfants Anne Roy (Marc &lt;b&gt;Tremblay&lt;/b&gt;) et Luc Roy', text)
        self.assertIn('son frère ou sa sœur feu Jean Roy', text)
        self.assertNotIn('Absent', text)

    def test_draft_obituary_before_the_death(self):
        case = self.env['ofunero.funeral.case'].create({'first_name': 'Paul', 'last_name': 'Roy'})
        case.action_generate_obituary()
        self.assertIn('[à compléter]', case.obituary_html)

    def test_moving_stays_within_the_relation(self):
        self._add('Conjointe', 'spouse')
        first = self._add('Anne')
        self._add('Bruno')
        last = self._add('Chloé')
        self.assertTrue(last._move(-1))
        self.assertEqual(self._names(), ['Conjointe', 'Anne', 'Chloé', 'Bruno'])
        self.assertFalse(first._move(-1))
        self.assertTrue(first._move(1))
        self.assertEqual(self._names(), ['Conjointe', 'Chloé', 'Anne', 'Bruno'])
