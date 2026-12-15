from psycopg2 import IntegrityError

from odoo.exceptions import UserError, ValidationError
from odoo.tests import tagged
from odoo.tools import mute_logger

from odoo.addons.base.tests.common import BaseCommon


@tagged('post_install', '-at_install')
class TestDeathDeclaration(BaseCommon):
    _test_user_groups = ('base.group_user', 'base.group_partner_manager', 'ofunero_roles.group_advisor')

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.deceased = cls.env['ofunero.funeral.case'].create({
            'first_name': 'Jeanne', 'last_name': 'Tremblay',
            'birth_date': '1942-03-04', 'death_date': '2026-11-20', 'death_place': 'Alma',
        })
        Relative = cls.env['ofunero.family.member']
        for first_name, last_name, relation in (
            ('Arthur', 'Tremblay', 'father'), ('Rose', 'Gagnon', 'mother'),
            ('Paul', 'Roy', 'spouse'), ('Léa', 'Roy', 'grandchild'),
        ):
            Relative.create({
                'case_id': cls.deceased.id, 'first_name': first_name,
                'last_name': last_name, 'relation': relation,
            })

    def _open(self):
        action = self.deceased.action_open_death_declaration()
        return self.env[action['res_model']].browse(action['res_id'])

    def _complete(self, declaration, **values):
        declaration.write({
            'sex': 'female', 'birth_place': 'Alma', 'last_address': '1, rue des Pins, Alma',
            'marital_status': 'widowed', 'declarant_name': 'Marc Roy', 'declarant_phone': '418 555-0100',
            'disposition_mode': 'cremation', 'disposition_date': '2026-11-25',
            'disposition_place': 'Alma', **values,
        })

    def test_declaration_starts_from_the_file(self):
        declaration = self._open()
        self.assertEqual(declaration.first_name, 'Jeanne')
        self.assertEqual(str(declaration.death_date), '2026-11-20')
        self.assertEqual(declaration.father_last_name, 'Tremblay')
        self.assertEqual(declaration.mother_first_name, 'Rose')
        # The list does not know names at birth.
        self.assertFalse(declaration.mother_birth_name)
        self.assertEqual(declaration.spouse_first_name, 'Paul')
        self.assertEqual(self._open(), declaration)

    def test_names_are_read_from_a_contact_without_parts(self):
        deceased = self.env['res.partner'].create({'name': 'Léonard Norman Cohen', 'death_date': '2016-11-07'})
        case = self.env['ofunero.funeral.case'].create({'partner_id': deceased.id})
        action = case.action_open_death_declaration()
        declaration = self.env[action['res_model']].browse(action['res_id'])
        self.assertEqual(declaration.first_name, 'Léonard')
        self.assertEqual(declaration.last_name, 'Norman Cohen')
        # A single word cannot be split.
        alone = self.env['res.partner'].create({'name': 'Cher', 'death_date': '2026-01-01'})
        alone_case = self.env['ofunero.funeral.case'].create({'partner_id': alone.id})
        self.assertNotIn('first_name', declaration._get_deceased_values(alone_case))

    def test_filling_takes_the_file_of_the_deceased(self):
        declaration = self._open()
        declaration.write({'first_name': False, 'last_name': 'Roy', 'death_place': False})
        declaration.action_fill_from_obituary_list()
        self.assertEqual(declaration.first_name, 'Jeanne')
        self.assertEqual(declaration.last_name, 'Roy')
        self.assertEqual(declaration.death_place, 'Alma')

    def test_names_never_replace_typed_ones(self):
        declaration = self._open()
        declaration.write({'father_first_name': 'Joseph', 'mother_first_name': False})
        declaration.action_fill_from_obituary_list()
        self.assertEqual(declaration.father_first_name, 'Joseph')
        self.assertEqual(declaration.mother_first_name, 'Rose')

    def test_one_declaration_per_deceased(self):
        self._open()
        with self.assertRaises(IntegrityError), mute_logger('odoo.sql_db'):
            self.env['ofunero.death.declaration'].create({'case_id': self.deceased.id})

    def test_validation_needs_complete_information(self):
        declaration = self._open()
        self.assertIn('Dernier domicile', declaration.missing_information)
        with self.assertRaises(UserError):
            declaration.action_validate()
        self._complete(declaration)
        self.assertFalse(declaration.missing_information)
        declaration.action_validate()
        self.assertEqual(declaration.state, 'validated')
        self.assertEqual(declaration.validated_by, self.env.user)

    def test_validated_declaration_is_locked(self):
        declaration = self._open()
        self._complete(declaration)
        declaration.action_validate()
        with self.assertRaises(UserError):
            declaration.birth_place = 'Québec'
        declaration.action_reset_to_draft()
        declaration.birth_place = 'Québec'
        self.assertFalse(declaration.validated_by)

    def test_dates_and_time_are_checked(self):
        declaration = self._open()
        for values in (
            {'death_date': '1900-01-01'},
            {'birth_date': '2999-01-01'},
            {'union_date': '2000-01-01', 'dissolution_date': '1990-01-01'},
            {'death_time': '25:00'},
            {'death_time': '2 h'},
        ):
            with self.assertRaises(ValidationError, msg=values), self.env.cr.savepoint():
                declaration.write(values)
        declaration.death_time = '14:30'
