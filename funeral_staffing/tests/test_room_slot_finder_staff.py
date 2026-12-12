from odoo.fields import Command
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestRoomSlotFinderStaff(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.celebrant = cls.env['ofunero.staff.role'].create({'name': 'Célébrant test'})
        cls.bearer = cls.env['ofunero.staff.role'].create({'name': 'Porteur test'})
        cls.alice, cls.bob = cls.env['hr.employee'].create([
            {'name': 'Alice Test', 'funeral_role_ids': [Command.set(cls.celebrant.ids)]},
            {'name': 'Bob Test', 'funeral_role_ids': [Command.set(cls.celebrant.ids)]},
        ])
        home = cls.env['res.partner'].create({'name': 'Salon test', 'is_funeral_location': True})
        cls.room = cls.env['ofunero.room'].create({'name': 'Chapelle test', 'location_id': home.id})
        # Alice officiates elsewhere from 14 h to 16 h (Montréal).
        cls.env['ofunero.room.booking'].create({
            'name': 'Cérémonie ailleurs', 'location_id': home.id,
            'date_start': '2099-12-03 19:00:00', 'date_end': '2099-12-03 21:00:00',
            'shift_ids': [Command.create({'role_id': cls.celebrant.id, 'employee_id': cls.alice.id})],
        })
        cls.finder = cls.env['ofunero.room.slot.finder'].with_context(tz='America/Montreal').create({
            'date_from': '2099-12-03', 'day_count': 1, 'duration': 2.0, 'hour_from': 9.0, 'hour_to': 21.0,
            'location_id': home.id, 'role_ids': [Command.set((cls.celebrant | cls.bearer).ids)],
        })

    def test_free_staff_per_role(self):
        line = self.finder.line_ids
        self.assertEqual(len(line), 1)
        self.assertEqual(line.staff_label, 'Célébrant test : 2 · Porteur test : 0')
        self.assertTrue(line.staff_missing)
        line.date_start = '2099-12-03 19:30:00'
        self.assertEqual(line.staff_label, 'Célébrant test : 1 · Porteur test : 0')
