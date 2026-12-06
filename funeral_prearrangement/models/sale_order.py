from datetime import timedelta

from odoo import api, fields, models

# Minimum share of every sum collected under a pre-arrangement contract that goes
# in trust: the seller may keep at most 10 % (Loi sur les arrangements de services
# funéraires et de sépulture, art. 21).
TRUST_RATE = 0.90
# Days to cancel without penalty a contract concluded outside the establishment.
OFF_PREMISES_CANCELLATION_DAYS = 30


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    is_prearrangement = fields.Boolean(
        string="Contrat d'arrangements préalables",
        help="Contrat signé avant le décès : fidéicommis et droit d'annulation s'appliquent.")
    concluded_off_premises = fields.Boolean(
        string="Conclu hors de l'établissement",
        help="Contrat conclu ailleurs qu'à l'établissement (en ligne, à domicile) : annulation "
             "sans pénalité dans les 30 jours suivant la réception de la copie du contrat.")
    signature_place = fields.Char(string='Lieu de signature')
    prearrangement_beneficiary_id = fields.Many2one(
        related='case_id.partner_id', string='Bénéficiaire')
    amount_services_total = fields.Monetary(
        string='Total des services', compute='_compute_funeral_totals',
        help="Taxes incluses. Un produit sans type d'item est compté comme un service.")
    amount_goods_total = fields.Monetary(
        string='Total des biens', compute='_compute_funeral_totals', help="Taxes incluses.")
    amount_disbursements_total = fields.Monetary(
        string='Total des débours de tiers', compute='_compute_funeral_totals')
    amount_trust = fields.Monetary(
        string='À déposer en fidéicommis', compute='_compute_funeral_totals',
        help="Au moins 90 % de toute somme perçue en vertu du contrat (biens, services et débours, "
             "taxes incluses), à déposer dans les 45 jours de chaque perception (art. 21). "
             "Montant indiqué pour un contrat payé en entier.")
    cancellation_free_until = fields.Date(
        string='Annulation sans pénalité jusqu’au', compute='_compute_cancellation_free_until')

    @api.depends('order_line.price_total', 'order_line.funeral_item_type', 'order_line.display_type')
    def _compute_funeral_totals(self):
        for order in self:
            totals = {'service': 0.0, 'good': 0.0, 'disbursement': 0.0}
            for line in order._get_priced_lines():
                totals[line.funeral_item_type or 'service'] += line.price_total
            order.amount_services_total = totals['service']
            order.amount_goods_total = totals['good']
            order.amount_disbursements_total = totals['disbursement']
            order.amount_trust = order.currency_id.round(
                sum(totals.values()) * order._get_trust_rate()) if order.currency_id else 0.0

    def _get_trust_rate(self):
        """Share of the sums collected that must be deposited in trust (hook)."""
        return TRUST_RATE

    @api.depends('is_prearrangement', 'concluded_off_premises', 'signed_on', 'date_order')
    def _compute_cancellation_free_until(self):
        for order in self:
            if order.is_prearrangement and order.concluded_off_premises:
                start = order.signed_on or order.date_order or fields.Datetime.now()
                order.cancellation_free_until = start.date() + timedelta(days=OFF_PREMISES_CANCELLATION_DAYS)
            else:
                order.cancellation_free_until = False

    @api.onchange('case_id')
    def _onchange_case_id_prearrangement(self):
        if self.case_id.case_type == 'prearrangement':
            self.is_prearrangement = True

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if 'is_prearrangement' not in vals and vals.get('case_id'):
                case = self.env['ofunero.funeral.case'].browse(vals['case_id'])
                vals['is_prearrangement'] = case.case_type == 'prearrangement'
        return super().create(vals_list)
