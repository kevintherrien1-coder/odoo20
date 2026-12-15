from odoo.tests import TransactionCase, tagged

from .common import create_funeral_case


@tagged('post_install', '-at_install')
class TestPartnerLang(TransactionCase):
    """New contacts are French, so are the invoices and emails sent to them."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env['res.lang']._activate_lang('fr_CA')
        # As in a database created in English: the default language of contacts.
        cls.env['ir.default'].set('res.partner', 'lang', 'en_US')
        cls.env['res.partner']._ofunero_set_default_lang()

    def test_backend_contact_is_french(self):
        partner = self.env['res.partner'].with_context(lang='en_US').create({'name': 'Marie Exemple'})
        self.assertEqual(partner.lang, 'fr_CA')

    def test_funeral_case_person_is_french(self):
        case = create_funeral_case(self.env, 'Paul Exemple')
        self.assertEqual(case.partner_id.lang, 'fr_CA')

    def test_website_visitor_contact_is_french(self):
        public = self.env.ref('base.public_user')
        partner = self.env['res.partner'].with_user(public).sudo().create({'name': 'Visiteur Exemple'})
        self.assertEqual(partner.lang, 'fr_CA')

    def test_explicit_lang_is_kept(self):
        partner = self.env['res.partner'].create({'name': 'John Example', 'lang': 'en_US'})
        self.assertEqual(partner.lang, 'en_US')

    def test_invoice_email_is_french(self):
        partner = self.env['res.partner'].create({'name': 'Client Exemple'})
        invoice = self.env['account.move'].create({
            'move_type': 'out_invoice',
            'partner_id': partner.id,
            'invoice_line_ids': [(0, 0, {'name': 'Service funéraire', 'quantity': 1, 'price_unit': 100.0})],
        })
        template = self.env.ref('account.email_template_edi_invoice')
        send = self.env['account.move.send']
        lang = send._get_default_mail_lang(invoice, template)
        self.assertEqual(lang, 'fr_CA')
        subject = send._get_default_mail_subject(invoice, template, lang)
        self.assertIn('Facture', subject)
