from odoo import models


class ResPartner(models.Model):
    _inherit = 'res.partner'

    def action_open_family_invite(self):
        self.ensure_one()
        action = self.env['ir.actions.actions']._for_xml_id('funeral_portal.ofunero_family_invite_action')
        action['context'] = {'default_deceased_id': self.id}
        return action
