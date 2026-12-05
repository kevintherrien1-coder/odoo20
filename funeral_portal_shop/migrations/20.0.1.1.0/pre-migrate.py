from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    # The flowers left the home screen of the family space for their own page.
    env = api.Environment(cr, SUPERUSER_ID, {})
    view = env.ref('funeral_portal_shop.portal_family_space', raise_if_not_found=False)
    if view:
        view.unlink()
