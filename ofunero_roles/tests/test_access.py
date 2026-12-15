from datetime import timedelta

from odoo import fields
from odoo.exceptions import AccessError
from odoo.fields import Command
from odoo.tests import Form, TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestOfuneroAccess(TransactionCase):
    """Least privilege: an employee sees the cases of the day, not the family's papers."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()

        def user(login, *groups):
            return cls.env['res.users'].create({
                'name': login, 'login': login,
                'group_ids': [Command.set([cls.env.ref(group).id for group in groups])],
            })
        cls.employee = user('access_employee', 'ofunero_roles.group_employee')
        cls.advisor = user('access_advisor', 'ofunero_roles.group_advisor')
        cls.internal = user('access_internal', 'base.group_user')

        partner = cls.env['res.partner'].create({'name': 'Défunt accès'})
        cls.case = cls.env['ofunero.funeral.case'].create({'partner_id': partner.id})
        relative = cls.env['res.partner'].create({'name': 'Proche accès', 'email': 'proche@example.com'})
        cls.member = cls.env['ofunero.family.member'].create({
            'case_id': cls.case.id, 'partner_id': relative.id, 'relation': 'other'})
        cls.contract = cls.env['sale.order'].create({'partner_id': relative.id, 'case_id': cls.case.id})
        cls.declaration = cls.env['ofunero.death.declaration'].create({'case_id': cls.case.id})
        home = cls.env['res.partner'].create({'name': 'Salon accès', 'is_funeral_location': True})
        cls.room = cls.env['ofunero.room'].create({'name': 'Chapelle accès', 'location_id': home.id})
        start = fields.Datetime.now() + timedelta(days=1)
        cls.booking = cls.env['ofunero.room.booking'].create({
            'name': 'Exposition', 'room_id': cls.room.id, 'case_id': cls.case.id,
            'date_start': start, 'date_end': start + timedelta(hours=2),
        })

    def test_employee_reads_the_day(self):
        for record in (self.case, self.member, self.room, self.booking):
            record.with_user(self.employee).check_access('read')
        Form(self.case.with_user(self.employee))
        Form(self.booking.with_user(self.employee))

    def test_employee_does_not_reach_the_papers(self):
        for model in ('ofunero.death.declaration', 'ofunero.form', 'ofunero.form.sign',
                      'ofunero.condolence', 'ofunero.album.photo', 'ofunero.family.invite',
                      'ofunero.family.access.request', 'ofunero.trust.account'):
            self.assertFalse(self.env[model].with_user(self.employee).has_access('read'), model)
        self.assertFalse(self.contract.with_user(self.employee).has_access('read'))
        for record in (self.case, self.member, self.booking):
            self.assertFalse(record.with_user(self.employee).has_access('write'), record._name)
        with self.assertRaises(AccessError):
            self.member.with_user(self.employee).first_name = 'Changé'

    def test_advisor_has_the_case(self):
        for record in (self.case, self.member, self.declaration, self.booking):
            self.assertTrue(record.with_user(self.advisor).has_access('write'), record._name)
        for model in ('ofunero.form', 'ofunero.form.sign', 'ofunero.condolence', 'ofunero.album.photo'):
            self.assertTrue(self.env[model].with_user(self.advisor).has_access('read'), model)
        Form(self.case.with_user(self.advisor))

    def test_internal_user_without_role(self):
        self.assertFalse(self.case.with_user(self.internal).has_access('read'))
        self.assertTrue(self.case.with_user(self.env.ref('base.user_admin')).has_access('write'))

    def test_uninstall_gives_the_rows_back(self):
        access = self.env.ref('funeral_family.access_ofunero_death_declaration_internal')
        self.assertEqual(access.group_id, self.env.ref('ofunero_roles.group_advisor'))
        self.env['ir.access']._ofunero_restore_access_roles()
        self.assertEqual(access.group_id, self.env.ref('base.group_user'))
        self.env['ir.access']._ofunero_apply_access_roles()
        self.assertEqual(access.group_id, self.env.ref('ofunero_roles.group_advisor'))

    def test_employee_moves_the_transfer_along(self):
        place = self.env['res.partner'].create({
            'name': 'Hôpital accès', 'is_funeral_location': True, 'funeral_location_type': 'hospital'})
        transfer = self.env['ofunero.room.booking'].create({
            'name': 'Transfert accès', 'event_type': 'transfer', 'location_id': place.id,
            'case_id': self.case.id, 'date_start': fields.Datetime.now()})
        transfer.with_user(self.employee).action_start()
        self.assertEqual(transfer.state, 'in_progress')
        transfer.with_user(self.employee).action_mark_done()
        self.assertEqual(transfer.state, 'done')
        self.assertEqual(transfer.done_user_id, self.employee)
        with self.assertRaises(AccessError):
            transfer.with_user(self.internal).action_reopen()
