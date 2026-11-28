from odoo.exceptions import ValidationError
from odoo.tests import tagged
from odoo.tools import mute_logger

from odoo.addons.base.tests.common import BaseCommon


@tagged('post_install', '-at_install')
class TestRoomBooking(BaseCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Booking = cls.env['ofunero.room.booking']
        cls.salon = cls.env['ofunero.room'].create({'name': 'Salon Aurore', 'capacity': 80})
        cls.chapel = cls.env['ofunero.room'].create({'name': 'Chapelle'})
        cls.booking = cls.Booking.create({
            'name': 'Exposition Tremblay',
            'room_id': cls.salon.id,
            'date_start': '2099-12-03 14:00:00',
            'date_end': '2099-12-03 18:00:00',
        })
        cls.deceased = cls.env['res.partner'].create({'name': 'Jeanne Tremblay', 'is_deceased': True})
        cls.other_deceased = cls.env['res.partner'].create({'name': 'Paul Gagnon', 'is_deceased': True})

    def _book(self, start, end, room=None, **vals):
        return self.Booking.create({
            'name': 'Réunion',
            'room_id': (room or self.salon).id,
            'date_start': start,
            'date_end': end,
            **vals,
        })

    def _event(self, start, end, room=None, **vals):
        return self.env['ofunero.service.event'].create({
            'name': 'Cérémonie',
            'deceased_id': self.deceased.id,
            'event_type': 'funeral',
            'date_start': start,
            'date_end': end,
            'location': 'Salon',
            'room_id': (room or self.salon).id,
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

    def test_event_books_its_room(self):
        event = self._event('2099-12-04 15:00:00', '2099-12-04 16:00:00')
        booking = event.room_booking_ids
        self.assertEqual(len(booking), 1)
        self.assertEqual(booking.room_id, self.salon)
        self.assertEqual(booking.name, 'Cérémonie')

        event.write({'date_start': '2099-12-04 17:00:00', 'date_end': '2099-12-04 18:00:00', 'room_id': self.chapel.id})
        self.assertEqual(booking.room_id, self.chapel)
        self.assertEqual(str(booking.date_start), '2099-12-04 17:00:00')

        event.action_cancel()
        self.assertEqual(booking.state, 'cancelled')
        event.action_draft()
        self.assertEqual(booking.state, 'confirmed')

        event.room_id = False
        self.assertFalse(booking.exists())

    def test_event_in_a_booked_room_is_refused(self):
        with self.assertRaisesRegex(ValidationError, 'Exposition Tremblay'):
            self._event('2099-12-03 16:00:00', '2099-12-03 17:00:00')

    def test_event_moved_on_its_own_hours_is_not_a_conflict(self):
        event = self._event('2099-12-04 15:00:00', '2099-12-04 16:00:00')
        self.assertFalse(event.room_conflict_warning)
        event.date_end = '2099-12-04 16:30:00'
        self.assertFalse(event.room_conflict_warning)

    def test_event_form_warns_about_conflict(self):
        event = self.env['ofunero.service.event'].new({
            'name': 'Cérémonie',
            'deceased_id': self.deceased.id,
            'date_start': '2099-12-03 16:00:00',
            'date_end': '2099-12-03 17:00:00',
            'location': 'Salon',
            'room_id': self.salon.id,
        })
        self.assertIn('Exposition Tremblay', event.room_conflict_warning)

    def test_event_with_room_needs_an_end(self):
        with self.assertRaises(ValidationError):
            self._event('2099-12-04 15:00:00', False)

    def test_booking_without_event_keeps_deceased_and_type(self):
        booking = self._book(
            '2099-12-05 15:00:00', '2099-12-05 16:00:00',
            deceased_id=self.deceased.id, event_type='reception',
        )
        booking.name = 'Buffet'
        self.assertEqual(booking.deceased_id, self.deceased)
        self.assertEqual(booking.event_type, 'reception')

    def test_booking_follows_event_deceased_and_type(self):
        event = self._event('2099-12-04 15:00:00', '2099-12-04 16:00:00')
        booking = event.room_booking_ids
        self.assertEqual(booking.deceased_id, self.deceased)
        self.assertEqual(booking.event_type, 'funeral')

        event.write({'event_type': 'burial', 'deceased_id': self.other_deceased.id})
        self.assertEqual(booking.deceased_id, self.other_deceased)
        self.assertEqual(booking.event_type, 'burial')

    def test_deceased_opens_calendar_of_all_bookings(self):
        self.assertEqual(self.deceased.room_booking_count, 0)
        self._event('2099-12-04 15:00:00', '2099-12-04 16:00:00')
        self.deceased.invalidate_recordset(['room_booking_count'])
        self.assertEqual(self.deceased.room_booking_count, 1)

        action = self.deceased.action_view_room_calendar()
        self.assertTrue(action['view_mode'].startswith('calendar'))
        self.assertFalse(action.get('domain'))
        booking = self.Booking.with_context(action['context']).create({
            'name': 'Buffet',
            'room_id': self.chapel.id,
            'date_start': '2099-12-06 15:00:00',
            'date_end': '2099-12-06 16:00:00',
        })
        self.assertEqual(booking.deceased_id, self.deceased)

    def test_room_booking_count(self):
        self.assertEqual(self.salon.booking_count, 1)
        self.assertEqual(self.chapel.booking_count, 0)
