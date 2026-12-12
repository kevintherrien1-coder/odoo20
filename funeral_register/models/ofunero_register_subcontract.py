from odoo import fields, models

OPERATIONS = [
    ('transport', 'Transport'),
    ('embalming', 'Thanatopraxie'),
    ('cremation', 'Crémation'),
    ('visitation', 'Exposition'),
    ('disposition', 'Inhumation ou disposition'),
    ('other', 'Autre'),
]


class OfuneroRegisterSubcontract(models.Model):
    """An operation done through or for another funeral services business (r. 1, art. 38)."""
    _name = 'ofunero.register.subcontract'
    _description = 'Sous-traitance inscrite au registre'
    _order = 'case_id, id'

    case_id = fields.Many2one(
        'ofunero.funeral.case', string='Dossier funéraire', required=True, ondelete='cascade', index=True)
    operation = fields.Selection(OPERATIONS, string='Opération', required=True)
    direction = fields.Selection(
        [('through', "Faite par l'entremise de cette entreprise"),
         ('for', 'Faite pour cette entreprise')],
        string='Sens', required=True, default='through')
    partner_id = fields.Many2one(
        'res.partner', string='Entreprise', required=True, ondelete='restrict',
        domain=[('is_company', '=', True)])
    permit_number = fields.Char(
        related='partner_id.funeral_permit_number', readonly=False, string='N° de permis')
    notes = fields.Char(string='Précisions')
