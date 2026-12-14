from odoo import api, fields, models

OPERATIONS = [
    ('transport', 'Transport'),
    ('embalming', 'Thanatopraxie'),
    ('cremation', 'Crémation'),
    ('visitation', 'Exposition'),
    ('disposition', 'Inhumation ou disposition'),
    ('other', 'Autre'),
]
TRACKED = ('operation', 'direction', 'partner_id', 'permit_number', 'notes')


class OfuneroRegisterSubcontract(models.Model):
    """An operation done through or for another funeral services business (r. 1, art. 38).

    Its changes are posted in the chatter of the case, and it cannot be deleted while the
    register of the case must be kept (art. 30)."""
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

    def _get_register_summary(self):
        self.ensure_one()
        labels = dict(self._fields['operation']._description_selection(self.env))
        return '%s : %s (permis %s)' % (labels.get(self.operation, ''), self.partner_id.display_name,
                                         self.permit_number or '—')

    @api.model_create_multi
    def create(self, vals_list):
        lines = super().create(vals_list)
        for line in lines:
            line.case_id._post_register_note(self.env._("Sous-traitance ajoutée :"), [line._get_register_summary()])
        return lines

    def write(self, vals):
        tracked = set(vals) & set(TRACKED)
        before = {line.id: line._get_register_summary() for line in self} if tracked else {}
        result = super().write(vals)
        for line in self if tracked else ():
            after = line._get_register_summary()
            if after != before[line.id]:
                line.case_id._post_register_note(
                    self.env._("Sous-traitance modifiée :"), ['%s → %s' % (before[line.id], after)])
        return result

    @api.ondelete(at_uninstall=False)
    def _unlink_except_register_retention(self):
        for line in self:
            line.case_id._check_register_retention(
                self.env._("la sous-traitance « %s »", line.partner_id.display_name))

    def unlink(self):
        for line in self:
            line.case_id._post_register_note(self.env._("Sous-traitance supprimée :"), [line._get_register_summary()])
        return super().unlink()
