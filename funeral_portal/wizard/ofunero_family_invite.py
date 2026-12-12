from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError


class OfuneroFamilyInvite(models.TransientModel):
    _name = 'ofunero.family.invite'
    _description = 'Inviter la famille au portail'

    case_id = fields.Many2one('ofunero.funeral.case', string='Dossier funéraire', required=True, readonly=True)
    member_ids = fields.Many2many(
        'ofunero.family.member',
        string='Proches à inviter',
        compute='_compute_member_ids',
        store=True,
        readonly=False,
        domain="[('case_id', '=', case_id), ('portal_role', '!=', 'none')]",
    )
    template_id = fields.Many2one(
        'mail.template',
        string='Modèle de courriel',
        required=True,
        default=lambda self: self.env.ref('funeral_portal.mail_template_family_invitation', raise_if_not_found=False),
        domain="[('model', '=', 'ofunero.family.member'), ('is_family_invitation', '=', True)]",
        help="Tous les modèles gardent le bouton d'accès à l'espace famille. Le salon les modifie "
             "dans Paramètres > Technique > Modèles de courriel.",
    )
    welcome_message = fields.Text(
        string='Message de bienvenue',
        required=True,
        compute='_compute_welcome_message',
        store=True,
        readonly=False,
        precompute=True,
    )

    @api.depends('case_id')
    def _compute_member_ids(self):
        # Proposed: the relatives with a role who were never invited.
        for wizard in self:
            wizard.member_ids = wizard.case_id.family_member_ids.filtered(
                lambda member: member.portal_role != 'none' and not member.invitation_date)

    @api.depends('case_id')
    def _compute_welcome_message(self):
        for wizard in self:
            wizard.welcome_message = self.env['ofunero.family.member']._get_default_welcome_message(
                wizard.case_id)

    def action_send(self):
        self.ensure_one()
        # Same right as the standard portal wizard: inviting creates accounts.
        if not self.env.user.has_group('base.group_partner_manager'):
            raise AccessError(self.env._("Seuls les gestionnaires de contacts peuvent inviter au portail."))
        if not self.member_ids:
            raise UserError(self.env._("Choisissez au moins un proche."))
        if self.member_ids.case_id != self.case_id:
            raise UserError(self.env._("Un proche choisi n'est pas de la famille de ce défunt."))
        self.member_ids._send_portal_invitation(self.welcome_message, template=self.template_id)
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'type': 'success',
                'message': self.env._("%s invitation(s) préparée(s).", len(self.member_ids)),
                'next': {'type': 'ir.actions.act_window_close'},
            },
        }
