from datetime import datetime, time, timedelta

import pytz

from odoo import fields
from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged

TZ = 'America/Toronto'
# Domain of the "À faire" filter of the bookings (search view).
TODO_DOMAIN = [('event_type', '=', 'transfer'), ('state', 'in', ('confirmed', 'in_progress')), ('date_start', '<', 'today +1d')]


@tagged('post_install', '-at_install')
class TestTransferDone(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env.user.tz = TZ
        cls.place = cls.env['res.partner'].create({
            'name': 'Hôpital retard', 'is_funeral_location': True, 'funeral_location_type': 'hospital'})
        cls.local_today = datetime.now(pytz.timezone(TZ)).date()

    def _transfer(self, days, hour=10, event_type='transfer'):
        local = pytz.timezone(TZ).localize(datetime.combine(self.local_today + timedelta(days=days), time(hour)))
        return self.env['ofunero.room.booking'].create({
            'name': 'Transfert test', 'event_type': event_type, 'location_id': self.place.id,
            'date_start': local.astimezone(pytz.utc).replace(tzinfo=None)})

    def test_mark_done_and_reopen(self):
        transfer = self._transfer(0)
        self.assertTrue(transfer.can_mark_done)
        transfer.action_mark_done()
        self.assertEqual(transfer.state, 'done')
        self.assertEqual(transfer.done_user_id, self.env.user)
        self.assertTrue(transfer.done_date)
        self.assertFalse(transfer.can_mark_done)
        transfer.action_reopen()
        self.assertEqual(transfer.state, 'confirmed')
        self.assertFalse(transfer.done_date)
        self.assertFalse(transfer.done_user_id)

    def test_only_confirmed_transfers_can_be_done(self):
        with self.assertRaises(UserError):
            self._transfer(0, event_type='funeral').action_mark_done()
        cancelled = self._transfer(0)
        cancelled.action_cancel()
        with self.assertRaises(UserError):
            cancelled.action_mark_done()

    def _at(self, delta):
        """Transfer at now + delta (naive UTC, like the database)."""
        return self.env['ofunero.room.booking'].create({
            'name': 'Transfert test', 'event_type': 'transfer', 'location_id': self.place.id,
            'date_start': fields.Datetime.now() + delta})

    def test_late_transfers(self):
        days_ago = self._at(timedelta(days=-3))
        hours_ago = self._at(timedelta(hours=-2))
        future = self._at(timedelta(hours=2))
        done_yesterday = self._transfer(-1)
        done_yesterday.action_mark_done()
        ceremony_yesterday = self._transfer(-1, event_type='funeral')
        no_date = self.env['ofunero.room.booking'].new({
            'event_type': 'transfer', 'location_id': self.place.id, 'state': 'confirmed'})
        self.assertTrue(days_ago.is_late)
        self.assertTrue(hours_ago.is_late, "late as soon as the time is passed, even today")
        self.assertFalse(future.is_late)
        self.assertFalse(done_yesterday.is_late)
        self.assertFalse(ceremony_yesterday.is_late)
        self.assertFalse(no_date.is_late)
        late = self.env['ofunero.room.booking'].search([('is_late', '=', True), ('location_id', '=', self.place.id)])
        self.assertEqual(late, days_ago | hours_ago)
        not_late = self.env['ofunero.room.booking'].search([('is_late', '=', False), ('location_id', '=', self.place.id)])
        self.assertEqual(not_late, future | done_yesterday | ceremony_yesterday)

    def test_todo_filter_keeps_late_and_hides_done(self):
        yesterday = self._transfer(-1)
        today = self._transfer(0, hour=23)
        tomorrow = self._transfer(1, hour=0)
        done_today = self._transfer(0)
        done_today.action_mark_done()
        todo = self.env['ofunero.room.booking'].search(TODO_DOMAIN + [('location_id', '=', self.place.id)])
        self.assertEqual(todo, yesterday | today)
        self.assertNotIn(tomorrow, todo)

    def test_in_progress_is_still_late(self):
        transfer = self._at(timedelta(days=-8))
        self.assertTrue(transfer.is_late)
        transfer.action_start()
        self.assertEqual(transfer.state, 'in_progress')
        self.assertTrue(transfer.in_progress_date)
        self.assertTrue(transfer.is_late, "not done yet: still late")
        self.assertIn(transfer, self.env['ofunero.room.booking'].search([('is_late', '=', True)]))
        self.assertFalse(transfer.can_start)
        self.assertTrue(transfer.can_mark_done)
        self.assertIn(transfer, self.env['ofunero.room.booking'].search(TODO_DOMAIN))
        with self.assertRaises(UserError):
            transfer.action_start()
        transfer.action_mark_done()
        self.assertEqual(transfer.state, 'done')
        self.assertFalse(transfer.is_late)
