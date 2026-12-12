from odoo import api, fields, models


class SaleOrderTemplate(models.Model):
    _inherit = 'sale.order.template'

    is_prearrangement_offer = fields.Boolean(
        string='Offert en préarrangement',
        help="Le forfait est proposé sur la page publique des préarrangements.")
    public_description = fields.Text(
        string='Description publique', translate=True,
        help="Court texte affiché sur la page publique des préarrangements.")
    prearrangement_user_id = fields.Many2one(
        'res.users', string='Conseiller des demandes en ligne',
        help="Reçoit l'activité de suivi des demandes faites sur le site. Vide : "
             "l'administrateur.")
    prearrangement_base_price = fields.Monetary(
        string='Prix de base (avant taxes)', compute='_compute_prearrangement_base_price',
        currency_field='prearrangement_currency_id')
    prearrangement_currency_id = fields.Many2one(
        'res.currency', compute='_compute_prearrangement_base_price')
    funeral_disposition_type = fields.Selection(
        selection=lambda self: self.env['ofunero.funeral.case']._fields['disposition_type']._description_selection(self.env),
        string='Pour la disposition', compute='_compute_funeral_disposition_type', store=True, readonly=False,
        help="Le forfait n'est proposé en rencontre que pour cette disposition. Rempli d'après les items "
             "réservés à une disposition (urne, cercueil...) ; vide : proposé pour toutes.")

    @api.depends('sale_order_template_line_ids.product_id', 'sale_order_template_line_ids.product_uom_qty',
                 'sale_order_template_line_ids.is_optional', 'company_id', 'currency_id')
    def _compute_prearrangement_base_price(self):
        for template in self:
            currency = template.currency_id or template.company_id.currency_id or self.env.company.currency_id
            base_lines, __ = template._get_prearrangement_lines()
            template.prearrangement_currency_id = currency
            template.prearrangement_base_price = sum(
                line._get_prearrangement_unit_price() * line.product_uom_qty
                for line in base_lines if not line.display_type
            )

    @api.depends('sale_order_template_line_ids.product_id.funeral_disposition_type')
    def _compute_funeral_disposition_type(self):
        for template in self:
            dispositions = set(template.sale_order_template_line_ids.product_id.mapped('funeral_disposition_type'))
            dispositions.discard(False)
            # A package mixing dispositions is left to the funeral home.
            template.funeral_disposition_type = dispositions.pop() if len(dispositions) == 1 else False

    def _get_prearrangement_lines(self):
        """Split the lines of the package in (lines always included, options).

        An option is a product line under an optional section; the optional
        sections themselves are left out of both.
        """
        self.ensure_one()
        lines = self.sale_order_template_line_ids.sorted('sequence')
        options = lines.filtered(lambda line: not line.display_type and line.parent_id.is_optional)
        optional_sections = lines.filtered(lambda line: line.display_type and line.is_optional)
        return lines - options - optional_sections, options


class SaleOrderTemplateLine(models.Model):
    _inherit = 'sale.order.template.line'

    funeral_item_type = fields.Selection(related='product_id.product_tmpl_id.funeral_item_type')

    def _get_prearrangement_unit_price(self):
        """Public price before taxes, shown on the website (list price)."""
        self.ensure_one()
        if self.product_id:
            return self.product_id.lst_price
        return self.price_unit
