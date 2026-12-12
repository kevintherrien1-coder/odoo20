from odoo import fields, models


class ResPartner(models.Model):
    _inherit = 'res.partner'

    funeral_permit_number = fields.Char(
        string="N° de permis (services funéraires)",
        help="Numéro du permis d'entreprise de services funéraires délivré par le ministère de la "
             "Santé (Loi sur les activités funéraires). Inscrit au registre pour le salon et pour "
             "les entreprises en sous-traitance.")
