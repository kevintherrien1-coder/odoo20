from odoo import api, fields, models

COMPANY_FIELDS = ('screen_welcome_logo', 'screen_welcome_image', 'screen_welcome_message')


class OfuneroScreenWelcome(models.TransientModel):
    _name = 'ofunero.screen.welcome'
    _description = "Écran d'accueil du salon"

    screen_welcome_logo = fields.Boolean(string='Montrer le logo du salon')
    screen_welcome_image = fields.Image(string='Image de fond', max_width=1920, max_height=1920)
    screen_welcome_message = fields.Char(string='Message')

    @api.model
    def default_get(self, fields):
        values = super().default_get(fields)
        values.update({name: self.env.company[name] for name in COMPANY_FIELDS if name in fields})
        return values

    def action_save(self):
        self.ensure_one()
        # sudo: whoever configures the screens may not edit the company; only
        # these fields are written.
        self.env.company.sudo().write({name: self[name] for name in COMPANY_FIELDS})
        return {'type': 'ir.actions.act_window_close'}
