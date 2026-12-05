from odoo import fields, models
from odoo.exceptions import UserError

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

    def write(self, vals):
        if any(name in vals for name in APPROVED_FIELDS) and 'obituary_approval_state' not in vals:
            # The family approved another text: they are asked again.
            self.filtered(lambda case: case.obituary_approval_state != 'none').write({
                'obituary_approval_state': 'none',
            })
        return super().write(vals)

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
