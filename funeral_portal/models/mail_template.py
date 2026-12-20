from odoo import api, fields, models
from odoo.exceptions import AccessError, ValidationError


class MailTemplate(models.Model):
    _inherit = 'mail.template'

    is_family_invitation = fields.Boolean(
        string="Invitation à l'espace famille",
        help="Proposé dans « Inviter la famille ». Le modèle ne contient que le message : "
             "« Bonjour », le bouton d'accès et la signature sont ajoutés pour chaque proche.")

    @api.constrains('is_family_invitation', 'model')
    def _check_family_invitation_model(self):
        for template in self:
            if template.is_family_invitation and template.model != 'ofunero.family.member':
                raise ValidationError(self.env._(
                    "Une invitation à l'espace famille doit être un modèle sur les proches."))

    # An invitation is rendered as the superuser (it holds the signup link):
    # only template editors choose which templates may be sent that way.

    def _check_family_invitation_right(self, vals):
        if vals.get('is_family_invitation') and not self.env.su and not (
                self.env.user.has_group('mail.group_mail_template_editor')):
            raise AccessError(self.env._(
                "Seuls les éditeurs de modèles peuvent faire d'un modèle une invitation à l'espace famille."))

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            self._check_family_invitation_right(vals)
        return super().create(vals_list)

    def write(self, vals):
        self._check_family_invitation_right(vals)
        return super().write(vals)

    def send_mail(self, res_id, *args, **kwargs):
        # The invitation already welcomed a relative: no second welcome email
        # when they choose their password.
        welcome = self.env.ref('auth_signup.mail_template_user_signup_account_created', raise_if_not_found=False)
        if welcome and self.sudo() == welcome.sudo():
            if self.env['res.users'].sudo().browse(res_id)._is_relative():
                return False
        return super().send_mail(res_id, *args, **kwargs)
