from odoo import fields, models


class ResCompany(models.Model):
    _inherit = 'res.company'

    # What the screens show when nobody is in the room; edited with the
    # wizard ofunero.screen.welcome.
    screen_welcome_logo = fields.Boolean(string="Logo sur l'écran d'accueil")
    screen_welcome_image = fields.Image(
        string="Image de l'écran d'accueil", max_width=1920, max_height=1920)
    screen_welcome_message = fields.Char(string="Message de l'écran d'accueil")
