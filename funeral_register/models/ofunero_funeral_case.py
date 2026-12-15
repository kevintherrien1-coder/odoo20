"""Register of funeral activities (Loi sur les activités funéraires, A-5.02, art. 16;
Règlement d'application, A-5.02, r. 1, art. 29 to 38).

The register is a view of the case: what other modules already hold (identity,
transfer, visitations, disposition) is read from them, only what nothing holds
yet is added here.

Retention (r. 1, art. 30): the register of a case is kept 5 years after the end
of the services, defined in ``_compute_register_retention``. Until then the case
and its register data cannot be deleted; every change is kept in the chatter.
"""

from dateutil.relativedelta import relativedelta
from markupsafe import Markup

from odoo import api, fields, models
from odoo.exceptions import UserError

CREMATION_TYPES = [
    ('flame', 'Par le feu'),
    ('alkaline', 'Hydrolyse alcaline'),
]
RETENTION_YEARS = 5


class OfuneroFuneralCase(models.Model):
    _inherit = 'ofunero.funeral.case'

    # General part (art. 32)
    death_certificate_number = fields.Char(string='N° du constat de décès', copy=False, tracking=True)
    coroner_file_number = fields.Char(
        string='N° de dossier du coroner', copy=False,
        help="Quand le coroner a été avisé du décès : remplace le numéro du constat au registre.", tracking=True)
    register_sex = fields.Char(string='Sexe', compute='_compute_register_identity')
    register_death_time = fields.Char(string='Heure du décès', compute='_compute_register_identity')

    # Initial transport (art. 33): the first transfer of the Services tab
    register_transfer_id = fields.Many2one(
        'ofunero.room.booking', string='Transfert de prise en charge',
        compute='_compute_register_transfer', store=True)
    register_pickup_date = fields.Datetime(
        string='Prise en charge le', compute='_compute_register_transfer', store=True,
        help="Heure où le transfert a été marqué complété, sinon son heure prévue.")
    register_pickup_location_id = fields.Many2one(
        related='register_transfer_id.location_id', string='Lieu de la prise en charge')
    register_transport_names = fields.Char(
        related='register_transfer_id.register_transport_names', string='Transport fait par')
    register_carrier_id = fields.Many2one(
        related='register_transfer_id.carrier_partner_id', string='Transporteur sous contrat')

    # Embalming (art. 34)
    embalming_start = fields.Datetime(string='Thanatopraxie : début', copy=False, tracking=True)
    embalming_end = fields.Datetime(string='Thanatopraxie : fin', copy=False, tracking=True)
    embalmer_name = fields.Char(string='Thanatopracteur', copy=False, tracking=True)
    embalmer_permit_number = fields.Char(string='N° de permis du thanatopracteur', copy=False, tracking=True)
    embalmer_signature = fields.Binary(string='Signature du thanatopracteur', copy=False, attachment=True)

    # Cremation (art. 35)
    cremation_start = fields.Datetime(string='Crémation : début', copy=False, tracking=True)
    cremation_end = fields.Datetime(string='Crémation : fin', copy=False, tracking=True)
    cremation_type = fields.Selection(CREMATION_TYPES, string='Type de crémation', copy=False, tracking=True)
    cremation_tag_number = fields.Char(
        string="N° de l'étiquette des cendres", copy=False,
        help="Numéro séquentiel de l'étiquette qui accompagne les cendres.", tracking=True)
    cremation_operator_name = fields.Char(string='Crémation faite par', copy=False, tracking=True)

    # Visitations (art. 36): read from the Services tab
    register_visitation_ids = fields.Many2many(
        'ofunero.room.booking', string='Expositions', compute='_compute_register_visitations')

    # Disposition (art. 37)
    register_disposition_mode = fields.Selection(
        [('burial', 'Inhumation'), ('cremation', 'Crémation'), ('body_donation', 'Don au corps'),
         ('other', 'Autre')],
        string='Mode de disposition', compute='_compute_register_disposition')
    register_disposition_date = fields.Date(
        string='Date de la disposition', compute='_compute_register_disposition',
        help="Date de disposition de la déclaration de décès, sinon celle de la mise en terre "
             "ou disposition de l'onglet Services.")
    register_disposition_place = fields.Char(string='Lieu de disposition', compute='_compute_register_disposition')
    disposition_outside_quebec = fields.Boolean(
        string='Transféré hors du Québec', copy=False,
        help="Le corps ou les cendres quittent le Québec : le registre garde la destination et "
             "la date du transfert.", tracking=True)
    outside_destination = fields.Char(string='Destination hors Québec', copy=False, tracking=True)
    outside_transfer_date = fields.Date(string='Date du transfert hors Québec', copy=False, tracking=True)
    columbarium_id = fields.Many2one(
        'res.partner', string='Columbarium', ondelete='restrict', tracking=True, copy=False,
        domain="[('is_funeral_location', '=', True), '|', ('has_columbarium', '=', True), "
               "('funeral_location_type', '=', 'cemetery')]",
        help="Lieu où les cendres sont déposées : columbarium d'un cimetière, d'un salon, d'une "
             "église... Cochez « A un columbarium » sur la fiche du lieu pour le voir ici.")
    ashes_recipient_name = fields.Char(string='Cendres remises à', copy=False, tracking=True)
    ashes_date = fields.Date(string='Date de remise ou de dépôt des cendres', copy=False, tracking=True)

    # Subcontracting (art. 38)
    register_subcontract_ids = fields.One2many(
        'ofunero.register.subcontract', 'case_id', string='Sous-traitance',
        groups='ofunero_roles.group_advisor')

    # Fields of other modules, kept in the history of the case
    embalming = fields.Selection(tracking=True)
    cemetery_id = fields.Many2one(tracking=True)
    ashes_destination = fields.Selection(tracking=True)

    # Retention (art. 30)
    register_services_end_date = fields.Date(
        string='Fin des services', compute='_compute_register_retention',
        help="La plus tardive de ces dates : fin de la dernière opération non annulée de "
             "l'onglet Services, date de la disposition, de remise ou de dépôt des cendres, "
             "du transfert hors Québec.")
    register_keep_until = fields.Date(
        string='À conserver jusqu\'au', compute='_compute_register_retention',
        help="5 ans après la fin des services (règlement, art. 30). D'ici là, le dossier et "
             "ses données de registre ne peuvent pas être supprimés.")

    # Completeness
    register_applicable = fields.Boolean(
        string='Inscrit au registre', compute='_compute_register_missing', store=True,
        help="Tout dossier au décès dont la date du décès est inscrite.")
    register_missing = fields.Text(
        string='Manque au registre', compute='_compute_register_missing', store=True)
    register_incomplete = fields.Boolean(
        string='Registre incomplet', compute='_compute_register_missing', store=True)

    @api.depends('death_declaration_ids.sex', 'death_declaration_ids.death_time')
    def _compute_register_identity(self):
        for case in self:
            declaration = case.death_declaration_ids[:1]
            labels = dict(declaration._fields['sex']._description_selection(self.env))
            case.register_sex = labels.get(declaration.sex) or False
            case.register_death_time = declaration.death_time or False

    @api.depends('operation_ids.event_type', 'operation_ids.state', 'operation_ids.date_start',
                 'operation_ids.done_date')
    def _compute_register_transfer(self):
        for case in self:
            transfers = case.operation_ids.filtered(
                lambda b: b.event_type == 'transfer' and b.state != 'cancelled')
            transfer = transfers.sorted(lambda b: (b.date_start, b.id))[:1]
            case.register_transfer_id = transfer
            case.register_pickup_date = transfer.done_date or transfer.date_start or False

    @api.depends('operation_ids.event_type', 'operation_ids.state')
    def _compute_register_visitations(self):
        for case in self:
            case.register_visitation_ids = case.operation_ids.filtered(
                lambda b: b.event_type == 'visitation' and b.state != 'cancelled')

    @api.depends('disposition_type', 'death_declaration_ids.disposition_mode',
                 'death_declaration_ids.disposition_date', 'death_declaration_ids.disposition_place',
                 'operation_ids.event_type', 'operation_ids.state', 'operation_ids.date_start')
    def _compute_register_disposition(self):
        for case in self:
            declaration = case.death_declaration_ids[:1]
            case.register_disposition_mode = case.disposition_type or declaration.disposition_mode or False
            date = declaration.disposition_date
            if not date:
                burial = case.operation_ids.filtered(
                    lambda b: b.event_type == 'burial' and b.state != 'cancelled').sorted('date_start')[:1]
                date = burial.date_start and fields.Date.context_today(case, burial.date_start)
            case.register_disposition_date = date or False
            case.register_disposition_place = declaration.disposition_place or False

    @api.depends(
        'case_type', 'death_date', 'first_name', 'last_name', 'birth_date',
        'company_id.name', 'company_id.street', 'company_id.city', 'company_id.funeral_permit_number',
        'death_declaration_ids.sex', 'death_declaration_ids.death_time',
        'death_declaration_ids.disposition_mode', 'death_declaration_ids.disposition_date',
        'death_declaration_ids.disposition_place',
        'death_certificate_number', 'coroner_file_number',
        'operation_ids.event_type', 'operation_ids.state', 'operation_ids.date_start',
        'operation_ids.date_end', 'operation_ids.done_date', 'operation_ids.location_id',
        'operation_ids.carrier_driver_name', 'operation_ids.shift_ids.employee_id',
        'embalming', 'embalming_start', 'embalming_end', 'embalmer_name', 'embalmer_permit_number',
        'embalmer_signature',
        'disposition_type', 'cremation_start', 'cremation_end', 'cremation_type', 'cremation_tag_number',
        'cremation_operator_name',
        'disposition_outside_quebec', 'outside_destination', 'outside_transfer_date',
        'cemetery_id', 'columbarium_id', 'ashes_destination', 'ashes_recipient_name', 'ashes_date',
        'register_subcontract_ids.partner_id', 'register_subcontract_ids.permit_number',
    )
    def _compute_register_missing(self):
        for case in self:
            applicable = case.case_type != 'prearrangement' and bool(case.death_date)
            missing = case._get_register_missing() if applicable else []
            case.register_applicable = applicable
            case.register_missing = '\n'.join(missing) or False
            case.register_incomplete = bool(missing)

    def _get_register_sections(self):
        """Which sections of the register apply to this case: {section: bool}."""
        self.ensure_one()
        mode = self.register_disposition_mode
        outside = self.disposition_outside_quebec
        return {
            'embalming': self.embalming == 'yes',
            'cremation': mode == 'cremation' and not outside,
        }

    def _get_register_missing(self):
        """Labels of what the register still lacks, one per line, by section (r. 1, art. 32 to 38)."""
        self.ensure_one()
        missing = []

        def need(section, label, value):
            if not value:
                missing.append('%s : %s' % (section, label))

        # Art. 32
        company = self.company_id
        general = self.env._("Partie générale")
        need(general, self.env._("adresse du salon (société)"), company.street and company.city)
        need(general, self.env._("n° de permis du salon (société)"), company.funeral_permit_number)
        need(general, self.env._("nom du défunt"), self.first_name or self.last_name)
        need(general, self.env._("sexe (déclaration de décès)"), self.register_sex)
        need(general, self.env._("date de naissance"), self.birth_date)
        need(general, self.env._("heure du décès (déclaration de décès)"), self.register_death_time)
        need(general, self.env._("n° du constat de décès ou du dossier du coroner"),
             self.death_certificate_number or self.coroner_file_number)

        # Art. 33
        transport = self.env._("Transport")
        transfer = self.register_transfer_id
        if not transfer:
            missing.append(self.env._("Transport : transfert de prise en charge (onglet Services)"))
        else:
            need(transport, self.env._("lieu de la prise en charge"), transfer.location_id)
            need(transport, self.env._("personne qui a fait le transport"), transfer.register_transport_names)

        sections = self._get_register_sections()
        # Art. 34
        if sections['embalming']:
            embalming = self.env._("Thanatopraxie")
            need(embalming, self.env._("heure de début"), self.embalming_start)
            need(embalming, self.env._("heure de fin"), self.embalming_end)
            need(embalming, self.env._("nom du thanatopracteur"), self.embalmer_name)
            need(embalming, self.env._("n° de permis du thanatopracteur"), self.embalmer_permit_number)
            need(embalming, self.env._("signature du thanatopracteur"), self.embalmer_signature)

        # Art. 35
        if sections['cremation']:
            cremation = self.env._("Crémation")
            need(cremation, self.env._("heure de début"), self.cremation_start)
            need(cremation, self.env._("heure de fin"), self.cremation_end)
            need(cremation, self.env._("type de crémation"), self.cremation_type)
            need(cremation, self.env._("n° de l'étiquette des cendres"), self.cremation_tag_number)
            need(cremation, self.env._("personne qui a fait la crémation"), self.cremation_operator_name)

        # Art. 36
        for visitation in self.register_visitation_ids.filtered(lambda b: not b.date_end):
            missing.append(self.env._("Exposition : heure de fin de « %s »", visitation.name))

        # Art. 37
        disposition = self.env._("Disposition")
        mode = self.register_disposition_mode
        if self.disposition_outside_quebec:
            need(disposition, self.env._("destination hors Québec"), self.outside_destination)
            need(disposition, self.env._("date du transfert hors Québec"), self.outside_transfer_date)
        elif not mode:
            missing.append(self.env._("Disposition : type de disposition"))
        elif mode == 'burial':
            need(disposition, self.env._("cimetière"), self.cemetery_id)
            need(disposition, self.env._("date de l'inhumation"), self.register_disposition_date)
        elif mode == 'cremation':
            destination = self.ashes_destination
            if not destination or destination == 'undecided':
                missing.append(self.env._("Disposition : destination des cendres"))
            elif destination == 'columbarium':
                need(disposition, self.env._("columbarium des cendres"), self.columbarium_id)
            elif destination == 'buried':
                need(disposition, self.env._("cimetière où les cendres sont inhumées"), self.cemetery_id)
            else:
                need(disposition, self.env._("personne à qui les cendres sont remises"), self.ashes_recipient_name)
            need(disposition, self.env._("date de remise ou de dépôt des cendres"), self.ashes_date)
        else:
            need(disposition, self.env._("date de la disposition (déclaration de décès)"),
                 self.register_disposition_date)
            need(disposition, self.env._("lieu de la disposition (déclaration de décès)"),
                 self.register_disposition_place)

        # Art. 38
        for line in self.register_subcontract_ids:
            if not line.permit_number:
                missing.append(self.env._("Sous-traitance : n° de permis de %s", line.partner_id.display_name))
        return missing

    @api.depends('operation_ids.state', 'operation_ids.date_start', 'operation_ids.date_end',
                 'register_disposition_date', 'ashes_date', 'outside_transfer_date')
    def _compute_register_retention(self):
        """End of the services: the latest of the end of the last operation that was not
        cancelled (Services tab), the disposition date, the date the ashes were handed over
        or deposited and the date of the transfer outside Quebec. Empty when none is known:
        the services are not over yet."""
        for case in self:
            dates = [case.register_disposition_date, case.ashes_date, case.outside_transfer_date]
            for operation in case.operation_ids.filtered(lambda b: b.state != 'cancelled'):
                moment = operation.date_end or operation.date_start
                if moment:
                    dates.append(fields.Date.context_today(case, moment))
            end = max(filter(None, dates), default=False)
            case.register_services_end_date = end
            case.register_keep_until = end and end + relativedelta(years=RETENTION_YEARS)

    def _has_register_entries(self):
        """True when something was entered in the register of this case."""
        self.ensure_one()
        own = (
            'death_certificate_number', 'coroner_file_number', 'embalming_start', 'embalmer_name',
            'embalmer_signature', 'cremation_start', 'cremation_tag_number', 'outside_destination',
            'ashes_recipient_name', 'ashes_date', 'columbarium_id',
        )
        return bool(
            any(self[name] for name in own)
            or self.register_subcontract_ids
            or self.operation_ids.filtered(lambda b: b.state != 'cancelled'))

    def _check_register_retention(self, what):
        """Refuse to delete ``what`` while the register of these cases must be kept."""
        today = fields.Date.context_today(self)
        for case in self:
            if not case.register_applicable or not case._has_register_entries():
                continue
            if case.register_keep_until and case.register_keep_until <= today:
                continue
            if case.register_keep_until:
                until = self.env._("jusqu'au %s", case.register_keep_until.strftime('%d/%m/%Y'))
            else:
                until = self.env._("5 ans après la fin des services, qui n'est pas encore connue")
            raise UserError(self.env._(
                "Impossible de supprimer %(what)s du dossier %(case)s : le registre des activités "
                "funéraires doit être conservé %(until)s (règlement d'application de la Loi sur les "
                "activités funéraires, art. 30). Corrigez ou annulez plutôt ; chaque changement est "
                "gardé dans l'historique du dossier.",
                what=what, case=case.display_name, until=until))

    @api.ondelete(at_uninstall=False)
    def _unlink_except_register_retention(self):
        self._check_register_retention(self.env._("ce dossier"))

    def write(self, vals):
        if 'embalmer_signature' in vals:
            before = {case.id: bool(case.embalmer_signature) for case in self}
        result = super().write(vals)
        if 'embalmer_signature' in vals:
            for case in self:
                if before[case.id] or case.embalmer_signature:
                    case.message_post(body=self.env._("Signature du thanatopracteur ajoutée ou remplacée.")
                                      if case.embalmer_signature else
                                      self.env._("Signature du thanatopracteur retirée."))
        return result

    def _post_register_note(self, title, changes):
        """Post the changes of register data kept outside the case form in its chatter."""
        self.ensure_one()
        items = Markup('').join(Markup('<li>%s</li>') % line for line in changes)
        self.message_post(body=Markup('<p>%s</p><ul>%s</ul>') % (title, items) if changes else title)

    def action_open_register_transfer(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'ofunero.room.booking',
            'res_id': self.register_transfer_id.id,
            'view_mode': 'form',
            'target': 'current',
        }

    def action_print_register(self):
        return self.env.ref('funeral_register.action_report_funeral_register').report_action(self)

    @api.model
    def _search_register_period(self, start, end):
        """Cases of the register taken in charge between two naive UTC datetimes (end excluded)."""
        return self.search([
            ('register_applicable', '=', True),
            ('register_pickup_date', '>=', start),
            ('register_pickup_date', '<', end),
        ], order='register_pickup_date, id')
