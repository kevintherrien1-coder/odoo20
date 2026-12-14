import base64

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.fields import Command

# Values a public pre-arrangement request may set on a contact.
REQUEST_PARTNER_FIELDS = ('first_name', 'last_name', 'birth_date', 'email', 'phone',
                          'street', 'city', 'zip', 'state_id', 'country_id', 'lang')


class OfuneroFuneralCase(models.Model):
    _inherit = 'ofunero.funeral.case'

    case_type = fields.Selection(
        selection=[('at_need', 'Au décès'), ('prearrangement', 'Préarrangement')],
        string='Type de dossier', default='at_need', required=True, tracking=True)
    stage = fields.Selection(
        selection_add=[('prearrangement', 'Préarrangement'), ('end_of_life',)],
        ondelete={'prearrangement': 'set default'},
    )
    prearrangement_wishes = fields.Text(
        string='Volontés exprimées', help="Rite, lieu, musique, textes : ce que la personne souhaite.")
    prearrangement_date = fields.Date(string='Date du préarrangement')
    converted_date = fields.Date(string='Converti au décès le', readonly=True, copy=False)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('case_type') == 'prearrangement':
                vals.setdefault('stage', 'prearrangement')
                vals.setdefault('prearrangement_date', fields.Date.context_today(self))
        return super().create(vals_list)

    def action_convert_to_at_need(self):
        """Turn a pre-arrangement into an at-need case, in the same case.

        The signed contract stays linked to the case and a frozen PDF copy is
        attached, so that later changes never alter what was signed.
        """
        for case in self:
            if case.case_type != 'prearrangement':
                raise UserError(self.env._("Le dossier %s n'est pas un préarrangement.", case.name))
            contracts = case.sudo().sale_order_ids.filtered(
                lambda order: order.is_prearrangement and order.state == 'sale')
            for contract in contracts:
                case._attach_frozen_contract(contract)
            case.write({
                'case_type': 'at_need',
                'stage': 'first_call',
                'converted_date': fields.Date.context_today(case),
            })
            case.message_post(body=self.env._(
                "Préarrangement converti au décès. Contrat(s) d'origine conservé(s) : %s",
                ', '.join(contracts.mapped('name')) or self.env._("aucun contrat signé"),
            ))
        return True

    def _attach_frozen_contract(self, contract):
        self.ensure_one()
        content, report_type = self.env['ir.actions.report']._render_qweb_pdf(
            'sale.action_report_saleorder', contract.ids)
        extension = 'pdf' if report_type == 'pdf' else 'html'
        return self.env['ir.attachment'].create({
            'name': self.env._("Contrat de préarrangement %s (version signée).%s", contract.name, extension),
            'datas': base64.b64encode(content),
            'res_model': self._name,
            'res_id': self.id,
            'mimetype': 'application/pdf' if extension == 'pdf' else 'text/html',
        })

    @api.model
    def _get_request_contact(self, vals, case_type=None):
        """Return the contact of a public request: the existing one, or a new one.

        A contact is reused only when it is the single living person with the
        same email, first and last names (and birth date, when both have one),
        so that a request never lands on someone else. Its known values are
        kept: a public form only fills what is missing. With ``case_type``, the
        contact becomes the person of a case: one whose case is of another
        type is not reused (a person has a single case).
        """
        values = {key: vals[key] for key in REQUEST_PARTNER_FIELDS if vals.get(key)}
        Partner = self.env['res.partner']
        if values.get('email') and values.get('first_name') and values.get('last_name'):
            contacts = Partner.search([
                ('email_normalized', '=', values['email']),
                ('first_name', '=ilike', values['first_name']),
                ('last_name', '=ilike', values['last_name']),
                ('is_company', '=', False),
                ('is_deceased', '=', False),
            ], limit=2)
            birth_date = values.get('birth_date')
            if birth_date:
                contacts = contacts.filtered(
                    lambda contact: not contact.birth_date or contact.birth_date == birth_date)
            if case_type and contacts:
                other_cases = self.with_context(active_test=False).search([
                    ('partner_id', 'in', contacts.ids), ('case_type', '!=', case_type)])
                contacts -= other_cases.partner_id
            if len(contacts) == 1:
                missing = {key: value for key, value in values.items() if not contacts[key]}
                if missing:
                    contacts.write(missing)
                return contacts
        return Partner.create(values)

    @api.model
    def _create_prearrangement_request(self, template, options, beneficiary_vals, buyer_vals=None, wishes=''):
        """Record a pre-arrangement request made on the website.

        Creates the contacts, a 'Préarrangement' case and a draft quotation
        from the package; nothing is signed nor paid. The values must already
        be validated (see the website controller).

        :param template: sale.order.template offered in pre-arrangement
        :param options: sale.order.template.line chosen among the package options
        :param dict beneficiary_vals: contact values of the person concerned
        :param dict buyer_vals: contact values of the buyer, None if it is the beneficiary
        :return: the draft sale.order
        """
        template.ensure_one()
        if not template.is_prearrangement_offer:
            raise UserError(self.env._("Ce forfait n'est pas offert en préarrangement."))
        base_lines, allowed_options = template._get_prearrangement_lines()
        if options - allowed_options:
            raise UserError(self.env._("Option invalide."))

        beneficiary = self._get_request_contact(beneficiary_vals, case_type='prearrangement')
        buyer = self._get_request_contact(buyer_vals) if buyer_vals else beneficiary

        # A person has a single case: a new request of the same person goes in it.
        case = self.with_context(active_test=False).search([('partner_id', '=', beneficiary.id)], limit=1)
        if case:
            if wishes:
                case.message_post(body=self.env._("Volontés exprimées dans la demande en ligne : %s", wishes))
        else:
            case = self.create({
                'partner_id': beneficiary.id,
                'responsible_partner_id': buyer.id,
                'case_type': 'prearrangement',
                'prearrangement_wishes': wishes or False,
                'user_id': template.prearrangement_user_id.id or self.env.ref('base.user_admin').id,
                'company_id': template.company_id.id or self.env.company.id,
            })
        order = self.env['sale.order'].create({
            'partner_id': buyer.id,
            'case_id': case.id,
            'company_id': case.company_id.id,
            'sale_order_template_id': template.id,
            'is_prearrangement': True,
            'concluded_off_premises': True,
            'signature_place': self.env._("En ligne"),
            'origin': self.env._("Demande en ligne"),
            'user_id': case.user_id.id,
        })
        line_commands = [
            Command.create(line._prepare_order_line_values(order.fiscal_position_id, order.currency_id))
            for line in base_lines
        ]
        if options:
            line_commands.append(Command.create({
                'display_type': 'line_section', 'name': self.env._("Options choisies")}))
            for line in options:
                vals = line._prepare_order_line_values(order.fiscal_position_id, order.currency_id)
                vals['is_optional'] = False
                line_commands.append(Command.create(vals))
        for sequence, command in enumerate(line_commands):
            command[2]['sequence'] = sequence
        order.order_line = line_commands

        case.activity_schedule(
            'mail.mail_activity_data_todo',
            user_id=case._get_alert_user().id,
            summary=self.env._("Demande de préarrangement en ligne"),
            note=self.env._("Valider le devis %(order)s avec le client puis l'envoyer pour signature.",
                            order=order.name),
        )
        return order
