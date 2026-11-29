from odoo.tests import tagged

from odoo.addons.base.tests.common import BaseCommon


@tagged('post_install', '-at_install')
class TestObituaryRelative(BaseCommon):
    _test_user_groups = ('base.group_user', 'base.group_partner_manager')

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.deceased = cls.env['res.partner'].create({'name': 'Jeanne Tremblay', 'is_deceased': True})
        cls.Relative = cls.env['ofunero.obituary.relative']

    def _add(self, first_name, relation='grandchild'):
        return self.Relative.create({
            'deceased_id': self.deceased.id,
            'first_name': first_name,
            'last_name': 'Roy',
            'relation': relation,
        })

    def _names(self):
        return self.deceased.obituary_relative_ids._sort_for_obituary().mapped('first_name')

    def test_adding_creates_no_contact(self):
        partners = self.env['res.partner'].search_count([])
        relative = self._add('Léa', 'aunt')
        self.assertEqual(relative.display_name, 'Léa Roy')
        self.assertEqual(self.env['res.partner'].search_count([]), partners)
        self.assertFalse(self.deceased.family_member_ids)

    def test_relatives_are_ordered_by_relation(self):
        self._add('Oncle', 'uncle')
        self._add('Petit')
        self._add('Conjointe', 'spouse')
        self.assertEqual(self._names(), ['Conjointe', 'Petit', 'Oncle'])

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
