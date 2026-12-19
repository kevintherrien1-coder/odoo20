from odoo.exceptions import ValidationError
from odoo.tests import tagged
from odoo.tools import mute_logger

from odoo.addons.base.tests.common import BaseCommon


@tagged('post_install', '-at_install')
class TestRoomBooking(BaseCommon):
    _test_user_groups = ('base.group_user', 'ofunero_roles.group_advisor')

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Booking = cls.env['ofunero.room.booking']
        cls.home, cls.cemetery = cls.env['res.partner'].create([
            {'name': 'Salon funéraire ABC', 'is_funeral_location': True},
            {'name': 'Cimetière Saint-Michel', 'is_funeral_location': True},
        ])
        cls.salon, cls.chapel = cls.env['ofunero.room'].create([
            {'name': 'Salon Aurore', 'capacity': 80, 'location_id': cls.home.id},
            {'name': 'Chapelle', 'location_id': cls.home.id},
        ])
        cls.booking = cls.Booking.create({
            'name': 'Exposition Tremblay',
            'room_id': cls.salon.id,
            'date_start': '2099-12-03 14:00:00',
            'date_end': '2099-12-03 18:00:00',
        })
        cls.deceased = cls.env['ofunero.funeral.case'].create({'first_name': 'Jeanne', 'last_name': 'Tremblay'})
        cls.florist = cls.env['res.partner'].create({'name': 'Fleuriste'})

    def _book(self, start, end, room=None, **vals):
        return self.Booking.create({
            'name': 'Réunion',
            'room_id': (room or self.salon).id,
            'date_start': start,
            'date_end': end,
            **vals,
        })

    def test_overlapping_booking_is_refused(self):
        with self.assertRaisesRegex(ValidationError, 'Salon Aurore est déjà réservée'):
            self._book('2099-12-03 17:00:00', '2099-12-03 19:00:00')

    def test_booking_inside_another_is_refused(self):
        with self.assertRaises(ValidationError):
            self._book('2099-12-03 15:00:00', '2099-12-03 16:00:00')

    def test_back_to_back_booking_is_allowed(self):
        booking = self._book('2099-12-03 18:00:00', '2099-12-03 20:00:00')
        self.assertFalse(booking.conflict_booking_ids)

    def test_preparation_time_is_kept_free(self):
        self.salon.preparation_time = 30
        with self.assertRaises(ValidationError):
            self._book('2099-12-03 18:15:00', '2099-12-03 20:00:00')
        self._book('2099-12-03 18:30:00', '2099-12-03 20:00:00')

    def test_other_room_is_free(self):
        self._book('2099-12-03 14:00:00', '2099-12-03 18:00:00', room=self.chapel)

    def test_cancelled_booking_frees_the_room(self):
        self.booking.action_cancel()
        other = self._book('2099-12-03 15:00:00', '2099-12-03 16:00:00')
        with self.assertRaises(ValidationError):
            self.booking.action_confirm()
        self.assertEqual(other.state, 'confirmed')

    def test_moving_a_booking_onto_another_is_refused(self):
        other = self._book('2099-12-04 14:00:00', '2099-12-04 15:00:00')
        with self.assertRaises(ValidationError):
            other.write({'date_start': '2099-12-03 13:00:00', 'date_end': '2099-12-03 15:00:00'})

    def test_end_before_start_is_refused(self):
        with mute_logger('odoo.sql_db'), self.assertRaises(Exception):
            self._book('2099-12-05 15:00:00', '2099-12-05 14:00:00')

    def test_conflict_is_shown_before_saving(self):
        draft = self.Booking.new({
            'name': 'Réunion',
            'room_id': self.salon.id,
            'date_start': '2099-12-03 17:00:00',
            'date_end': '2099-12-03 19:00:00',
        })
        self.assertEqual(draft.conflict_booking_ids._origin, self.booking)

    def test_operation_needs_no_location(self):
        # A transfer or a preparation happens nowhere to book.
        booking = self._book('2099-12-05 15:00:00', '2099-12-05 16:00:00', room_id=False)
        self.assertFalse(booking.location_id)

    def test_room_sets_the_location(self):
        self.assertEqual(self.booking.location_id, self.home)
        self.assertEqual(self.salon.display_name, 'Salon funéraire ABC / Salon Aurore')

    def test_room_of_another_location_is_refused(self):
        with self.assertRaisesRegex(ValidationError, "n'appartient pas au lieu"):
            self._book('2099-12-05 15:00:00', '2099-12-05 16:00:00', location_id=self.cemetery.id)

    def test_delivery_service_is_unique_per_location(self):
        vals = {'location_id': self.home.id, 'supplier_id': self.florist.id, 'delivery_fee': 15}
        service = self.env['ofunero.delivery.service'].create(vals)
        self.assertEqual(self.home.delivery_service_ids, service)
        with mute_logger('odoo.sql_db'), self.assertRaises(Exception):
            self.env['ofunero.delivery.service'].create(vals)

    def test_room_needs_an_end(self):
        with self.assertRaises(ValidationError):
            self._book('2099-12-05 15:00:00', False)

    def test_booking_without_room_needs_no_end_and_never_conflicts(self):
        for _unused in range(2):
            self._book('2099-12-03 15:00:00', False, room_id=False, location_id=self.cemetery.id)

    def test_only_ceremonies_are_announced_by_default(self):
        ceremony = self._book(
            '2099-12-05 15:00:00', '2099-12-05 16:00:00',
            case_id=self.deceased.id, event_type='funeral',
        )
        self.assertTrue(ceremony.show_on_obituary)
        ceremony.event_type = 'reception'
        self.assertFalse(ceremony.show_on_obituary)
        ceremony.show_on_obituary = True
        self.assertTrue(ceremony.show_on_obituary)

    def test_ceremony_without_deceased_is_not_announced(self):
        booking = self._book('2099-12-05 15:00:00', '2099-12-05 16:00:00', event_type='funeral')
        self.assertFalse(booking.show_on_obituary)
        with self.assertRaises(ValidationError):
            booking.show_on_obituary = True

    def test_deceased_opens_calendar_of_all_bookings(self):
        self.assertEqual(self.deceased.room_booking_count, 0)
        action = self.deceased.action_view_room_calendar()
        self.assertTrue(action['view_mode'].startswith('calendar'))
        self.assertFalse(action.get('domain'))
        booking = self.Booking.with_context(action['context']).create({
            'name': 'Buffet',
            'room_id': self.chapel.id,
            'date_start': '2099-12-06 15:00:00',
            'date_end': '2099-12-06 16:00:00',
        })
        self.assertEqual(booking.case_id, self.deceased)
        self.deceased.invalidate_recordset(['room_booking_count'])
        self.assertEqual(self.deceased.room_booking_count, 1)

    def test_case_calendar_opens_on_its_booking(self):
        def initial_date():
            return self.deceased.action_view_room_calendar()['context'].get('initial_date')

        self.assertFalse(initial_date(), "Without a room booking, the calendar opens on today")
        self._book('2020-12-05 15:00:00', '2020-12-05 16:00:00', case_id=self.deceased.id)
        self.assertEqual(initial_date(), '2020-12-05 15:00:00', "All over: the last booking")
        self._book('2099-12-09 15:00:00', '2099-12-09 16:00:00', case_id=self.deceased.id)
        upcoming = self._book('2099-12-08 15:00:00', '2099-12-08 16:00:00', case_id=self.deceased.id)
        self.assertEqual(initial_date(), '2099-12-08 15:00:00', "The next booking first")
        upcoming.state = 'cancelled'
        self.assertEqual(initial_date(), '2099-12-09 15:00:00')

    def test_operation_without_place_is_named_after_its_type(self):
        operation = self.Booking.create({
            'case_id': self.deceased.id,
            'event_type': 'transfer',
            'date_start': '2099-12-07 15:00:00',
        })
        self.assertEqual(operation.name, 'Transfert')
        self.assertFalse(operation.location_id)
        self.assertEqual(self.deceased.operation_ids, operation)

    def test_room_booking_count(self):
        self.assertEqual(self.salon.booking_count, 1)
        self.assertEqual(self.chapel.booking_count, 0)

    def _room_choices(self, start, end=False, booking=False):
        Room = self.env['ofunero.room'].with_context(
            tz='America/Montreal', availability_start=start, availability_end=end,
            availability_booking_id=booking and booking.id, formatted_display_name=True)
        return Room.name_search('', [('location_id', '=', self.home.id)])

    def test_room_dropdown_says_which_room_is_free(self):
        # 15 h to 16 h UTC is 10 h to 11 h in Montréal, during the Tremblay exposition.
        choices = self._room_choices('2099-12-03 15:00:00', '2099-12-03 16:00:00')
        self.assertEqual([room_id for room_id, _name in choices], [self.chapel.id, self.salon.id])
        labels = dict(choices)
        self.assertIn('**Libre**', labels[self.chapel.id])
        self.assertIn('!!Occupée de 9 h à 13 h!!', labels[self.salon.id])

    def test_room_dropdown_without_end_shows_the_day(self):
        labels = dict(self._room_choices('2099-12-03 16:00:00'))
        self.assertIn('Libre toute la journée', labels[self.chapel.id])
        self.assertIn('Occupée de 9 h à 13 h', labels[self.salon.id])
        self.assertIn('Libre toute la journée', dict(self._room_choices('2099-12-04 16:00:00'))[self.salon.id])

    def test_room_dropdown_ignores_the_booking_being_edited(self):
        labels = dict(self._room_choices('2099-12-03 15:00:00', '2099-12-03 16:00:00', booking=self.booking))
        self.assertIn('**Libre**', labels[self.salon.id])

    def test_room_name_is_plain_outside_the_dropdown(self):
        room = self.salon.with_context(availability_start='2099-12-03 15:00:00')
        self.assertEqual(room.display_name, 'Salon funéraire ABC / Salon Aurore')
