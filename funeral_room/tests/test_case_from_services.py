from datetime import timedelta

from odoo import fields
from odoo.tests import tagged

from odoo.addons.base.tests.common import BaseCommon


@tagged('post_install', '-at_install')
class TestCaseFromServices(BaseCommon):
    _test_user_groups = ('base.group_user', 'ofunero_roles.group_advisor')

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.home = cls.env['res.partner'].create({'name': 'Salon ABC', 'is_funeral_location': True})
        cls.chapel = cls.env['ofunero.room'].create({'name': 'Chapelle', 'location_id': cls.home.id})
        cls.case = cls.env['ofunero.funeral.case'].create({'first_name': 'Jeanne', 'last_name': 'Roy'})

    def _operation(self, event_type, start, hours=2, **vals):
        return self.env['ofunero.room.booking'].create({
            'name': event_type,
            'case_id': self.case.id,
            'event_type': event_type,
            'room_id': self.chapel.id,
            'date_start': start,
            'date_end': start + timedelta(hours=hours),
            **vals,
        })

    def test_funeral_date_follows_the_ceremony(self):
        start = fields.Datetime.now().replace(microsecond=0) + timedelta(days=3)
        ceremony = self._operation('funeral', start)
        self.assertEqual(self.case.funeral_date, start)
        self.assertEqual(self.case.funeral_place, 'Salon ABC / Chapelle')
        ceremony.date_start = start + timedelta(hours=1)
        self.assertEqual(self.case.funeral_date, start + timedelta(hours=1))

    def test_funeral_date_kept_without_ceremony(self):
        self.case.write({'funeral_date': '2099-01-05 15:00:00', 'funeral_place': 'Église du village'})
        self._operation('visitation', fields.Datetime.now() + timedelta(days=1))
        self.assertEqual(self.case.funeral_place, 'Église du village')
        self.assertEqual(fields.Datetime.to_string(self.case.funeral_date), '2099-01-05 15:00:00')

    def test_stage_follows_the_services(self):
        now = fields.Datetime.now()
        self.case.stage = 'arrangements'
        self._operation('visitation', now - timedelta(hours=1), hours=3)
        ceremony = self._operation('funeral', now + timedelta(days=1))
        self.env['ofunero.funeral.case']._cron_advance_stage()
        self.assertEqual(self.case.stage, 'service')
        ceremony.write({'date_start': now - timedelta(hours=3), 'date_end': now - timedelta(hours=2)})
        self.env['ofunero.funeral.case']._cron_advance_stage()
        self.assertEqual(self.case.stage, 'service', "the visitation has not ended yet")
        self.case.operation_ids.filtered(lambda b: b.event_type == 'visitation').date_end = now - timedelta(minutes=5)
        self.env['ofunero.funeral.case']._cron_advance_stage()
        self.assertEqual(self.case.stage, 'disposition')

    def test_stage_never_goes_back(self):
        self.case.stage = 'closed'
        self._operation('funeral', fields.Datetime.now() - timedelta(days=1))
        self.env['ofunero.funeral.case']._cron_advance_stage()
        self.assertEqual(self.case.stage, 'closed')
