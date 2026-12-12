from odoo.tests import TransactionCase, tagged

from odoo.addons.funeral_deceased.tests.common import create_funeral_case

SIGNATURE = 'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8/x8AAwMCAO+ip1sAAAAASUVORK5CYII='


@tagged('post_install', '-at_install')
class TestFuneralRegister(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env.company.write({
            'street': '1, rue du Salon', 'city': 'Alma', 'funeral_permit_number': 'P-123',
        })
        Partner = cls.env['res.partner']
        cls.hospital = Partner.create({
            'name': 'Hôpital Test', 'is_funeral_location': True, 'funeral_location_type': 'other',
            'street': '2, rue de la Santé', 'city': 'Alma'})
        cls.cemetery = Partner.create({
            'name': 'Cimetière Test', 'is_funeral_location': True, 'funeral_location_type': 'cemetery',
            'street': '3, chemin du Repos', 'city': 'Alma'})
        cls.carrier = Partner.create({'name': 'Transports Test inc.', 'is_company': True})
        cls.employee = cls.env['hr.employee'].create({'name': 'Chauffeur Test'})

    def _create_case(self, **values):
        case = create_funeral_case(self.env, 'Paul Registre', birth_date='1940-05-01', **values)
        self.env['ofunero.death.declaration'].create({
            'case_id': case.id, 'sex': 'male', 'death_time': '14:30'})
        case.death_certificate_number = 'C-42'
        return case

    def _add_transfer(self, case, **values):
        return self.env['ofunero.room.booking'].create({
            'case_id': case.id, 'event_type': 'transfer', 'date_start': '2026-11-20 20:00:00',
            'location_id': self.hospital.id, **values})

    def _missing(self, case):
        return case.register_missing or ''

    def test_burial_completeness(self):
        case = self._create_case(disposition_type='burial')
        self.assertTrue(case.register_applicable)
        self.assertTrue(case.register_incomplete)
        self.assertIn('transfert de prise en charge', self._missing(case))
        self.assertNotIn('Crémation', self._missing(case), "No cremation part for a burial.")
        self.assertNotIn('Thanatopraxie', self._missing(case))

        self._add_transfer(case, carrier_partner_id=self.carrier.id, carrier_driver_name='Marc Porteur')
        case.write({'cemetery_id': self.cemetery.id})
        self.env['ofunero.room.booking'].create({
            'case_id': case.id, 'event_type': 'burial', 'date_start': '2026-11-25 15:00:00',
            'location_id': self.cemetery.id})
        self.assertEqual(case.register_disposition_date.isoformat(), '2026-11-25')
        self.assertFalse(case.register_incomplete, self._missing(case))

        case.embalming = 'yes'
        self.assertIn('Thanatopraxie : signature du thanatopracteur', self._missing(case))
        case.write({
            'embalming_start': '2026-11-21 13:00:00', 'embalming_end': '2026-11-21 15:00:00',
            'embalmer_name': 'Julie Thanato', 'embalmer_permit_number': 'T-7', 'embalmer_signature': SIGNATURE,
        })
        self.assertFalse(case.register_incomplete, self._missing(case))

    def test_cremation_completeness(self):
        case = self._create_case(disposition_type='cremation')
        self._add_transfer(case)
        missing = self._missing(case)
        self.assertIn("Crémation : n° de l'étiquette des cendres", missing)
        self.assertIn('Disposition : destination des cendres', missing)
        self.assertIn('Transport : personne qui a fait le transport', missing)

        case.write({
            'cremation_start': '2026-11-22 09:00:00', 'cremation_end': '2026-11-22 12:00:00',
            'cremation_type': 'flame', 'cremation_tag_number': '2026-0042', 'cremation_operator_name': 'Luc Four',
            'ashes_destination': 'family', 'ashes_date': '2026-11-23',
        })
        self.assertIn('Disposition : personne à qui les cendres sont remises', self._missing(case))
        case.ashes_recipient_name = 'Marie Fille'
        case.register_transfer_id.carrier_driver_name = 'Marc Porteur'
        self.assertFalse(case.register_incomplete, self._missing(case))

        # Taken out of Quebec: no cremation part here, the destination instead.
        case.disposition_outside_quebec = True
        case.cremation_tag_number = False
        missing = self._missing(case)
        self.assertNotIn('Crémation', missing)
        self.assertIn('Disposition : destination hors Québec', missing)

    def test_prearrangement_not_in_register(self):
        case = create_funeral_case(self.env, 'Rita Vivante', case_type='prearrangement', death_date=False)
        self.assertFalse(case.register_applicable)
        self.assertFalse(case.register_incomplete)

    def test_transfer_data(self):
        case = self._create_case(disposition_type='burial')
        self.env['ofunero.room.booking'].create({
            'case_id': case.id, 'event_type': 'transfer', 'date_start': '2026-11-20 10:00:00',
            'location_id': self.hospital.id, 'state': 'cancelled'})
        transfer = self._add_transfer(case)
        self.env['ofunero.shift'].create({
            'booking_id': transfer.id, 'resource_type': 'employee', 'employee_id': self.employee.id})
        self.assertEqual(case.register_transfer_id, transfer, "A cancelled transfer is not the pick-up.")
        self.assertEqual(case.register_pickup_location_id, self.hospital)
        self.assertEqual(case.register_pickup_date.isoformat(' '), '2026-11-20 20:00:00')
        self.assertEqual(case.register_transport_names, 'Chauffeur Test')

        transfer.action_mark_done()
        self.assertEqual(case.register_pickup_date, transfer.done_date, "The time it was really done.")
        transfer.write({'carrier_partner_id': self.carrier.id, 'carrier_driver_name': 'Marc Porteur'})
        self.assertEqual(case.register_carrier_id, self.carrier)
        self.assertEqual(case.register_transport_names, 'Marc Porteur')

        found = case._search_register_period(transfer.done_date.replace(hour=0, minute=0, second=0),
                                             transfer.done_date.replace(hour=23, minute=59))
        self.assertIn(case, found)

    def test_subcontract_permit(self):
        case = self._create_case(disposition_type='burial')
        line = self.env['ofunero.register.subcontract'].create({
            'case_id': case.id, 'operation': 'cremation', 'partner_id': self.carrier.id})
        self.assertIn('Sous-traitance : n° de permis de Transports Test inc.', self._missing(case))
        line.permit_number = 'P-999'
        self.assertEqual(self.carrier.funeral_permit_number, 'P-999', "The permit is kept on the business.")
        self.assertNotIn('Sous-traitance', self._missing(case))

    def test_pdf_renders(self):
        case = self._create_case(disposition_type='cremation', embalming='yes', embalmer_signature=SIGNATURE)
        self._add_transfer(case)
        self.env['ofunero.room.booking'].create({
            'case_id': case.id, 'event_type': 'visitation', 'date_start': '2026-11-24 18:00:00',
            'date_end': '2026-11-24 21:00:00', 'location_id': self.hospital.id})
        other = self._create_case(disposition_type='burial', disposition_outside_quebec=True)
        Report = self.env['ir.actions.report']
        html = Report._render_qweb_html('funeral_register.action_report_funeral_register', (case | other).ids)[0].decode()
        for text in ('Registre des activités funéraires', 'art. 32', 'P-123', 'Paul Registre', 'Masculin',
                     '14:30', 'C-42', 'Hôpital Test', 'Crémation', '03:00', 'Transfert hors du Québec'):
            self.assertIn(text, html)
        pdf, report_type = Report.with_context(force_report_rendering=True)._render_qweb_pdf('funeral_register.action_report_funeral_register', case.ids)
        self.assertEqual(report_type, 'pdf')
        self.assertTrue(pdf.startswith(b'%PDF'))

    def test_print_wizard(self):
        case = self._create_case(disposition_type='burial')
        self._add_transfer(case)
        wizard = self.env['ofunero.register.print'].create({'date_from': '2026-11-01', 'date_to': '2026-11-30'})
        self.assertIn(case, wizard.case_ids)
        action = wizard.action_print()
        self.assertEqual(action['report_name'], 'funeral_register.report_funeral_register')
        empty = self.env['ofunero.register.print'].create({'date_from': '2020-01-01', 'date_to': '2020-01-31'})
        self.assertNotIn(case, empty.case_ids)
