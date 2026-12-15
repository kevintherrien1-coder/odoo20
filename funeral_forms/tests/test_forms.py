import base64

from odoo.exceptions import UserError
from odoo.tests import HttpCase, new_test_user, tagged
from odoo.tools import mute_logger

from odoo.addons.funeral_deceased.tests.common import create_funeral_case, staff_groups

# A 1x1 white PNG, as the signature pad sends it (base64, without the data: prefix).
SIGNATURE = (
    'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8/x8AAwMCAO+ip1sAAAAASUVORK5CYII='
)


@tagged('post_install', '-at_install')
class TestForms(HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.respondent_user = new_test_user(
            cls.env, login='repondant', password='repondant-password', groups='base.group_portal',
            name='Jean Répondant', email='jean@example.com')
        cls.manager_user = new_test_user(
            cls.env, login='responsable', password='responsable-password', groups='base.group_portal',
            name='Luc Responsable', email='luc@example.com')
        cls.reader_user = new_test_user(
            cls.env, login='lecteur', password='lecteur-password', groups='base.group_portal',
            name='Marie Lectrice', email='marie@example.com')
        cls.employee = new_test_user(
            cls.env, login='directeur', password='directeur-password', groups=staff_groups(cls.env, 'base.group_user'),
            name='Directeur Test')
        cls.case = create_funeral_case(
            cls.env, 'Paul Défunt', disposition_type='cremation',
            responsible_partner_id=cls.respondent_user.partner_id.id)
        Member = cls.env['ofunero.family.member']
        for user, role in ((cls.respondent_user, 'manager'), (cls.manager_user, 'manager'),
                           (cls.reader_user, 'reader')):
            Member.create({'case_id': cls.case.id, 'partner_id': user.partner_id.id, 'relation': 'child',
                           'portal_role': role})
        cls.case.action_add_forms()

    def _form(self, xmlid):
        return self.case.form_ids.filtered(lambda form: form.type_id == self.env.ref('funeral_forms.%s' % xmlid))

    def _url(self, form=None, suffix=''):
        url = '/my/defunt/%d/formulaires' % self.case.id
        return '%s/%d%s' % (url, form.id, suffix) if form else url

    # The list of the case

    def test_case_gets_the_forms_of_its_disposition(self):
        names = self.case.form_ids.type_id.mapped('name')
        self.assertIn('Déclaration de décès', names)
        self.assertIn('Autorisation de crémation', names)
        self.assertIn('Remise des cendres', names)
        self.assertNotIn('Autorisation de thanatopraxie', names, "Au besoin : le salon l'ajoute lui-même.")
        count = len(self.case.form_ids)
        self.case.action_add_forms()
        self.assertEqual(len(self.case.form_ids), count, "Un formulaire déjà là n'est pas ajouté deux fois.")

    def test_burial_case_has_no_cremation_form(self):
        case = create_funeral_case(self.env, 'Rita Inhumée', disposition_type='burial')
        case.action_add_forms()
        self.assertNotIn('Autorisation de crémation', case.form_ids.type_id.mapped('name'))

    def test_states(self):
        self.assertEqual(self._form('form_type_death_declaration').state, 'todo')
        self.assertEqual(self._form('form_type_cremation_authorization').state, 'to_sign')
        record = self._form('form_type_death_record')
        record.write({'document': base64.b64encode(b'%PDF-1.4 scan').decode(), 'document_name': 'constat.pdf'})
        self.assertEqual(record.state, 'ready')
        record.action_mark_done()
        self.assertEqual(record.state, 'done')
        self.assertEqual(record.done_by_id, self.env.user)
        record.action_reset_done()
        self.assertEqual(record.state, 'ready')
        record.not_needed = True
        self.assertEqual(record.state, 'not_needed')

    # The funeral home's own documents

    def test_signatures_keep_the_document(self):
        form = self._form('form_type_cremation_authorization')
        with self.assertRaises(UserError):
            form.action_mark_done()
        form.with_user(self.employee)._sign('director', 'Directeur Test', SIGNATURE)
        self.assertEqual(form.state, 'to_sign')
        self.assertFalse(form.document)
        form.with_user(self.employee)._sign('family', 'Jean Répondant', SIGNATURE, relation='Fils',
                                            on_site_user=self.employee)
        self.assertEqual(form.state, 'ready')
        self.assertTrue(form.document)
        self.assertEqual(len(form.document_checksum), 64)
        self.assertEqual(form.family_signed_on_site_by, self.employee)
        with self.assertRaises(UserError):
            form._sign('family', 'Jean Répondant', SIGNATURE)
        self.assertIn('signé sur place par Jean Répondant', self.case.message_ids[0].body)

    def test_change_after_signature_asks_the_signatures_again(self):
        form = self._form('form_type_personal_effects')
        form._sign('director', 'Directeur Test', SIGNATURE)
        form._sign('family', 'Jean Répondant', SIGNATURE)
        self.assertTrue(form.document)
        form.details = 'Une alliance\nDes lunettes'
        self.assertFalse(form.director_signature)
        self.assertFalse(form.family_signature)
        self.assertFalse(form.document)
        self.assertEqual(form.state, 'to_sign')

    def test_name_and_signature_are_required(self):
        form = self._form('form_type_ashes_release')
        with self.assertRaises(UserError):
            form._sign('family', ' ', SIGNATURE)

    def test_sign_wizard(self):
        form = self._form('form_type_ashes_release')
        action = form.with_user(self.employee).action_sign_director()
        wizard = self.env['ofunero.form.sign'].with_user(self.employee).with_context(action['context']).create({
            'signature': SIGNATURE,
        })
        self.assertEqual(wizard.name, 'Directeur Test')
        wizard.action_sign()
        self.assertEqual(form.director_signer_name, 'Directeur Test')

    def test_documents_print(self):
        form = self._form('form_type_cremation_authorization')
        form.details = 'Stimulateur cardiaque retiré'
        html = self.env['ir.actions.report']._render_qweb_html(
            'funeral_forms.action_report_form_document', form.ids)[0].decode()
        self.assertIn('irréversible', html)
        self.assertIn('Stimulateur cardiaque retiré', html)
        self.assertIn('Jean Répondant', html)

    # Government forms: a sheet to copy

    def test_declaration_sheet(self):
        self.case.action_open_death_declaration()
        self.case.death_declaration_ids.write({'father_first_name': 'Gérard', 'declarant_name': 'Jean Répondant'})
        form = self._form('form_type_death_declaration')
        rows = dict(row for _title, section in form._get_sheet_sections() for row in section)
        self.assertEqual(rows['Prénom du père (ou premier parent)'], 'Gérard')
        self.assertEqual(rows['Nom du déclarant'], 'Jean Répondant')
        self.assertEqual(rows['Date du mariage ou de l\'union'], '[à compléter]')
        html = self.env['ir.actions.report']._render_qweb_html(
            'funeral_forms.action_report_form_sheet', form.ids)[0].decode()
        self.assertIn('ne remplace pas le formulaire', html)
        self.assertIn('Gérard', html)

    def test_receipt_sheet_without_invoice(self):
        form = self._form('form_type_funeral_expenses_receipt')
        rows = dict(form._get_sheet_sections()[-1][1])
        self.assertEqual(rows['Factures'], '[à compléter]')
        self.assertIn('Total des frais funéraires payés', rows)

    def test_received_form_prints_nothing(self):
        with self.assertRaises(UserError):
            self._form('form_type_death_record').action_print()

    # Family space

    def test_respondent_signs_in_the_family_space(self):
        form = self._form('form_type_cremation_authorization')
        self.authenticate('repondant', 'repondant-password')
        home = self.url_open('/my/defunt/%d' % self.case.id)
        self.assertIn('documents attendent votre signature', home.text, "Un seul encadré pour tous.")
        page = self.url_open(self._url(form))
        self.assertEqual(page.status_code, 200)
        self.assertIn('irréversible', page.text)
        result = self.make_jsonrpc_request(self._url(form, '/signer'), {'name': 'Jean Répondant', 'signature': SIGNATURE})
        self.assertTrue(result.get('force_refresh'))
        self.assertEqual(form.family_signer_name, 'Jean Répondant')
        self.assertEqual(form.family_signer_relation, 'Enfant')
        self.assertFalse(form.family_signed_on_site_by)
        self.assertEqual(form.state, 'to_sign', "Le salon signe aussi.")

    def test_signed_document_is_downloaded(self):
        form = self._form('form_type_ashes_release')
        form._sign('director', 'Directeur Test', SIGNATURE)
        form._sign('family', 'Jean Répondant', SIGNATURE)
        self.authenticate('responsable', 'responsable-password')
        listing = self.url_open(self._url())
        self.assertIn('Remise des cendres', listing.text)
        self.assertNotIn('Déclaration de décès', listing.text, "Seuls les documents offerts à la famille.")
        response = self.url_open(self._url(form, '/pdf'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers['X-Content-Type-Options'], 'nosniff')

    @mute_logger('odoo.http')
    def test_manager_who_is_not_the_respondent_cannot_sign(self):
        form = self._form('form_type_cremation_authorization')
        self.authenticate('responsable', 'responsable-password')
        self.assertNotIn('attendent votre signature', self.url_open('/my/defunt/%d' % self.case.id).text)
        self.assertIn('Le répondant doit le signer.', self.url_open(self._url()).text)
        with self.assertRaises(Exception):
            self.make_jsonrpc_request(self._url(form, '/signer'), {'name': 'Luc', 'signature': SIGNATURE})
        self.assertFalse(form.family_signature)

    @mute_logger('odoo.http')
    def test_reader_does_not_see_the_documents(self):
        self.authenticate('lecteur', 'lecteur-password')
        self.assertEqual(self.url_open(self._url()).status_code, 404)
        form = self._form('form_type_cremation_authorization')
        self.assertEqual(self.url_open(self._url(form)).status_code, 404)

    @mute_logger('odoo.http')
    def test_document_not_offered_to_the_family_is_hidden(self):
        record = self._form('form_type_death_record')
        record.write({'document': base64.b64encode(b'%PDF-1.4 scan').decode(), 'document_name': 'constat.pdf'})
        self.authenticate('repondant', 'repondant-password')
        self.assertEqual(self.url_open(self._url(record, '/pdf')).status_code, 404)

    def test_employee_preview_shows_the_documents(self):
        form = self._form('form_type_ashes_release')
        form._sign('director', 'Directeur Test', SIGNATURE)
        form._sign('family', 'Jean Répondant', SIGNATURE)
        self.authenticate('directeur', 'directeur-password')
        listing = self.url_open(self._url())
        self.assertEqual(listing.status_code, 200)
        self.assertIn('Remise des cendres', listing.text)
        self.assertEqual(self.url_open(self._url(form, '/pdf')).status_code, 200)

    def test_warning_when_nobody_in_the_family_can_see(self):
        form = self._form('form_type_ashes_release')
        self.assertFalse(form.family_cannot_see)
        case = create_funeral_case(self.env, 'Rita Seule', disposition_type='cremation')
        case.action_add_forms()
        lonely = case.form_ids.filtered(lambda f: f.type_id == form.type_id)
        self.assertTrue(lonely.family_cannot_see)

    def test_employee_preview_shows_the_signature_on_the_home_screen(self):
        self.authenticate('directeur', 'directeur-password')
        home = self.url_open('/my/defunt/%d' % self.case.id)
        self.assertIn('documents attendent votre signature', home.text)
        form = self._form('form_type_cremation_authorization')
        page = self.url_open(self._url(form))
        self.assertIn('Aperçu : le répondant', page.text)
