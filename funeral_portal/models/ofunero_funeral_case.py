import secrets

from odoo import api, fields, models
from odoo.exceptions import UserError

# A key long enough that the address of the request page cannot be guessed.
ACCESS_REQUEST_TOKEN_BYTES = 32

# A change to these fields needs a new approval from the family.
APPROVED_FIELDS = ('obituary_html', 'heading_label')


class OfuneroFuneralCase(models.Model):
    _inherit = 'ofunero.funeral.case'

    obituary_approval_state = fields.Selection(
        selection=[
            ('none', 'Non demandée'),
            ('requested', 'En attente de la famille'),
            ('approved', 'Approuvé par la famille'),
            ('changes', 'Changements demandés'),
        ],
        string="Approbation de l'avis",
        default='none',
        required=True,
        copy=False,
        tracking=True,
    )
    obituary_approval_date = fields.Datetime(string='Réponse de la famille le', readonly=True, copy=False)
    obituary_approved_by_id = fields.Many2one(
        'res.partner', string='Réponse de', readonly=True, copy=False, ondelete='set null')
    obituary_approval_note = fields.Text(string='Changements demandés', readonly=True, copy=False)
    access_request_token = fields.Char(
        string="Clé de la demande d'accès", copy=False, readonly=True, groups='base.group_user')
    access_request_url = fields.Char(
        string="Adresse de la demande d'accès", compute='_compute_access_request_url',
        groups='base.group_user',
        help="Page où un proche demande à la famille de l'inviter pour ajouter ses photos. "
             "L'écran de la salle la montre en code QR.")
    access_request_ids = fields.One2many(
        'ofunero.family.access.request', 'case_id', string="Demandes d'accès", groups='base.group_user')
    access_request_pending_count = fields.Integer(
        string='Demandes en attente', compute='_compute_access_request_pending_count', groups='base.group_user')

    _unique_access_request_token = models.Constraint(
        'UNIQUE (access_request_token)', "Cette clé de demande d'accès est déjà utilisée.")

    @api.depends('access_request_token')
    def _compute_access_request_url(self):
        for case in self:
            case.access_request_url = case.access_request_token and (
                case.get_base_url() + case._get_access_request_path())

    @api.depends('access_request_ids.state')
    def _compute_access_request_pending_count(self):
        for case in self:
            case.access_request_pending_count = len(
                case.access_request_ids.filtered(lambda access: access.state == 'pending'))

    def write(self, vals):
        if any(name in vals for name in APPROVED_FIELDS) and 'obituary_approval_state' not in vals:
            # The family approved another text: they are asked again.
            self.filtered(lambda case: case.obituary_approval_state != 'none').write({
                'obituary_approval_state': 'none',
            })
        return super().write(vals)

    def _get_access_request_path(self):
        """Path of the public page where a relative asks to join the family space."""
        self.ensure_one()
        return '/defunt/%d/demande-acces/%s' % (self.id, self.sudo()._ensure_access_request_token())

    def _ensure_access_request_token(self):
        self.ensure_one()
        if not self.access_request_token:
            self.access_request_token = secrets.token_urlsafe(ACCESS_REQUEST_TOKEN_BYTES)
        return self.access_request_token

    def _can_receive_access_requests(self):
        """Relatives ask once the person died, published obituary or not
        (choice of Kevin): the page only shows the name, which the screen of
        the room already shows."""
        self.ensure_one()
        return bool(self.is_deceased)

    def action_renew_access_request_token(self):
        """Give the request page a new address; the previous one stops working."""
        self.ensure_one()
        self.access_request_token = secrets.token_urlsafe(ACCESS_REQUEST_TOKEN_BYTES)

    def _get_family_managers(self):
        """Return the family members who manage the family space and can sign in."""
        self.ensure_one()
        return self.family_member_ids.filtered(
            lambda member: member.portal_role == 'manager' and member.partner_id.user_ids)

    def action_request_obituary_approval(self):
        """Ask the family managers to approve the obituary on the family space."""
        self.ensure_one()
        if not self.has_obituary:
            raise UserError(self.env._("Écrivez d'abord le texte de l'avis."))
        managers = self._get_family_managers()
        if not managers:
            raise UserError(self.env._(
                "Aucun responsable de la famille n'a accès au portail. Invitez-en un d'abord "
                "(onglet « Famille et répondant », accès « Responsable »)."))
        self.write({
            'obituary_approval_state': 'requested',
            'obituary_approval_date': False,
            'obituary_approved_by_id': False,
            'obituary_approval_note': False,
        })
        template = self.env.ref('funeral_portal.mail_template_obituary_approval')
        for manager in managers:
            template.send_mail(manager.id)
        self.message_post(body=self.env._(
            "Approbation de l'avis demandée à : %s.", ', '.join(managers.mapped('display_name'))))
        return True

    def action_open_family_portal(self):
        """Open the family space as the family sees it (read-only preview)."""
        self.ensure_one()
        return {
            'type': 'ir.actions.act_url',
            'url': '/my/defunt/%d' % self.id,
            'target': 'new',
        }

    def action_open_family_invite(self):
        self.ensure_one()
        action = self.env['ir.actions.actions']._for_xml_id('funeral_portal.ofunero_family_invite_action')
        action['context'] = {'default_case_id': self.id}
        return action
