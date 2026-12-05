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
        help="Service ou bien : compté dans le montant à déposer en fidéicommis d'un "
             "préarrangement. Débours de tiers : somme payée à un tiers pour le client "
             "(cimetière, certificats), sans taxes de la maison et hors fidéicommis.",
    )
