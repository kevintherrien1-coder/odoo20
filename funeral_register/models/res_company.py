from odoo import fields, models


class ResCompany(models.Model):
    _inherit = 'res.company'

    funeral_permit_number = fields.Char(
        related='partner_id.funeral_permit_number', readonly=False,
        string="N° de permis d'entreprise de services funéraires")
