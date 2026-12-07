from odoo.http import request

from odoo.addons.website.controllers import main


class Website(main.Website):

    def _login_redirect(self, uid, redirect=None):
        # A relative signing in lands on their family space, or on the choice
        # of the deceased when they have several, instead of the portal home.
        if not redirect:
            user = request.env['res.users'].sudo().browse(uid)
            Member = request.env['ofunero.family.member']
            # sudo: a count limited to the memberships of the user's own contact.
            if not user._is_internal() and Member.sudo().search_count(
                    Member._get_portal_domain(user.partner_id), limit=1):
                redirect = '/my/defunts'
        return super()._login_redirect(uid, redirect=redirect)
