from odoo.exceptions import UserError
from odoo.fields import Command
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestTaskAssist(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.payer = cls.env['res.partner'].create({'name': 'Marie Répondante', 'email': 'marie.repondante@example.test'})
        deceased = cls.env['res.partner'].create({'name': 'Paul Défunt'})
        cls.case = cls.env['ofunero.funeral.case'].create({
            'partner_id': deceased.id, 'responsible_partner_id': cls.payer.id})
        project = cls.env['project.project'].create({'name': 'Dossier', 'case_id': cls.case.id})
        cls.task = cls.env['project.task'].create({
            'name': 'Démarches administratives', 'project_id': project.id,
            'child_ids': [
                Command.create({'name': 'Faire remplir', 'project_id': project.id, 'sequence': 1,
                                'assist_step': 'declaration_fill'}),
                Command.create({'name': 'Valider', 'project_id': project.id, 'sequence': 2,
                                'assist_step': 'declaration_validate'}),
                Command.create({'name': 'Transmettre', 'project_id': project.id, 'sequence': 3,
                                'assist_step': 'declaration_transmit'}),
            ],
        })
        cls.fill, cls.validate, cls.transmit = cls.task.child_ids.sorted('sequence')

    def test_send_invites_the_payer_to_the_declaration(self):
        self.assertEqual(self.task.assist_next_id, self.fill)
        self.assertEqual(self.task.assist_button_label, "Envoyer la déclaration à la famille")
        self.task.action_assist_run()
        member = self.case.family_member_ids.filtered(lambda m: m.partner_id == self.payer)
        self.assertEqual(member.portal_role, 'manager')
        self.assertTrue(member.invitation_date)
        self.assertTrue(self.fill.assist_sent_date)
        self.assertIn('en attente de la famille', self.task.assist_status)
        mail = self.env['mail.mail'].search([('recipient_ids', 'in', self.payer.ids)], limit=1, order='id desc')
        self.assertIn('%%2Fmy%%2Fdefunt%%2F%d%%2Fdeclaration' % self.case.id, mail.body_html)
        self.assertEqual(self.fill.state, '01_in_progress', "done only once the family has submitted")

    def test_steps_tick_themselves_and_close_the_task(self):
        declaration = self.env['ofunero.death.declaration'].create({'case_id': self.case.id})
        declaration._submit()
        self.assertEqual(self.fill.state, '1_done')
        self.assertEqual(self.task.assist_next_id, self.validate)
        self.assertIn('à vérifier', self.task.assist_status)
        declaration.write({'state': 'validated'})
        self.assertEqual(self.validate.state, '1_done')
        action = self.task.action_assist_run()
        form = self.env['ofunero.form'].browse(action['res_id'])
        self.assertEqual(form.type_id, self.env.ref('funeral_forms.form_type_death_declaration'))
        self.assertNotEqual(self.transmit.state, '1_done')
        form.action_mark_done()
        self.assertEqual(self.transmit.state, '1_done')
        self.assertEqual(self.task.state, '1_done')
        self.assertFalse(self.task.assist_next_id)

    def test_family_access_step(self):
        step = self.env['project.task'].create({
            'name': 'Accès', 'project_id': self.task.project_id.id, 'assist_step': 'family_access'})
        step.action_assist_run()
        self.assertEqual(step.state, '1_done')

    def test_meeting_and_services_summary(self):
        project = self.task.project_id
        meeting, summary = self.env['project.task'].create([
            {'name': 'Rencontre', 'project_id': project.id, 'assist_step': 'meeting_schedule'},
            {'name': 'Récapitulatif', 'project_id': project.id, 'assist_step': 'services_summary'},
        ])
        action = meeting.action_assist_run()
        wizard = self.env[action['res_model']].with_context(action['context']).create(
            {'meeting_datetime': '2099-03-02 15:00:00'})
        wizard.action_confirm()
        self.assertTrue(self.case.meeting_date)
        self.assertTrue(self.case.meeting_time, "The hour is kept with the date.")
        self.assertEqual(meeting.state, '1_done')
        self.assertTrue(self.case.activity_ids.filtered(lambda a: 'Rencontre avec la famille' in a.summary))

        self.assertIn('onglet Services', summary.assist_status)
        with self.assertRaises(UserError):
            summary.action_assist_run()
        self.env['ofunero.room.booking'].create({
            'name': 'Exposition au salon', 'case_id': self.case.id, 'event_type': 'visitation',
            'date_start': '2099-03-05 18:00:00', 'date_end': '2099-03-05 22:00:00',
        })
        summary.action_assist_run()
        self.assertEqual(summary.state, '1_done')
        mail = self.env['mail.mail'].search([('recipient_ids', 'in', self.payer.ids)], limit=1, order='id desc')
        self.assertIn('Exposition au salon', mail.body_html)

    def _parent_with(self, *steps, booking_event_type=False):
        return self.env['project.task'].create({
            'name': 'Exposition au salon', 'project_id': self.task.project_id.id,
            'booking_event_type': booking_event_type,
            'child_ids': [Command.create({'name': name, 'project_id': self.task.project_id.id, 'sequence': i, **vals})
                          for i, (name, vals) in enumerate(steps)],
        })

    def test_operation_steps(self):
        parent = self._parent_with(
            ('Réserver la salle', {'assist_step': 'book_operation'}),
            ('Vérifier les heures', {'assist_step': 'obituary_hours'}),
            ('Installer le registre', {}),
            booking_event_type='visitation')
        book, hours, manual = parent.child_ids.sorted('sequence')
        action = parent.action_assist_run()
        self.assertEqual(action['context']['default_event_type'], 'visitation')
        self.env['ofunero.room.booking'].with_context(action['context']).create({
            'date_start': '2099-03-05 18:00:00', 'date_end': '2099-03-05 22:00:00'})
        self.assertEqual(book.state, '1_done')
        self.assertEqual(parent.assist_next_id, hours)
        self.case.operation_ids.show_on_obituary = True
        self.assertEqual(hours.state, '1_done')
        self.assertEqual(parent.assist_next_id, manual)
        self.assertFalse(parent.assist_button_label, "a step done by hand only has « Marquer fait »")
        parent.action_assist_mark_done()
        self.assertEqual(manual.state, '1_done')
        self.assertEqual(parent.state, '1_done')

    def test_form_step(self):
        form_type = self.env.ref('funeral_forms.form_type_cremation_authorization')
        parent = self._parent_with(('Autorisation', {'assist_step': 'form', 'assist_form_type_id': form_type.id}))
        action = parent.action_assist_run()
        form = self.env['ofunero.form'].browse(action['res_id'])
        self.assertEqual(form.type_id, form_type)
        form.write({'done_date': '2099-01-01'})
        self.assertEqual(parent.child_ids.state, '1_done')

    def test_obituary_steps(self):
        parent = self._parent_with(
            ('Rédiger', {'assist_step': 'obituary_edit'}),
            ('Publier', {'assist_step': 'obituary_publish'}))
        edit, publish = parent.child_ids.sorted('sequence')
        action = parent.action_assist_run()
        self.assertEqual(action['res_id'], self.case.id)
        self.case.obituary_html = '<p>Paul nous a quittés.</p>'
        self.assertEqual(edit.state, '1_done')
        parent.action_assist_run()
        self.assertTrue(self.case.obituary_published)
        self.assertEqual(publish.state, '1_done')

    def _newspaper_step(self, seller=None):
        product = self.env['product.product'].create({
            'name': 'Avis dans le journal', 'type': 'service', 'purchase_ok': True,
            'seller_ids': [Command.create({'partner_id': seller.id, 'price': 180.0})] if seller else [],
        })
        contract = self.env['sale.order'].create({
            'partner_id': self.payer.id, 'case_id': self.case.id,
            'order_line': [Command.create({'product_id': product.id, 'product_uom_qty': 1})],
        })
        self.task.project_id.allow_billable = True
        parent = self._parent_with(('Envoyer le texte au journal', {'assist_step': 'purchase'}))
        parent.sale_line_id = contract.order_line
        return parent, product, contract

    def test_purchase_step_creates_the_request_for_quotation(self):
        newspaper = self.env['res.partner'].create({'name': 'La Tribune'})
        parent, product, contract = self._newspaper_step(newspaper)
        self.assertEqual(parent.assist_button_label, "Commander")
        action = parent.action_assist_run()
        order = self.env['purchase.order'].browse(action['res_id'])
        self.assertEqual(action['res_model'], 'purchase.order')
        self.assertEqual(order.case_id, self.case, "found again from the case")
        self.assertEqual(order.partner_id, newspaper)
        self.assertEqual(order.origin, contract.name)
        self.assertEqual(order.order_line.product_id, product)
        self.assertEqual(order.order_line.price_unit, 180.0)
        self.assertIn(order, self.env['purchase.order'].search(self.case.action_view_purchase_orders()['domain']))
        again = parent.action_assist_run()
        self.assertEqual(again['res_id'], order.id, "a second click opens the same request")
        self.assertEqual(self.env['purchase.order'].search_count([('case_id', '=', self.case.id)]), 1)

    def test_purchase_step_without_supplier_opens_a_new_request(self):
        parent, product, contract = self._newspaper_step()
        action = parent.action_assist_run()
        self.assertFalse(action.get('res_id'))
        self.assertEqual(action['res_model'], 'purchase.order')
        self.assertEqual(action['context']['default_case_id'], self.case.id)
        self.assertEqual(action['context']['default_origin'], contract.name)
        self.assertEqual(action['context']['default_order_line'][0][2]['product_id'], product.id)
        self.assertFalse(self.env['purchase.order'].search_count([('case_id', '=', self.case.id)]))
