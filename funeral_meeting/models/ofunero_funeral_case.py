from datetime import timedelta

from babel.dates import format_date as babel_format_date
from markupsafe import Markup

from odoo import Command, api, fields, models

SALESMAN = 'sales_team.group_sale_salesman'


class OfuneroFuneralCase(models.Model):
    _inherit = 'ofunero.funeral.case'

    meeting_date = fields.Date(string='Date de la rencontre', copy=False)
    meeting_time = fields.Float(
        string='Heure de la rencontre', copy=False,
        help="Heure locale. Laissez vide si elle n'est pas encore fixée.")
    meeting_location_id = fields.Many2one(
        'res.partner', string='Lieu de la rencontre', copy=False, ondelete='set null',
        domain=[('is_funeral_location', '=', True)])
    meeting_when_label = fields.Char(
        string='Quand (texte)', compute='_compute_meeting_when_label',
        help="Ex. « jeudi 14 janvier 2027 à 14 h », pour les courriels à la famille.")
    meeting_done_date = fields.Date(string='Rencontre terminée le', readonly=True, copy=False)
    will_status = fields.Selection(
        [('yes', 'Oui'), ('no', 'Non'), ('unknown', 'Ne sait pas')],
        string='Testament', help="Utile pour la RRQ et la succession. On ne le lit pas à la place du notaire.")
    notary = fields.Char(string='Notaire')
    exposition_kind = fields.Selection(
        [('body', 'Avec le corps'), ('urn', "Avec l'urne"), ('none', 'Aucune')],
        string='Exposition', help="Moment où les proches viennent se recueillir au salon.")
    embalming = fields.Selection(
        [('yes', 'Oui'), ('no', 'Non'), ('undecided', 'À décider')],
        string='Embaumement',
        help="Thanatopraxie : soin qui conserve le corps et lui donne un aspect paisible, "
             "surtout pour une exposition.")
    ceremony_kind = fields.Selection(
        [('religious', 'Religieuse'), ('secular', 'Laïque'), ('none', 'Aucune')], string='Cérémonie')
    cemetery_id = fields.Many2one(
        'res.partner', string='Cimetière', ondelete='restrict',
        domain=[('is_funeral_location', '=', True), ('funeral_location_type', '=', 'cemetery')])
    plot_status = fields.Selection(
        [('owned', 'Achetée'), ('to_buy', 'À acheter'), ('none', 'Aucune')],
        string='Concession', help="Droit sur un terrain ou une niche au cimetière. Vérifiez qui le détient.")
    ashes_destination = fields.Selection(
        [('columbarium', 'Columbarium'), ('buried', 'Inhumées'), ('family', 'Remises à la famille'),
         ('scattered', 'Dispersées'), ('undecided', 'À décider')],
        string='Cendres', help="Columbarium : bâtiment avec des niches pour les urnes.")
    donation_charity = fields.Char(
        string='Dons in memoriam', help="Organisme qui reçoit les dons à la place des fleurs ; va dans l'avis.")
    meeting_check_ids = fields.One2many('ofunero.meeting.check', 'case_id', string='À ne pas oublier')
    meeting_declaration_status = fields.Char(
        string='Déclaration de décès', compute='_compute_meeting_declaration_status')
    meeting_missing = fields.Text(string='Obligatoire à compléter', compute='_compute_meeting_missing')
    meeting_missing_count = fields.Integer(compute='_compute_meeting_missing')

    # The package the contract starts from, among those of the disposition chosen.
    meeting_package_id = fields.Many2one(
        'sale.order.template', string='Forfait', groups=SALESMAN,
        domain="['|', ('funeral_disposition_type', '=', False), ('funeral_disposition_type', '=', disposition_type)]",
        help="Le devis créé depuis la rencontre part de ce forfait. Seuls les forfaits qui conviennent "
             "à la disposition choisie sont proposés.")

    # The contract of the meeting, edited from the meeting screen.
    meeting_order_id = fields.Many2one(
        'sale.order', compute='_compute_meeting_order_id', search='_search_meeting_order_id', groups=SALESMAN)
    meeting_concluded_off_premises = fields.Boolean(
        related='meeting_order_id.concluded_off_premises', readonly=False, groups=SALESMAN)
    meeting_signature_place = fields.Char(
        related='meeting_order_id.signature_place', readonly=False, groups=SALESMAN)
    meeting_cancellation_free_until = fields.Date(
        related='meeting_order_id.cancellation_free_until', groups=SALESMAN)
    meeting_registry_consulted_date = fields.Date(
        related='meeting_order_id.registry_consulted_date', readonly=False, groups=SALESMAN)
    meeting_copy_recipient_id = fields.Many2one(
        related='meeting_order_id.copy_recipient_id', readonly=False, groups=SALESMAN)
    meeting_copy_waived = fields.Boolean(
        related='meeting_order_id.copy_waived', readonly=False, groups=SALESMAN)
    meeting_amount_total = fields.Monetary(related='meeting_order_id.amount_total', groups=SALESMAN)
    meeting_refusal_warning = fields.Char(related='meeting_order_id.meeting_refusal_warning', groups=SALESMAN)
    meeting_amount_trust = fields.Monetary(related='meeting_order_id.amount_trust', groups=SALESMAN)

    @api.depends('sale_order_ids.state', 'sale_order_ids.is_prearrangement', 'case_type')
    def _compute_meeting_order_id(self):
        for case in self:
            orders = case.sale_order_ids.filtered(lambda order: order.state != 'cancel')
            if case.case_type == 'prearrangement':
                orders = orders.filtered('is_prearrangement')
            case.meeting_order_id = orders[:1]

    def _search_meeting_order_id(self, operator, value):
        # Lets the ORM find the case of a contract edited from the meeting screen.
        return [('sale_order_ids', operator, value)]

    @api.depends('death_declaration_ids.missing_information', 'death_declaration_ids.state')
    def _compute_meeting_declaration_status(self):
        for case in self:
            declaration = case.death_declaration_ids[:1]
            if not declaration:
                case.meeting_declaration_status = self.env._("Pas encore commencée")
            elif declaration.missing_information:
                case.meeting_declaration_status = self.env._("À compléter : %s", declaration.missing_information)
            else:
                case.meeting_declaration_status = self.env._("Complète")

    @api.depends(
        'case_type', 'responsible_partner_id', 'disposition_type', 'death_declaration_ids.missing_information',
        'meeting_check_ids.done', 'sale_order_ids.state', 'sale_order_ids.signature_place',
        'sale_order_ids.registry_consulted_date', 'sale_order_ids.copy_recipient_id', 'sale_order_ids.copy_waived',
    )
    def _compute_meeting_missing(self):
        for case in self:
            missing = case._get_meeting_missing('1')
            case.meeting_missing = '\n'.join('• ' + label for label in missing)
            case.meeting_missing_count = len(missing)

    def _get_meeting_missing(self, priority):
        """Return the labels of what the meeting still lacks, for one priority.

        '1' is what the law requires or what blocks the funeral: shown during the
        meeting. '2' is what can be completed later: listed in an activity.
        """
        self.ensure_one()
        # The contract is read for the check only: the counselor may not see sales.
        order = self.sudo().meeting_order_id
        missing = []
        if priority == '1':
            if self.case_type == 'prearrangement':
                checks = [
                    (self.responsible_partner_id, self.env._("Acheteur (qui signe et paie)")),
                    (order, self.env._("Devis du préarrangement")),
                    (not order or order.registry_consulted_date, self.env._("Consultation du registre de l'OPC")),
                    (not order or order.signature_place, self.env._("Lieu de signature")),
                    (not order or order.copy_recipient_id or order.copy_waived,
                     self.env._("Copie au tiers ou renonciation")),
                ]
            else:
                declaration = self.death_declaration_ids[:1]
                checks = [
                    (self.responsible_partner_id, self.env._("Répondant (qui signe et paie)")),
                    (declaration, self.env._("Déclaration de décès")),
                    (not declaration or not declaration.missing_information,
                     self.env._("Déclaration de décès : %s", declaration.missing_information)),
                    (self.disposition_type, self.env._("Mode de disposition")),
                    (order, self.env._("Devis du contrat")),
                ]
        else:
            checks = [
                (self.disposition_type or self.case_type != 'prearrangement', self.env._("Mode de disposition")),
                (self.exposition_kind, self.env._("Exposition")),
                (self.ceremony_kind, self.env._("Cérémonie")),
                (self.exposition_kind != 'body' or self.embalming, self.env._("Embaumement")),
                (self.disposition_type != 'burial' or self.cemetery_id, self.env._("Cimetière")),
                (self.disposition_type != 'cremation' or self.ashes_destination, self.env._("Destination des cendres")),
            ]
        missing = [label for ok, label in checks if not ok]
        missing += self.meeting_check_ids.filtered(
            lambda check: check.meeting_type == self.case_type and check.priority == priority and not check.done,
        ).mapped('name')
        return missing

    def _ensure_meeting_checks(self):
        """Add to each case the items of its kind of meeting that it lacks."""
        items = self.env['ofunero.meeting.item'].search([])
        for case in self:
            # A pre-arrangement turned at-need starts a new list; the signed contract keeps the record.
            case.meeting_check_ids.filtered(lambda check: check.meeting_type != case.case_type).unlink()
            present = case.meeting_check_ids.item_id
            todo = items.filtered(lambda item: item.meeting_type == case.case_type) - present
            if todo:
                self.env['ofunero.meeting.check'].create([
                    {'case_id': case.id, 'item_id': item.id} for item in todo])

    @api.depends('meeting_date', 'meeting_time')
    def _compute_meeting_when_label(self):
        for case in self:
            if not case.meeting_date:
                case.meeting_when_label = False
                continue
            # Emails to the families are written in French: Quebec date and hour.
            label = babel_format_date(case.meeting_date, 'EEEE d MMMM y', locale='fr_CA')
            if case.meeting_time:
                hours, minutes = divmod(round(case.meeting_time * 60), 60)
                label += ' à %d h %02d' % (hours, minutes) if minutes else ' à %d h' % hours
            case.meeting_when_label = label

    def action_open_meeting(self):
        """Open the guided screen of the meeting that fits the case."""
        self.ensure_one()
        self._ensure_meeting_checks()
        if not self.meeting_date:
            self.meeting_date = fields.Date.context_today(self)
        view = 'funeral_meeting.ofunero_funeral_case_view_form_meeting_%s' % (
            'prearrangement' if self.case_type == 'prearrangement' else 'at_need')
        return {
            'type': 'ir.actions.act_window',
            'name': self.env._("Rencontre avec la famille"),
            'res_model': self._name,
            'res_id': self.id,
            'view_mode': 'form',
            'views': [(self.env.ref(view).id, 'form')],
            'target': 'current',
        }

    def action_open_meeting_declaration(self):
        """Open the death declaration in a dialog, over the meeting screen."""
        action = self.action_open_death_declaration()
        action['target'] = 'new'
        return action

    def _get_meeting_triggers(self):
        """Return the choices of the meeting that bring an item to the contract."""
        self.ensure_one()
        triggers = {
            'disposition_burial': self.disposition_type == 'burial',
            'disposition_cremation': self.disposition_type == 'cremation',
            'embalming': self.exposition_kind == 'body' and self.embalming == 'yes',
            'exposition_body': self.exposition_kind == 'body',
            'exposition_urn': self.exposition_kind == 'urn',
            'ceremony_religious': self.ceremony_kind == 'religious',
            'ceremony_secular': self.ceremony_kind == 'secular',
            'plot_to_buy': self.disposition_type in ('burial', 'cremation') and self.plot_status == 'to_buy',
            'ashes_columbarium': self.disposition_type == 'cremation' and self.ashes_destination == 'columbarium',
            'ashes_buried': self.disposition_type == 'cremation' and self.ashes_destination == 'buried',
            'ashes_scattered': self.disposition_type == 'cremation' and self.ashes_destination == 'scattered',
        }
        return {trigger for trigger, chosen in triggers.items() if chosen}

    def _get_meeting_refusals(self):
        """Return the choices the family turned down: their items do not belong in the contract."""
        self.ensure_one()
        exposition = self.exposition_kind
        ceremony = self.ceremony_kind
        ashes = self.ashes_destination if self.ashes_destination != 'undecided' else False
        refused = {
            'embalming': self.embalming == 'no' or exposition in ('urn', 'none'),
            'exposition_body': exposition in ('urn', 'none'),
            'exposition_urn': exposition in ('body', 'none'),
            'ceremony_religious': ceremony in ('secular', 'none'),
            'ceremony_secular': ceremony in ('religious', 'none'),
            'plot_to_buy': self.plot_status in ('owned', 'none'),
            'ashes_columbarium': bool(ashes) and ashes != 'columbarium',
            'ashes_buried': bool(ashes) and ashes != 'buried',
            'ashes_scattered': bool(ashes) and ashes != 'scattered',
        }
        return {trigger for trigger, no in refused.items() if no}

    def _add_meeting_items(self, order):
        """Add to the quotation the items of the meeting choices it lacks.

        A choice already covered by a line (from the package, or added by hand)
        adds nothing. Items reserved to another disposition are left out.
        Return the number of lines added.
        """
        self.ensure_one()
        if order.state not in ('draft', 'sent'):
            return 0
        covered = set(order.order_line.product_id.mapped('funeral_meeting_trigger'))
        todo = self._get_meeting_triggers() - covered
        if not todo:
            return 0
        products = self.env['product.product'].search([
            ('funeral_meeting_trigger', 'in', list(todo)),
            ('sale_ok', '=', True),
            ('company_id', 'in', [False, order.company_id.id]),
        ]).filtered(lambda p: not p.funeral_disposition_type or not self.disposition_type
                    or p.funeral_disposition_type == self.disposition_type)
        # One item per choice: the first one the funeral home lists.
        chosen = self.env['product.product']
        for trigger in todo:
            chosen |= products.filtered(lambda p, t=trigger: p.funeral_meeting_trigger == t)[:1]
        products = chosen
        if not products:
            return 0
        order.write({'order_line': [
            Command.create({'display_type': 'line_section', 'name': self.env._("Choix de la rencontre")}),
        ] + [Command.create({'product_id': product.id}) for product in products]})
        return len(products)

    def action_add_meeting_items(self):
        """Button of the meeting screen: bring the choices of the family to the quotation."""
        self.ensure_one()
        order = self.meeting_order_id
        added = self._add_meeting_items(order) if order else 0
        if added:
            message = self.env._("%s item(s) ajouté(s) au devis d'après les choix de la rencontre.", added)
        else:
            message = self.env._("Rien à ajouter : le devis couvre déjà les choix de la rencontre.")
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {'message': message, 'type': 'success' if added else 'info',
                       'next': {'type': 'ir.actions.client', 'tag': 'soft_reload'}},
        }

    def _create_meeting_contract(self):
        """Create the quotation of the meeting from its package and choices."""
        self.ensure_one()
        values = {
            'partner_id': self.responsible_partner_id.id,
            'case_id': self.id,
            'company_id': self.company_id.id or self.env.company.id,
            'sale_order_template_id': self.meeting_package_id.id,
        }
        if self.case_type == 'prearrangement':
            values.update({'is_prearrangement': True, 'prearrangement_beneficiary_id': self.partner_id.id})
        order = self.env['sale.order'].create(values)
        self._fill_meeting_contract(order)
        return order

    def _fill_meeting_contract(self, order):
        """Fill an empty quotation with the package and the items of the meeting."""
        self.ensure_one()
        if self.meeting_package_id:
            order.sale_order_template_id = self.meeting_package_id
            # The same lines as choosing the package on the quotation form.
            order._onchange_sale_order_template_id()
        self._add_meeting_items(order)

    def action_open_meeting_contract(self):
        """Open the contract of the meeting, or a new quotation for the case.

        With a respondent, the quotation is created at once, filled with the
        package and the items of the meeting choices.
        """
        self.ensure_one()
        if not self.sale_order_ids and self.responsible_partner_id:
            order = self._create_meeting_contract()
            return {
                'type': 'ir.actions.act_window',
                'res_model': 'sale.order',
                'res_id': order.id,
                'views': [(False, 'form')],
                'target': 'current',
            }
        order = self.meeting_order_id
        if order.state in ('draft', 'sent') and not order.order_line:
            # A quotation created empty before the package was chosen.
            self._fill_meeting_contract(order)
        action = self.action_view_sale_orders()
        if self.meeting_package_id:
            action['context'] = {**action['context'], 'default_sale_order_template_id': self.meeting_package_id.id}
        if self.case_type == 'prearrangement':
            action['context'] = {
                **action['context'],
                'default_is_prearrangement': True,
                'default_prearrangement_beneficiary_id': self.partner_id.id,
            }
        if not self.sale_order_ids:
            action.update({'views': [(False, 'form')], 'res_id': False})
        return action

    def action_finish_meeting(self):
        """End the meeting: next stage, and an activity for what is left.

        Never blocks: a counselor must not get stuck in front of the family.
        """
        followup_type = self.env.ref('funeral_meeting.mail_activity_type_meeting_followup')
        todo_type = self.env.ref('mail.mail_activity_data_todo')
        legacy_prefix = self.env._("Rencontre : ")  # reminders created before the dedicated type
        for case in self:
            missing = case._get_meeting_missing('1') + case._get_meeting_missing('2')
            values = {'meeting_done_date': fields.Date.context_today(case)}
            if case.case_type == 'at_need' and case.stage in ('end_of_life', 'first_call'):
                values['stage'] = 'arrangements'
            case.write(values)
            # One reminder per case: the list of a previous end of meeting is outdated,
            # replaced by the new one, or done when nothing is left.
            previous = case.activity_ids.filtered(
                lambda a: a.activity_type_id == followup_type or (
                    a.activity_type_id == todo_type and (a.summary or '').startswith(legacy_prefix)))
            if previous and not missing:
                previous.action_done()
            else:
                previous.unlink()
            if missing:
                case.activity_schedule(
                    'funeral_meeting.mail_activity_type_meeting_followup',
                    date_deadline=fields.Date.context_today(case) + timedelta(days=1),
                    summary=self.env._("Rencontre : %s point(s) à compléter", len(missing)),
                    note=Markup('<ul>%s</ul>') % Markup().join(Markup('<li>%s</li>') % label for label in missing),
                    user_id=case._get_alert_user(self.env.user).id,
                )
            case.message_post(body=self.env._("Rencontre avec la famille terminée."))
        if len(self) == 1:
            return {
                'type': 'ir.actions.act_window',
                'res_model': self._name,
                'res_id': self.id,
                'view_mode': 'form',
                'views': [(False, 'form')],
                'target': 'current',
            }
        return True
