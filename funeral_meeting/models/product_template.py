from odoo import fields, models

# What the family chose during the meeting, that brings an item to the contract.
MEETING_TRIGGERS = [
    ('disposition_burial', 'Disposition : inhumation'),
    ('disposition_cremation', 'Disposition : crémation'),
    ('embalming', 'Embaumement : oui'),
    ('exposition_body', 'Exposition avec le corps'),
    ('exposition_urn', "Exposition avec l'urne"),
    ('ceremony_religious', 'Cérémonie religieuse'),
    ('ceremony_secular', 'Cérémonie laïque'),
    ('plot_to_buy', 'Concession à acheter'),
    ('ashes_columbarium', 'Cendres au columbarium'),
    ('ashes_buried', 'Cendres inhumées'),
    ('ashes_scattered', 'Cendres dispersées'),
]


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    funeral_meeting_trigger = fields.Selection(
        MEETING_TRIGGERS, string='Ajouté au contrat quand',
        help="Choix de la rencontre avec la famille qui ajoute cet item au contrat, "
             "s'il n'y a pas déjà un item pour ce choix.")
