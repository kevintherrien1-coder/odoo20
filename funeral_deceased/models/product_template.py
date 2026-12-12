from odoo import fields, models


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    funeral_disposition_type = fields.Selection(
        selection=lambda self: self.env['ofunero.funeral.case']._fields['disposition_type']._description_selection(self.env),
        string='Seulement pour la disposition',
        help="Un contrat qui contient cet item avertit quand la disposition du dossier est autre "
             "(par exemple une crémation dans un dossier d'inhumation).")
