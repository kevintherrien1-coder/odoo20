from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError


class OfuneroFamilyInvite(models.TransientModel):
    _name = 'ofunero.family.invite'
    _description = 'Inviter la famille au portail'

    deceased_id = fields.Many2one('res.partner', string='Défunt', required=True, readonly=True)
    member_ids = fields.Many2many(
        'ofunero.family.member',
        string='Proches à inviter',
        compute='_compute_member_ids',
        store=True,
        readonly=False,
        domain="[('deceased_id', '=', deceased_id), ('portal_role', '!=', 'none')]",
    )
    welcome_message = fields.Text(
        string='Message de bienvenue',
        required=True,
        compute='_compute_welcome_message',
        store=True,
        readonly=False,
        precompute=True,
    )

    @api.depends('deceased_id')
    def _compute_member_ids(self):
        # Proposed: the relatives with a role who were never invited.
        for wizard in self:
            wizard.member_ids = wizard.deceased_id.family_member_ids.filtered(
                lambda member: member.portal_role != 'none' and not member.invitation_date)

    @api.depends('deceased_id')
    def _compute_welcome_message(self):
        for wizard in self:
            wizard.welcome_message = self.env['ofunero.family.member']._get_default_welcome_message(
                wizard.deceased_id)

    def action_send(self):
        self.ensure_one()
        # Same right as the standard portal wizard: inviting creates accounts.
        if not self.env.user.has_group('base.group_partner_manager'):
            raise AccessError(self.env._("Seuls les gestionnaires de contacts peuvent inviter au portail."))
        if not self.member_ids:
            raise UserError(self.env._("Choisissez au moins un proche."))
        if self.member_ids.deceased_id != self.deceased_id:
            raise UserError(self.env._("Un proche choisi n'est pas de la famille de ce défunt."))
        self.member_ids._send_portal_invitation(self.welcome_message)
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'type': 'success',
                'message': self.env._("%s invitation(s) préparée(s).", len(self.member_ids)),
                'next': {'type': 'ir.actions.act_window_close'},
            },
        }
