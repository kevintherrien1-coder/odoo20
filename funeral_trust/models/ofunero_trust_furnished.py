from odoo import fields, models


class OfuneroTrustFurnished(models.Model):
    """Good or service of a pre-arrangement furnished before the death (art. 16 and 37)."""
    _name = 'ofunero.trust.furnished'
    _description = 'Bien ou service fourni avant le décès'
    _order = 'date desc, id desc'

    name = fields.Char(string='Description', required=True)
    account_id = fields.Many2one(
        'ofunero.trust.account', string='Contrat', required=True, ondelete='cascade', index=True)
    currency_id = fields.Many2one(related='account_id.currency_id')
    price = fields.Monetary(string='Prix au contrat', required=True)
    date = fields.Date(string='Fourni le', required=True)
    delivery_mode = fields.Selection(
        [('possession', "Remis à l'acheteur (accusé de réception signé)"),
         ('reserved', "Identifié et réservé pour l'acheteur (avis)"),
         ('service', 'Service rendu (avis)')],
        string='Mode', required=True,
        help="Bien remis : l'acheteur signe un accusé de réception. Bien réservé ou service : le "
             "vendeur expédie un avis à l'acheteur (art. 37).")
    location = fields.Char(
        string='Identification et endroit',
        help="Bien réservé : la façon dont il est identifié et l'endroit où il est disponible.")
    movement_id = fields.Many2one('ofunero.trust.movement', string='Retrait', readonly=True)
    attachment_ids = fields.Many2many('ir.attachment', string='Accusé ou preuve de réception de l’avis')
