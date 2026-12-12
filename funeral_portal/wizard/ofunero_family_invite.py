from odoo import Command, api, fields, models
from odoo.exceptions import AccessError, UserError


class OfuneroFamilyInvite(models.TransientModel):
    _name = 'ofunero.family.invite'
    _description = 'Inviter la famille au portail'

    case_id = fields.Many2one('ofunero.funeral.case', string='Dossier funéraire', required=True, readonly=True)
    line_ids = fields.One2many(
        'ofunero.family.invite.line', 'wizard_id', string='Proches',
        compute='_compute_line_ids', store=True, readonly=False, precompute=True)
    member_ids = fields.Many2many(
        'ofunero.family.member', string='Proches à inviter',
        compute='_compute_member_ids', inverse='_inverse_member_ids')
    excluded_note = fields.Char(compute='_compute_line_ids', store=True, precompute=True)
    template_id = fields.Many2one(
        'mail.template',
        string='Modèle de courriel',
        required=True,
        default=lambda self: self.env.ref('funeral_portal.mail_template_family_invitation', raise_if_not_found=False),
        domain="[('model', '=', 'ofunero.family.member'), ('is_family_invitation', '=', True)]",
        help="Tous les modèles gardent le bouton d'accès à l'espace famille. Le salon les modifie "
             "dans Paramètres > Technique > Modèles de courriel.",
    )
    subject = fields.Char(
        string='Objet', compute='_compute_message', store=True, readonly=False, precompute=True)
    body = fields.Html(
        string='Message',
        compute='_compute_message',
        store=True,
        readonly=False,
        precompute=True,
        sanitize_style=True,
        help="Texte du modèle, déjà rempli pour ce dossier : corrigez-le au besoin. « Bonjour », "
             "le bouton d'accès et la signature sont ajoutés pour chaque proche.",
    )
    preview_html = fields.Html(
        string='Aperçu', compute='_compute_preview_html', sanitize=False,
        help="Le courriel tel que le premier proche choisi le recevra (le lien n'est pas montré).")

    @api.depends('case_id')
    def _compute_line_ids(self):
        # Every relative with a role, so that someone already invited can get
        # another email (e.g. the meeting confirmation); never invited ones
        # are checked.
        for wizard in self:
            members = wizard.case_id.family_member_ids
            with_role = members.filtered(lambda member: member.portal_role != 'none')
            wizard.line_ids = [Command.clear()] + [
                Command.create({
                    'member_id': member.id,
                    'selected': not (member.invitation_date or member._get_invitation_error()),
                })
                for member in with_role
            ]
            without_role = members - with_role
            wizard.excluded_note = without_role and self.env._(
                "Sans rôle dans le portail, donc pas dans la liste : %s. "
                "Donnez-leur un rôle dans l'onglet Famille pour les inviter.",
                ', '.join(without_role.mapped('display_name'))) or False

    @api.depends('line_ids.selected')
    def _compute_member_ids(self):
        for wizard in self:
            wizard.member_ids = wizard.line_ids.filtered('selected').member_id

    def _inverse_member_ids(self):
        for wizard in self:
            for line in wizard.line_ids:
                line.selected = line.member_id in wizard.member_ids

    def _get_message_member(self):
        """The relative the template is rendered on: the text is the same for all."""
        self.ensure_one()
        return self.member_ids[:1] or self.case_id.family_member_ids[:1]

    @api.depends('case_id', 'template_id')
    def _compute_message(self):
        # Choosing another template starts again from its text.
        for wizard in self:
            member = wizard.case_id.family_member_ids[:1]
            if not (member and wizard.template_id):
                wizard.subject = wizard.body = False
                continue
            wizard.subject, wizard.body = member._render_invitation_message(wizard.template_id)

    @api.depends('body', 'line_ids.selected', 'case_id')
    def _compute_preview_html(self):
        for wizard in self:
            member = wizard._get_message_member()
            if not member:
                wizard.preview_html = False
                continue
            # sudo: whether the relative already used their account, as when sending.
            user = member.sudo().partner_id.user_ids[:1]
            is_activation = not (user and (user.login_date or user._is_internal()))
            wizard.preview_html = member._render_invitation_layout(wizard.body or '', '#', is_activation)

    def action_send(self):
        self.ensure_one()
        # Same right as the standard portal wizard: inviting creates accounts.
        if not self.env.user.has_group('base.group_partner_manager'):
            raise AccessError(self.env._("Seuls les gestionnaires de contacts peuvent inviter au portail."))
        if not self.member_ids:
            raise UserError(self.env._("Choisissez au moins un proche."))
        if blocked := self.line_ids.filtered(lambda line: line.selected and line.blocker):
            raise UserError(blocked[0].blocker)
        if self.member_ids.case_id != self.case_id:
            raise UserError(self.env._("Un proche choisi n'est pas de la famille de ce défunt."))
        self.member_ids._send_portal_invitation(
            template=self.template_id, subject=self.subject, body=self.body or '')
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'type': 'success',
                'message': self.env._("%s invitation(s) préparée(s).", len(self.member_ids)),
                'next': {'type': 'ir.actions.act_window_close'},
            },
        }


class OfuneroFamilyInviteLine(models.TransientModel):
    _name = 'ofunero.family.invite.line'
    _description = 'Proche à inviter'

    wizard_id = fields.Many2one('ofunero.family.invite', required=True, ondelete='cascade')
    member_id = fields.Many2one('ofunero.family.member', string='Proche', required=True, readonly=True)
    selected = fields.Boolean(string='Envoyer')
    relation = fields.Selection(related='member_id.relation')
    email = fields.Char(related='member_id.email')
    portal_role = fields.Selection(related='member_id.portal_role')
    portal_account_state = fields.Selection(related='member_id.portal_account_state')
    invitation_date = fields.Datetime(related='member_id.invitation_date')
    blocker = fields.Char(string='À corriger', compute='_compute_blocker')

    @api.depends('member_id')
    def _compute_blocker(self):
        for line in self:
            line.blocker = line.member_id._get_invitation_error() or False
