from odoo.tests import Form, tagged

from odoo.addons.base.tests.common import BaseCommon


@tagged('post_install', '-at_install')
class TestMeeting(BaseCommon):
    _test_user_groups = ('base.group_user', 'base.group_partner_manager', 'sales_team.group_sale_salesman')

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.responsible = cls.env['res.partner'].create({'name': 'Marie Tremblay'})
        cls.case = cls.env['ofunero.funeral.case'].create({
            'first_name': 'Jeanne', 'last_name': 'Tremblay', 'stage': 'first_call'})
        cls.prearrangement = cls.env['ofunero.funeral.case'].create({
            'first_name': 'Paul', 'last_name': 'Roy', 'case_type': 'prearrangement'})

    def test_opening_adds_the_items_of_its_meeting(self):
        action = self.case.action_open_meeting()
        self.assertEqual(
            action['views'][0][0], self.env.ref('funeral_meeting.ofunero_funeral_case_view_form_meeting_at_need').id)
        self.assertTrue(self.case.meeting_date)
        types = set(self.case.meeting_check_ids.mapped('meeting_type'))
        self.assertEqual(types, {'at_need'})
        count = len(self.case.meeting_check_ids)
        self.case.action_open_meeting()
        self.assertEqual(len(self.case.meeting_check_ids), count, "Opening twice adds nothing.")

        action = self.prearrangement.action_open_meeting()
        self.assertEqual(
            action['views'][0][0],
            self.env.ref('funeral_meeting.ofunero_funeral_case_view_form_meeting_prearrangement').id)
        self.assertEqual(set(self.prearrangement.meeting_check_ids.mapped('meeting_type')), {'prearrangement'})

    def test_missing_at_need(self):
        self.case.action_open_meeting()
        missing = self.case._get_meeting_missing('1')
        self.assertIn("Répondant (qui signe et paie)", missing)
        self.assertIn("Déclaration de décès", missing)
        self.assertIn("Mode de disposition", missing)
        self.assertIn("Carte d'assurance maladie reçue", missing)
        self.assertEqual(self.case.meeting_missing_count, len(missing))

        self.case.write({'responsible_partner_id': self.responsible.id, 'disposition_type': 'cremation'})
        self.case.meeting_check_ids.filtered(lambda check: check.priority == '1').done = True
        self.case.action_open_death_declaration()
        missing = self.case._get_meeting_missing('1')
        self.assertNotIn("Répondant (qui signe et paie)", missing)
        self.assertNotIn("Déclaration de décès", missing)
        self.assertTrue(any(label.startswith("Déclaration de décès : ") for label in missing),
                        "An incomplete declaration says what it lacks.")
        self.assertIn("Destination des cendres", self.case._get_meeting_missing('2'))

    def test_missing_prearrangement(self):
        self.prearrangement.action_open_meeting()
        missing = self.prearrangement._get_meeting_missing('1')
        self.assertIn("Acheteur (qui signe et paie)", missing)
        self.assertIn("Devis du préarrangement", missing)
        self.assertNotIn("Lieu de signature", missing, "Asked only once the quotation exists.")

        order = self.env['sale.order'].create({
            'partner_id': self.responsible.id, 'case_id': self.prearrangement.id})
        self.prearrangement.invalidate_recordset()
        self.assertEqual(self.prearrangement.meeting_order_id, order)
        missing = self.prearrangement._get_meeting_missing('1')
        self.assertIn("Consultation du registre de l'OPC", missing)
        self.assertIn("Copie au tiers ou renonciation", missing)

        # The meeting screen writes on the contract.
        with Form(self.prearrangement, view='funeral_meeting.ofunero_funeral_case_view_form_meeting_prearrangement') as form:
            form.meeting_signature_place = 'Au domicile'
            form.meeting_copy_waived = True
        self.assertEqual(order.signature_place, 'Au domicile')
        self.assertTrue(order.copy_waived)
        missing = self.prearrangement._get_meeting_missing('1')
        self.assertNotIn("Lieu de signature", missing)
        self.assertNotIn("Copie au tiers ou renonciation", missing)

    def test_finish_moves_on_and_leaves_an_activity(self):
        self.case.action_open_meeting()
        self.case.action_finish_meeting()
        self.assertEqual(self.case.stage, 'arrangements')
        self.assertTrue(self.case.meeting_done_date)
        activity = self.case.activity_ids
        self.assertEqual(len(activity), 1)
        self.assertIn('Mode de disposition', activity.note)

    def test_finishing_again_keeps_one_reminder(self):
        self.case.action_open_meeting()
        self.case.action_finish_meeting()
        self.case.action_finish_meeting()
        self.assertEqual(len(self.case.activity_ids), 1, "The second end of meeting replaces the reminder.")
        self.assertEqual(self.case.activity_ids.activity_type_id,
                         self.env.ref('funeral_meeting.mail_activity_type_meeting_followup'))

    def test_finish_with_nothing_left_leaves_no_activity(self):
        self.prearrangement.action_open_meeting()
        self.prearrangement.meeting_check_ids.done = True
        self.prearrangement.write({
            'responsible_partner_id': self.responsible.id, 'disposition_type': 'burial',
            'exposition_kind': 'none', 'ceremony_kind': 'none',
        })
        self.prearrangement.cemetery_id = self.env['res.partner'].create({
            'name': 'Cimetière Saint-Michel', 'is_funeral_location': True, 'funeral_location_type': 'cemetery'})
        self.env['sale.order'].create({
            'partner_id': self.responsible.id, 'case_id': self.prearrangement.id,
            'registry_consulted_date': '2026-12-01', 'signature_place': 'Au salon', 'copy_waived': True})
        self.prearrangement.invalidate_recordset()
        self.prearrangement.action_finish_meeting()
        self.assertFalse(self.prearrangement.activity_ids)
        self.assertEqual(self.prearrangement.stage, 'prearrangement', "A pre-arrangement keeps its stage.")

    def test_converted_case_gets_the_at_need_list(self):
        self.prearrangement.action_open_meeting()
        self.prearrangement.action_convert_to_at_need()
        self.prearrangement.action_open_meeting()
        self.assertEqual(set(self.prearrangement.meeting_check_ids.mapped('meeting_type')), {'at_need'})
