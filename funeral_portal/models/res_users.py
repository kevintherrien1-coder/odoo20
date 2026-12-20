from odoo import models


class ResUsers(models.Model):
    _inherit = 'res.users'

    def _is_relative(self):
        """Whether this portal account belongs to a relative of a family space."""
        self.ensure_one()
        Member = self.env['ofunero.family.member']
        # sudo: a count limited to the memberships of the user's own contact.
        return self.share and bool(Member.sudo().search_count(Member._get_portal_domain(self.partner_id), limit=1))

    def write(self, vals):
        # A relative choosing their first password, from the invitation, is not
        # a change to warn them about.
        if ('password' in vals and not {'login', 'email'} & set(vals)
                and all(not user.sudo().login_date and user._is_relative() for user in self)):
            self = self.with_context(funeral_first_password=True)
        return super().write(vals)

    def _notify_security_setting_update(self, subject, content, mail_values=None, **kwargs):
        if self.env.context.get('funeral_first_password'):
            return
        return super()._notify_security_setting_update(subject, content, mail_values=mail_values, **kwargs)
