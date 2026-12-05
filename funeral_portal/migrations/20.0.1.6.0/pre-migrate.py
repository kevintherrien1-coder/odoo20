from odoo import SUPERUSER_ID, api

# Views of the former family space: their xpaths no longer find their place in
# the new home screen and would stop the update before they are cleaned up.
OBSOLETE_VIEWS = (
    'funeral_portal.portal_family_space_steps',
    'funeral_portal.portal_family_space_declaration',
    'funeral_portal.portal_breadcrumbs_steps',
    'funeral_portal.portal_breadcrumbs_declaration',
)


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    for xmlid in OBSOLETE_VIEWS:
        view = env.ref(xmlid, raise_if_not_found=False)
        if view:
            view.unlink()
