from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    """The demo images were only for the demo reception screen: any other
    reception screen stayed empty. A choice made since then is kept."""
    env = api.Environment(cr, SUPERUSER_ID, {'active_test': False})
    screen = env.ref('funeral_website_demo.screen_reception', raise_if_not_found=False)
    for name in ('screen_image_prearrangement', 'screen_image_obituaries'):
        image = env.ref('funeral_website_demo.' + name, raise_if_not_found=False)
        if image and screen and image.screen_ids == screen:
            image.screen_ids = False
