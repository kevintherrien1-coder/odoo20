from odoo import Command
from odoo.tests import Form, tagged

from odoo.addons.base.tests.common import BaseCommon


@tagged('post_install', '-at_install')
class TestMeeting(BaseCommon):
    _test_user_groups = ('base.group_user', 'base.group_partner_manager', 'sales_team.group_sale_salesman',
                         'ofunero_roles.group_advisor')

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

    def test_meeting_when_label(self):
        self.assertFalse(self.case.meeting_when_label)
        self.case.meeting_date = '2027-01-14'
        self.assertEqual(self.case.meeting_when_label, 'jeudi 14 janvier 2027')
        self.case.meeting_time = 14.0
        self.assertEqual(self.case.meeting_when_label, 'jeudi 14 janvier 2027 à 14 h')
        self.case.meeting_time = 9.5
        self.assertEqual(self.case.meeting_when_label, 'jeudi 14 janvier 2027 à 9 h 30')

    def test_meeting_location_is_a_gathering_place(self):
        place = self.env['res.partner'].create({
            'name': 'Salon Les Trois-Saules', 'is_funeral_location': True, 'funeral_location_type': 'funeral_home'})
        self.case.meeting_location_id = place
        self.assertIn(
            place, self.env['res.partner'].search(self.case._fields['meeting_location_id'].domain))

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


@tagged('post_install', '-at_install')
class TestMeetingContract(BaseCommon):
    _test_user_groups = ('base.group_user', 'base.group_partner_manager', 'sales_team.group_sale_salesman',
                         'ofunero_roles.group_advisor')

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Product = cls.env['product.product']
        # Only the items of the test bring something to the contract.
        Product.search([('funeral_meeting_trigger', '!=', False)]).funeral_meeting_trigger = False
        cls.urn = Product.create({'name': 'Urne', 'funeral_disposition_type': 'cremation'})
        cls.casket = Product.create({'name': 'Cercueil', 'funeral_disposition_type': 'burial'})
        cls.cremation = Product.create({'name': 'Crémation', 'type': 'service', 'funeral_disposition_type': 'cremation'})
        cls.embalming = Product.create({'name': 'Embaumement', 'type': 'service', 'funeral_meeting_trigger': 'embalming'})
        cls.exposition = Product.create({
            'name': 'Exposition', 'type': 'service', 'funeral_meeting_trigger': 'exposition_body'})
        cls.columbarium = Product.create({
            'name': 'Niche', 'type': 'service', 'funeral_meeting_trigger': 'ashes_columbarium',
            'funeral_disposition_type': 'cremation'})
        cls.cremation_package = cls.env['sale.order.template'].create({
            'name': 'Crémation directe',
            'sale_order_template_line_ids': [
                Command.create({'product_id': cls.cremation.id}), Command.create({'product_id': cls.urn.id})],
        })
        cls.burial_package = cls.env['sale.order.template'].create({
            'name': 'Inhumation', 'sale_order_template_line_ids': [Command.create({'product_id': cls.casket.id})],
        })
        cls.responsible = cls.env['res.partner'].create({'name': 'Marie Tremblay'})
        cls.case = cls.env['ofunero.funeral.case'].create({
            'first_name': 'Jeanne', 'last_name': 'Tremblay', 'stage': 'first_call',
            'responsible_partner_id': cls.responsible.id, 'disposition_type': 'cremation',
        })

    def test_package_follows_its_items(self):
        self.assertEqual(self.cremation_package.funeral_disposition_type, 'cremation')
        self.assertEqual(self.burial_package.funeral_disposition_type, 'burial')
        # The domain of the package field on the meeting screen, for a cremation.
        packages = self.env['sale.order.template'].search(
            ['|', ('funeral_disposition_type', '=', False), ('funeral_disposition_type', '=', 'cremation')])
        self.assertIn(self.cremation_package, packages)
        self.assertNotIn(self.burial_package, packages, "A burial package is not offered for a cremation.")

    def test_contract_starts_from_package_and_choices(self):
        self.case.write({
            'meeting_package_id': self.cremation_package.id,
            'exposition_kind': 'body', 'embalming': 'yes', 'ashes_destination': 'columbarium',
        })
        action = self.case.action_open_meeting_contract()
        order = self.env['sale.order'].browse(action['res_id'])
        self.assertEqual(order.case_id, self.case)
        self.assertEqual(order.partner_id, self.responsible)
        self.assertEqual(order.sale_order_template_id, self.cremation_package)
        self.assertEqual(
            set(order.order_line.product_id.ids),
            {self.cremation.id, self.urn.id, self.embalming.id, self.exposition.id, self.columbarium.id})

        # Asked again, nothing is added twice.
        self.case.action_add_meeting_items()
        self.assertEqual(len(order.order_line.filtered('product_id')), 5)

    def test_disposition_brings_its_service(self):
        """The disposition chosen at the first call is enough, without a package."""
        self.cremation.sudo().funeral_meeting_trigger = 'disposition_cremation'
        burial = self.env['product.product'].sudo().create({
            'name': 'Mise en terre', 'type': 'service', 'funeral_disposition_type': 'burial',
            'funeral_meeting_trigger': 'disposition_burial'})
        for disposition, service in (('cremation', self.cremation), ('burial', burial)):
            with self.subTest(disposition=disposition):
                case = self.env['ofunero.funeral.case'].create({
                    'first_name': 'Paul', 'last_name': disposition, 'stage': 'first_call',
                    'responsible_partner_id': self.responsible.id, 'disposition_type': disposition})
                order = self.env['sale.order'].browse(case.action_open_meeting_contract()['res_id'])
                self.assertEqual(order.order_line.product_id, service)
                self.assertFalse(order.disposition_warning)

    def test_disposition_service_of_the_package_is_not_doubled(self):
        self.cremation.sudo().funeral_meeting_trigger = 'disposition_cremation'
        self.case.meeting_package_id = self.cremation_package
        order = self.env['sale.order'].browse(self.case.action_open_meeting_contract()['res_id'])
        self.assertEqual(len(order.order_line.filtered(lambda line: line.product_id == self.cremation)), 1)

    def test_one_item_per_choice(self):
        self.env['product.product'].sudo().create({
            'name': 'Embaumement complet', 'type': 'service', 'funeral_meeting_trigger': 'embalming'})
        self.case.write({'exposition_kind': 'body', 'embalming': 'yes'})
        order = self.env['sale.order'].create({'partner_id': self.responsible.id, 'case_id': self.case.id})
        self.assertEqual(self.case._add_meeting_items(order), 2, "One embalming and one exposition.")

    def test_choice_covered_or_other_disposition_adds_nothing(self):
        self.case.write({'disposition_type': 'burial', 'ashes_destination': 'columbarium', 'exposition_kind': 'body'})
        order = self.env['sale.order'].create({
            'partner_id': self.responsible.id, 'case_id': self.case.id,
            'order_line': [Command.create({'product_id': self.exposition.id})]})
        self.assertEqual(self.case._add_meeting_items(order), 0,
                         "Exposition already there, columbarium only for a cremation.")

    def test_without_respondent_the_form_opens_with_the_package(self):
        self.case.write({'responsible_partner_id': False, 'meeting_package_id': self.cremation_package.id})
        action = self.case.action_open_meeting_contract()
        self.assertFalse(action['res_id'])
        self.assertEqual(action['context']['default_sale_order_template_id'], self.cremation_package.id)

    def test_empty_quotation_is_filled_when_opened(self):
        order = self.env['sale.order'].create({'partner_id': self.responsible.id, 'case_id': self.case.id})
        self.case.meeting_package_id = self.cremation_package
        self.case.action_open_meeting_contract()
        self.assertEqual(order.sale_order_template_id, self.cremation_package)
        self.assertEqual(set(order.order_line.product_id.ids), {self.cremation.id, self.urn.id})

    def test_item_refused_by_the_family_is_flagged(self):
        self.case.write({'meeting_package_id': self.cremation_package.id, 'exposition_kind': 'body'})
        order = self.env['sale.order'].browse(self.case.action_open_meeting_contract()['res_id'])
        self.assertFalse(order.meeting_refusal_warning)
        self.case.exposition_kind = 'none'
        self.assertIn('Exposition', order.meeting_refusal_warning)
        self.assertEqual(self.case.meeting_refusal_warning, order.meeting_refusal_warning)
        self.case.exposition_kind = 'body'
        self.case.embalming = 'no'
        order.order_line = [Command.create({'product_id': self.embalming.id})]
        self.assertIn('Embaumement', order.meeting_refusal_warning)
