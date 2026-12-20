from odoo import fields, models
from odoo.exceptions import UserError

from odoo.addons.funeral_screen.models.ofunero_screen import PAIRING_LIFETIME


class OfuneroScreenPair(models.TransientModel):
    _name = 'ofunero.screen.pair'
    _description = "Ajout d'un écran"

    code = fields.Char(string="Code affiché à l'écran", required=True)
    name = fields.Char(string="Nom de l'écran", required=True)
    screen_type = fields.Selection(
        lambda self: self.env['ofunero.screen']._fields['screen_type']._description_selection(self.env),
        string='Type', required=True, default='room')
    room_id = fields.Many2one('ofunero.room', string='Salle')
    url = fields.Char(string='Adresse libre')

    def action_pair(self):
        self.ensure_one()
        Screen = self.env['ofunero.screen']
        Screen.check_access('write')
        # sudo: the code is a secret of the waiting device, searched for the
        # person who reads it on the screen.
        screen = Screen.sudo().search([
            ('state', '=', 'pending'),
            ('pairing_code', '=', ''.join(self.code.split())),
            ('pairing_date', '>=', fields.Datetime.now() - PAIRING_LIFETIME),
        ], limit=1)
        if not screen:
            raise UserError(self.env._("Aucun écran n'affiche ce code. Vérifiez le code à l'écran."))
        Screen.browse(screen.id).write({
            'name': self.name,
            'screen_type': self.screen_type,
            'room_id': self.room_id.id,
            'url': self.url,
            'state': 'paired',
        })
        screen.pairing_code = False
        return {'type': 'ir.actions.client', 'tag': 'soft_reload'}
