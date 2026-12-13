import ast

from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged

from odoo.addons.funeral_deceased.tests.common import create_funeral_case


@tagged('post_install', '-at_install')
class TestRegisterHistory(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Partner = cls.env['res.partner']
        cls.hospital = Partner.create({
            'name': 'Hôpital Historique', 'is_funeral_location': True, 'funeral_location_type': 'other'})
        cls.salon = Partner.create({
            'name': 'Salon Columbarium', 'is_funeral_location': True, 'funeral_location_type': 'funeral_home',
            'has_columbarium': True, 'street': '10, rue des Urnes', 'city': 'Magog', 'zip': 'J1X 1A1'})
        cls.carrier = Partner.create({'name': 'Transports Historique inc.', 'is_company': True,
                                      'funeral_permit_number': 'P-1'})

    def _case(self, **values):
        return create_funeral_case(self.env, 'Lise Historique', **values)

    def _transfer(self, case, date='2026-11-20 20:00:00', **values):
        return self.env['ofunero.room.booking'].create({
            'case_id': case.id, 'event_type': 'transfer', 'date_start': date,
            'location_id': self.hospital.id, **values})

    def _bodies(self, case):
        case.invalidate_recordset(['message_ids'])
        return ' '.join(case.message_ids.mapped(lambda m: str(m.body)))

    def test_columbarium_of_a_funeral_home(self):
        case = self._case(disposition_type='cremation', ashes_destination='columbarium', ashes_date='2026-12-01')
        self.assertIn('Disposition : columbarium des cendres', case.register_missing)
        domain = ast.literal_eval(case._fields['columbarium_id'].domain)
        self.assertIn(self.salon, self.env['res.partner'].search(domain))
        self.assertNotIn(self.hospital, self.env['res.partner'].search(domain))

        case.columbarium_id = self.salon
        self.assertNotIn('columbarium', case.register_missing or '')
        self.assertFalse(case.cemetery_id, "The meeting's cemetery is left alone.")
        html = self.env['ir.actions.report']._render_qweb_html(
            'funeral_register.action_report_funeral_register', case.ids)[0].decode()
        for text in ('Cendres déposées au columbarium', 'Salon Columbarium', '10, rue des Urnes', 'Magog'):
            self.assertIn(text, html)

        case.ashes_destination = 'buried'
        self.assertIn('Disposition : cimetière où les cendres sont inhumées', case.register_missing)

    def test_history_in_chatter(self):
        case = self._case(disposition_type='burial')
        self.env.flush_all()
        self.env.cr.flush()  # a record is not tracked in the transaction that creates it
        case.death_certificate_number = 'C-1'
        case.embalming = 'yes'
        self.env.flush_all()
        self.env.cr.flush()
        # Odoo 20 writes the tracked values in the body of the message.
        self.assertIn('C-1', self._bodies(case))
        self.assertIn('Embaumement', self._bodies(case))

        transfer = self._transfer(case)
        transfer.write({'carrier_partner_id': self.carrier.id, 'carrier_driver_name': 'Marc Porteur'})
        self.assertIn('Transports Historique inc.', self._bodies(case))
        self.assertIn('Marc Porteur', self._bodies(case))

        line = self.env['ofunero.register.subcontract'].create({
            'case_id': case.id, 'operation': 'transport', 'partner_id': self.carrier.id})
        line.permit_number = 'P-2'
        self.assertIn('Sous-traitance modifiée', self._bodies(case))
        self.assertIn('P-2', self._bodies(case))

        case.embalmer_signature = 'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8/x8AAwMCAO+ip1sAAAAASUVORK5CYII='
        self.assertIn('Signature du thanatopracteur ajoutée', self._bodies(case))

    def test_no_deletion_during_retention(self):
        case = self._case(disposition_type='burial')
        transfer = self._transfer(case)
        line = self.env['ofunero.register.subcontract'].create({
            'case_id': case.id, 'operation': 'transport', 'partner_id': self.carrier.id})
        self.assertEqual(case.register_services_end_date.isoformat(), '2026-11-20')
        self.assertEqual(case.register_keep_until.isoformat(), '2031-11-20')
        for record in (case, transfer, line):
            with self.assertRaisesRegex(UserError, 'art. 30'):
                record.unlink()

        # A cancelled transfer is not in the register: it can go.
        cancelled = self._transfer(case, date='2026-11-19 10:00:00', state='cancelled')
        cancelled.unlink()

    def test_end_of_services_is_the_latest_date(self):
        case = self._case(disposition_type='cremation', ashes_destination='family', ashes_date='2026-12-05')
        self._transfer(case)
        self.env['ofunero.room.booking'].create({
            'case_id': case.id, 'event_type': 'visitation', 'date_start': '2026-11-24 18:00:00',
            'date_end': '2026-11-24 21:00:00'})
        self.assertEqual(case.register_services_end_date.isoformat(), '2026-12-05')

    def test_deletion_after_retention_or_without_entries(self):
        empty = self._case()
        empty.unlink()

        old = self._case(death_date='2015-01-10', disposition_type='burial')
        self._transfer(old, date='2015-01-10 08:00:00')
        self.assertEqual(old.register_keep_until.isoformat(), '2020-01-10')
        old.unlink()
