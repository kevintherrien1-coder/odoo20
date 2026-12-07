"""The forms and reports of one case: who signs, where each one stands, its PDF.

The funeral home's own documents are printed and signed here. A government form
is never reproduced: Ofunero prints a sheet of the case's details to copy into
the official form, then keeps the signed copy, scanned.
"""

import hashlib

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools import BinaryBytes
from odoo.tools.misc import formatLang

from odoo.addons.funeral_deceased.controllers.obituary import format_date_fr
from odoo.addons.funeral_forms.models.ofunero_form_type import DOCUMENT_LAYOUTS, KINDS, LAYOUTS

SIGNER_MAX_LENGTH = 64
RELATION_MAX_LENGTH = 64
MISSING = '[à compléter]'
# Changing them makes the signed document another document.
DOCUMENT_FIELDS = {'details', 'type_id', 'case_id'}
FAMILY_SIGNATURE_FIELDS = (
    'family_signature', 'family_signer_name', 'family_signer_relation', 'family_signed_on',
    'family_signed_on_site_by', 'family_sign_ip',
)
DIRECTOR_SIGNATURE_FIELDS = ('director_signature', 'director_signer_name', 'director_signed_on')


class OfuneroForm(models.Model):
    _name = 'ofunero.form'
    _description = 'Formulaire du dossier'
    _order = 'sequence, id'

    case_id = fields.Many2one(
        'ofunero.funeral.case', string='Dossier funéraire', required=True, ondelete='cascade', index=True)
    type_id = fields.Many2one('ofunero.form.type', string='Formulaire', required=True, ondelete='restrict')
    name = fields.Char(related='type_id.name')
    sequence = fields.Integer(related='type_id.sequence', store=True)
    kind = fields.Selection(KINDS, related='type_id.kind')
    layout = fields.Selection(LAYOUTS, related='type_id.layout')
    organization = fields.Char(related='type_id.organization')
    recipient = fields.Selection(related='type_id.recipient')
    signed_by = fields.Char(related='type_id.signed_by')
    family_signs = fields.Boolean(related='type_id.family_signs')
    director_signs = fields.Boolean(related='type_id.director_signs')
    url = fields.Char(related='type_id.url')
    description = fields.Text(related='type_id.description')
    family_visible = fields.Boolean(
        string="Dans l'espace famille",
        help="Une fois prêt, le document est offert aux responsables et au répondant dans l'espace famille.")
    family_cannot_see = fields.Boolean(
        string='Personne ne le voit dans l’espace famille', compute='_compute_family_cannot_see')
    state = fields.Selection(
        selection=[
            ('todo', 'À faire'),
            ('to_sign', 'À signer'),
            ('ready', 'Prêt'),
            ('done', 'Remis ou transmis'),
            ('not_needed', 'Sans objet'),
        ],
        string='Où il en est', compute='_compute_state', store=True)
    not_needed = fields.Boolean(string='Sans objet pour ce dossier')
    details = fields.Text(
        string='Précisions',
        help="Imprimées dans le document : la liste des effets, l'urne, un stimulateur cardiaque retiré…")

    # Signatures of the funeral home's own documents
    family_signature = fields.Image(
        string='Signature du répondant', copy=False, attachment=True, max_width=1024, max_height=1024)
    family_signer_name = fields.Char(string='Signé par', copy=False)
    family_signer_relation = fields.Char(string='Lien avec le défunt', copy=False)
    family_signed_on = fields.Datetime(string='Signé le', copy=False)
    family_signed_on_site_by = fields.Many2one(
        'res.users', string='Signé sur place avec', copy=False, readonly=True,
        help="Employé qui a remis l'appareil du salon au répondant pour qu'il signe sur place.")
    family_sign_ip = fields.Char(string='Adresse IP de signature', copy=False, readonly=True)
    director_signature = fields.Image(
        string='Signature du salon', copy=False, attachment=True, max_width=1024, max_height=1024)
    director_signer_name = fields.Char(string='Signé pour le salon par', copy=False)
    director_signed_on = fields.Datetime(string='Signé par le salon le', copy=False)

    # The document: the signed PDF, or the scanned copy of a paper form
    document = fields.Binary(string='Document', attachment=True, copy=False)
    document_name = fields.Char(string='Nom du fichier', copy=False)
    document_checksum = fields.Char(
        string='Empreinte SHA-256', copy=False, readonly=True,
        help="Garantit l'intégrité du document signé dans Ofunero (Loi concernant le cadre "
             "juridique des technologies de l'information).")
    done_date = fields.Date(string='Remis ou transmis le', copy=False)
    done_to = fields.Char(string='À qui', copy=False, help="Par exemple : Directeur de l'état civil, extranet.")
    done_by_id = fields.Many2one('res.users', string='Par', copy=False)

    _type_unique = models.Constraint(
        'UNIQUE(case_id, type_id)', "Ce formulaire est déjà dans le dossier.")

    @api.depends('not_needed', 'done_date', 'document', 'kind', 'family_signs', 'director_signs',
                 'family_signature', 'director_signature')
    def _compute_state(self):
        for form in self:
            if form.not_needed:
                form.state = 'not_needed'
            elif form.done_date:
                form.state = 'done'
            elif form.document:
                form.state = 'ready'
            elif form.kind == 'ofunero' and form._get_missing_signers():
                form.state = 'to_sign'
            elif form.kind == 'ofunero':
                form.state = 'ready'
            else:
                form.state = 'todo'

    @api.depends('family_visible', 'case_id.responsible_partner_id', 'case_id.family_member_ids.portal_role',
                 'case_id.family_member_ids.partner_id')
    def _compute_family_cannot_see(self):
        for form in self:
            case = form.case_id
            # Same rule as the family space: the managers and the respondent, once invited.
            readers = case.family_member_ids.filtered(lambda member: member.partner_id and (
                member.portal_role == 'manager' or member.partner_id == case.responsible_partner_id))
            form.family_cannot_see = form.family_visible and not readers

    @api.model_create_multi
    def create(self, vals_list):
        types = self.env['ofunero.form.type'].browse([vals.get('type_id') for vals in vals_list])
        for vals, form_type in zip(vals_list, types):
            vals.setdefault('family_visible', form_type.family_visible)
        return super().create(vals_list)

    def write(self, vals):
        if DOCUMENT_FIELDS.intersection(vals):
            signed = self.filtered(lambda form: form.family_signature or form.director_signature)
            if signed:
                # The signatures were given to the former text: they are asked again.
                cleared = dict.fromkeys(FAMILY_SIGNATURE_FIELDS + DIRECTOR_SIGNATURE_FIELDS, False)
                cleared.update(document=False, document_name=False, document_checksum=False)
                super(OfuneroForm, signed).write(cleared)
                for form in signed:
                    form.case_id.message_post(body=self.env._(
                        "« %s » a changé après sa signature : les signatures sont à refaire.", form.name))
        return super().write(vals)

    # Signatures

    def _get_missing_signers(self):
        """'family' and 'director', for the signatures the document still waits for."""
        self.ensure_one()
        if self.kind != 'ofunero':
            return []
        missing = []
        if self.family_signs and not self.family_signature:
            missing.append('family')
        if self.director_signs and not self.director_signature:
            missing.append('director')
        return missing

    def _sign(self, role, name, signature, relation=None, on_site_user=None, ip=None):
        """Sign the funeral home's document as ``role`` ('family' or 'director').

        The last signature keeps the document in PDF, with its checksum.
        """
        self.ensure_one()
        name = (name or '').strip()[:SIGNER_MAX_LENGTH]
        if not name or not signature:
            raise UserError(self.env._("Le nom et la signature sont obligatoires."))
        if role not in self._get_missing_signers():
            raise UserError(self.env._("Ce document n'attend pas cette signature."))
        if self.state in ('done', 'not_needed'):
            raise UserError(self.env._("Ce document n'est plus à signer."))
        now = fields.Datetime.now()
        if role == 'family':
            values = {
                'family_signature': signature,
                'family_signer_name': name,
                'family_signer_relation': (relation or '').strip()[:RELATION_MAX_LENGTH],
                'family_signed_on': now,
                'family_signed_on_site_by': on_site_user.id if on_site_user else False,
                'family_sign_ip': (ip or '')[:64],
            }
        else:
            values = {
                'director_signature': signature,
                'director_signer_name': name,
                'director_signed_on': now,
            }
        # Not through write(): a signature does not undo the other one.
        super(OfuneroForm, self).write(values)
        if role == 'family' and on_site_user:
            body = self.env._("« %(form)s » signé sur place par %(name)s, sur l'appareil remis par %(user)s.",
                              form=self.name, name=name, user=on_site_user.name)
        elif role == 'family':
            body = self.env._("« %(form)s » signé par %(name)s dans l'espace famille.", form=self.name, name=name)
        else:
            body = self.env._("« %(form)s » signé pour le salon par %(name)s.", form=self.name, name=name)
        self.case_id.message_post(body=body)
        if not self._get_missing_signers():
            self._keep_signed_document()

    def _render_document(self):
        self.ensure_one()
        content, _report_type = self.env['ir.actions.report']._render_qweb_pdf(
            'funeral_forms.action_report_form_document', self.ids)
        return content

    def _keep_signed_document(self):
        self.ensure_one()
        content = self._render_document()
        super(OfuneroForm, self).write({
            'document': BinaryBytes(content),
            'document_name': '%s - %s.pdf' % (self.name, self.case_id.deceased_name or self.case_id.name),
            'document_checksum': hashlib.sha256(content).hexdigest(),
        })

    # Actions

    def _open_sign_wizard(self, role):
        self.ensure_one()
        if role not in self._get_missing_signers():
            raise UserError(self.env._("Ce document n'attend pas cette signature."))
        if role == 'family':
            name = self.case_id.responsible_partner_id.name or ''
        else:
            name = self.env.user.name
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._("Signer sur place") if role == 'family' else self.env._("Signer pour le salon"),
            'res_model': 'ofunero.form.sign',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_form_id': self.id, 'default_role': role, 'default_name': name},
        }

    def action_sign_director(self):
        return self._open_sign_wizard('director')

    def action_sign_family_on_site(self):
        return self._open_sign_wizard('family')

    def action_print(self):
        """The document of the funeral home, or the sheet to copy into a government form."""
        self.ensure_one()
        if self.kind == 'ofunero' and self.layout in DOCUMENT_LAYOUTS:
            return self.env.ref('funeral_forms.action_report_form_document').report_action(self)
        if self.kind == 'government' and self.layout:
            return self.env.ref('funeral_forms.action_report_form_sheet').report_action(self)
        raise UserError(self.env._("Ofunero n'imprime rien pour ce formulaire : joignez la copie reçue."))

    def action_mark_done(self):
        for form in self:
            if form.kind == 'ofunero' and form._get_missing_signers():
                raise UserError(self.env._("« %s » attend encore une signature.", form.name))
        self.write({'done_date': fields.Date.context_today(self), 'done_by_id': self.env.user.id})

    def action_reset_done(self):
        self.write({'done_date': False, 'done_by_id': False})

    def action_open_url(self):
        self.ensure_one()
        if not self.url:
            raise UserError(self.env._("Aucune page officielle pour ce formulaire."))
        return {'type': 'ir.actions.act_url', 'url': self.url, 'target': 'new'}

    # Values printed in the documents and sheets

    def _get_declaration(self):
        return self.case_id.death_declaration_ids[:1]

    def _format_value(self, record, field_name):
        """The value of a field as it is printed, '[à compléter]' when empty."""
        field = record._fields[field_name]
        value = record[field_name]
        if field.type == 'boolean':
            return self.env._("Oui") if value else self.env._("Non")
        if not value:
            return MISSING
        if field.type in ('date', 'datetime'):
            return format_date_fr(value)
        if field.type == 'selection':
            return dict(field._description_selection(self.env)).get(value, value)
        if field.type == 'many2one':
            return value.display_name
        return str(value)

    def _rows(self, record, field_names):
        return [(record._fields[name].string, self._format_value(record, name))
                for name in field_names]

    def _get_deceased_rows(self):
        declaration = self._get_declaration()
        if declaration:
            return self._rows(declaration, (
                'first_name', 'last_name', 'birth_name', 'sex', 'birth_date', 'birth_place',
                'last_address', 'death_date', 'death_time', 'death_place'))
        case = self.case_id
        address = ', '.join(part for part in (case.street, case.city, case.zip) if part)
        return self._rows(case, ('first_name', 'last_name', 'birth_name', 'birth_date', 'birth_place')) + [
            (self.env._("Dernier domicile"), address or MISSING),
        ] + self._rows(case, ('death_date', 'death_place'))

    def _get_funeral_home_rows(self):
        company = self.case_id.company_id
        address = ', '.join(part for part in (company.street, company.city, company.zip) if part)
        return [
            (self.env._("Entreprise de services funéraires"), company.name or MISSING),
            (self.env._("Adresse"), address or MISSING),
            (self.env._("Téléphone"), company.phone or MISSING),
            (self.env._("Directeur funéraire"), self.case_id.user_id.name or MISSING),
        ]

    def _get_respondent_rows(self):
        partner = self.case_id.responsible_partner_id
        if not partner:
            return [(self.env._("Répondant"), MISSING)]
        address = ', '.join(part for part in (partner.street, partner.city, partner.zip) if part)
        return [
            (self.env._("Nom"), partner.name),
            (self.env._("Adresse"), address or MISSING),
            (self.env._("Téléphone"), partner.phone or MISSING),
            (self.env._("Courriel"), partner.email or MISSING),
        ]

    def _get_declarant_rows(self):
        declaration = self._get_declaration()
        if not declaration:
            return [(self.env._("Déclarant"), MISSING)]
        return self._rows(declaration, ('declarant_name', 'declarant_relation', 'declarant_phone', 'declarant_email'))

    def _get_payment_rows(self):
        """Invoices of the case's contracts and what was paid, for Retraite Québec's receipt."""
        # sudo: an employee without the sales or invoicing rights still prints the receipt.
        orders = self.env['sale.order'].sudo().search([('case_id', '=', self.case_id.id), ('state', '=', 'sale')])
        invoices = orders.invoice_ids.filtered(
            lambda move: move.state == 'posted' and move.move_type == 'out_invoice')
        rows = []
        total_paid = 0.0
        for invoice in invoices.sorted('invoice_date'):
            paid = invoice.amount_total - invoice.amount_residual
            total_paid += paid
            rows.append((
                self.env._("Facture %(name)s du %(date)s, à %(partner)s",
                           name=invoice.name, date=format_date_fr(invoice.invoice_date),
                           partner=invoice.partner_id.name),
                self.env._("%(paid)s payés sur %(total)s",
                           paid=self._format_amount(paid), total=self._format_amount(invoice.amount_total)),
            ))
        if not rows:
            rows.append((self.env._("Factures"), MISSING))
        rows.append((self.env._("Total des frais funéraires payés"), self._format_amount(total_paid)))
        return rows

    def _format_amount(self, amount):
        currency = self.case_id.currency_id
        return '%s $' % ('{:,.2f}'.format(amount).replace(',', ' ').replace('.', ','),) if currency.name == 'CAD' \
            else '%.2f %s' % (amount, currency.name or '')

    def _get_sheet_sections(self):
        """[(title, [(label, value)])]: what to copy into the official form."""
        self.ensure_one()
        _ = self.env._
        declaration = self._get_declaration()
        layout = self.layout
        sections = [(_("La personne décédée"), self._get_deceased_rows())]
        if layout == 'death_declaration':
            if declaration:
                sections += [
                    (_("Dernier mariage ou union civile"), self._rows(declaration, (
                        'marital_status', 'union_date', 'union_place', 'dissolution_date', 'judgment_number',
                        'dissolution_place', 'spouse_first_name', 'spouse_birth_name', 'spouse_birth_date',
                        'spouse_birth_place'))),
                    (_("Parents"), self._rows(declaration, (
                        'father_first_name', 'father_last_name', 'mother_first_name', 'mother_birth_name'))),
                    (_("Déclarant"), self._get_declarant_rows()),
                    (_("Disposition du corps"), self._rows(declaration, (
                        'disposition_mode', 'disposition_date', 'disposition_place'))),
                ]
            else:
                sections.append((_("Déclaration de décès"), [(
                    _("Renseignements de la famille"), _("La déclaration n'est pas encore remplie dans le dossier."))]))
            sections.append((_("Entreprise de services funéraires"), self._get_funeral_home_rows()))
        elif layout == 'death_attestation':
            sections.append((_("Entreprise de services funéraires"), self._get_funeral_home_rows()))
        elif layout == 'simplified_transmission':
            sections.append((_("Déclarant"), self._get_declarant_rows()))
        elif layout == 'funeral_expenses_receipt':
            sections += [
                (_("Entreprise de services funéraires"), self._get_funeral_home_rows()),
                (_("Frais funéraires"), self._get_payment_rows()),
            ]
        elif layout == 'survivors_benefits':
            if declaration:
                sections.append((_("Conjoint"), self._rows(declaration, (
                    'marital_status', 'spouse_first_name', 'spouse_birth_name', 'spouse_birth_date'))))
            sections.append((_("Personne qui fait la demande (répondant)"), self._get_respondent_rows()))
        else:
            sections += [
                (_("Répondant"), self._get_respondent_rows()),
                (_("Entreprise de services funéraires"), self._get_funeral_home_rows()),
            ]
        return sections

    def _get_document_values(self):
        """Plain values of the funeral home's document, for the PDF and the family space."""
        self.ensure_one()
        case = self.case_id
        respondent = case.responsible_partner_id
        return {
            'deceased_name': case.deceased_name or '',
            'birth_date': format_date_fr(case.birth_date),
            'death_date': format_date_fr(case.death_date),
            'death_place': case.death_place or '',
            'funeral_home': case.company_id.name or '',
            'signer_name': self.family_signer_name or respondent.name or '',
            'signer_relation': self.family_signer_relation or '',
            'details': self.details or '',
        }
