from odoo import api, fields, models


class ResPartner(models.Model):
    _inherit = 'res.partner'

    album_photo_ids = fields.One2many('ofunero.album.photo', 'deceased_id', string='Album photo')
    album_photo_count = fields.Integer(string='Nombre de photos', compute='_compute_album_photo_count')

    @api.depends('album_photo_ids')
    def _compute_album_photo_count(self):
        counts = dict(self.env['ofunero.album.photo']._read_group(
            [('deceased_id', 'in', self.ids)], ['deceased_id'], ['__count']))
        for partner in self:
            partner.album_photo_count = counts.get(partner, 0)

    def action_open_album(self):
        self.ensure_one()
        action = self.env['ir.actions.actions']._for_xml_id('funeral_album.ofunero_album_photo_action')
        action['domain'] = [('deceased_id', '=', self.id)]
        action['context'] = {'default_deceased_id': self.id}
        return action

    def action_open_slideshow(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_url',
            'url': '/ofunero/album/%d/diaporama' % self.id,
            'target': 'new',
        }
