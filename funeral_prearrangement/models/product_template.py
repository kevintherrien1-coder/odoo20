from odoo import fields, models

FUNERAL_ITEM_TYPES = [
    ('service', 'Service'),
    ('good', 'Bien'),
    ('disbursement', 'Débours de tiers'),
]


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    funeral_item_type = fields.Selection(
        selection=FUNERAL_ITEM_TYPES,
        string="Type d'item funéraire",
        help="Totaux séparés des biens et des services exigés au contrat. Débours de tiers : "
             "somme payée à un tiers pour le client (cimetière, certificats), sans taxes de la "
             "maison. Toutes les sommes perçues en préarrangement, débours compris, vont en "
             "fidéicommis (art. 21).",
    )
