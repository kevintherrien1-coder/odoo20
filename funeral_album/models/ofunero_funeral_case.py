from odoo import api, fields, models


class OfuneroFuneralCase(models.Model):
    _inherit = 'ofunero.funeral.case'

    album_photo_ids = fields.One2many('ofunero.album.photo', 'case_id', string='Album photo')
    album_photo_count = fields.Integer(string='Nombre de photos', compute='_compute_album_photo_count')

    @api.depends('album_photo_ids')
    def _compute_album_photo_count(self):
        counts = dict(self.env['ofunero.album.photo']._read_group(
            [('case_id', 'in', self.ids)], ['case_id'], ['__count']))
        for case in self:
            case.album_photo_count = counts.get(case, 0)

    def action_open_album(self):
        self.ensure_one()
        action = self.env['ir.actions.actions']._for_xml_id('funeral_album.ofunero_album_photo_action')
        action['domain'] = [('case_id', '=', self.id)]
        # The photo editor keeps the original of an edited photo.
        action['context'] = {'default_case_id': self.id, 'funeral_album_keep_original': True}
        return action

    def action_open_slideshow(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_url',
            'url': '/ofunero/album/%d/diaporama' % self.id,
            'target': 'new',
        }
