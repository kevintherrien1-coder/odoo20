from odoo.exceptions import UserError
from odoo.tests import Form, tagged

from odoo.addons.base.tests.common import BaseCommon


@tagged('post_install', '-at_install')
class TestRoomSlotFinder(BaseCommon):
    _test_user_groups = ('base.group_user', 'ofunero_roles.group_advisor')

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.home = cls.env['res.partner'].create({'name': 'Salon funéraire ABC', 'is_funeral_location': True})
        cls.salon, cls.chapel = cls.env['ofunero.room'].create([
            {'name': 'Salon Aurore', 'location_id': cls.home.id, 'sequence': 1},
            {'name': 'Chapelle', 'location_id': cls.home.id, 'sequence': 2},
        ])
        # 9 h to 13 h in Montréal.
        cls.env['ofunero.room.booking'].create({
            'name': 'Exposition Tremblay', 'room_id': cls.salon.id,
            'date_start': '2099-12-03 14:00:00', 'date_end': '2099-12-03 18:00:00',
        })
        cls.case = cls.env['ofunero.funeral.case'].create({'first_name': 'Jeanne', 'last_name': 'Gagnon'})

    def _finder(self, **vals):
        action = self.case.action_find_room_slot()
        Finder = self.env['ofunero.room.slot.finder'].with_context(action['context'], tz='America/Montreal')
        return Finder.create({
            'date_from': '2099-12-03', 'day_count': 1, 'duration': 2.0,
            'hour_from': 9.0, 'hour_to': 21.0, 'location_id': self.home.id, **vals,
        })

    def _slots(self, finder):
        return [(line.room_id, str(line.date_start), str(line.free_until)) for line in finder.line_ids]

    def test_free_periods_of_each_room(self):
        self.assertEqual(self._slots(self._finder()), [
            (self.chapel, '2099-12-03 14:00:00', '2099-12-04 02:00:00'),
            (self.salon, '2099-12-03 18:00:00', '2099-12-04 02:00:00'),
        ])

    def test_preparation_time_and_duration(self):
        self.salon.preparation_time = 60
        slots = self._slots(self._finder(duration=12.0))
        self.assertEqual(slots, [(self.chapel, '2099-12-03 14:00:00', '2099-12-04 02:00:00')])
        slots = self._slots(self._finder())
        self.assertIn((self.salon, '2099-12-03 19:00:00', '2099-12-04 02:00:00'), slots)

    def test_several_days(self):
        finder = self._finder(day_count=2)
        self.assertEqual(len(finder.line_ids), 4)
        self.assertIn('de 9 h à 21 h', finder.line_ids[-1].free_label)

    def test_book_a_free_period(self):
        finder = self._finder()
        line = finder.line_ids.filtered(lambda l: l.room_id == self.salon)
        line.date_start = '2099-12-03 19:00:00'
        self.assertEqual(str(line.date_end), '2099-12-03 21:00:00')
        with self.assertRaises(UserError):
            finder.action_book()
        line.selected = True
        finder.action_book()
        ceremony = self.case.operation_ids
        self.assertEqual(ceremony.event_type, 'funeral')
        self.assertEqual(ceremony.room_id, self.salon)
        self.assertEqual(ceremony.location_id, self.home)
        self.assertEqual(str(ceremony.date_start), '2099-12-03 19:00:00')
        self.assertEqual(self.case.funeral_date, ceremony.date_start)
        # The booked period is no longer free.
        self.assertIn((self.salon, '2099-12-03 21:00:00', '2099-12-04 02:00:00'), self._slots(self._finder()))

    def test_choose_and_book_from_the_form(self):
        # As in the window: the lines are only sent when « Réserver » saves it.
        action = self.case.action_find_room_slot()
        finder_form = Form(self.env['ofunero.room.slot.finder'].with_context(action['context'], tz='America/Montreal'))
        finder_form.date_from = '2099-12-03'
        finder_form.day_count = 1
        finder_form.location_id = self.home
        self.assertEqual(len(finder_form.line_ids), 2)
        with finder_form.line_ids.edit(1) as line:
            self.assertEqual(line.room_id, self.salon)
            line.selected = True
        finder_form.save().action_book()
        self.assertEqual(self.case.operation_ids.room_id, self.salon)
        self.assertEqual(str(self.case.operation_ids.date_start), '2099-12-03 18:00:00')
