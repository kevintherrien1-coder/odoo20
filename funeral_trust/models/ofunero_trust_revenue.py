import calendar
from datetime import date as Date

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools import float_is_zero, float_round


class OfuneroTrustRevenue(models.Model):
    """Yearly part of the revenue retained in trust (art. 27 to 30).

    Between March 15 and 31, the depositary retains a part of the revenue equal
    to the increase of the consumer price index applied to the average annual
    balance of the previous year. That part increases proportionally every sum
    held for a buyer (art. 29); the rest of the revenue belongs to the seller.
    """
    _name = 'ofunero.trust.revenue'
    _description = 'Revenus retenus en fidéicommis (IPC)'
    _inherit = ['mail.thread']
    _order = 'year desc, id desc'

    name = fields.Char(compute='_compute_name', store=True)
    depositary_id = fields.Many2one(
        'ofunero.trust.depositary', string='Dépositaire', required=True, ondelete='restrict')
    company_id = fields.Many2one(related='depositary_id.company_id', store=True)
    currency_id = fields.Many2one(related='depositary_id.currency_id')
    year = fields.Integer(
        string='Année', required=True, default=lambda self: fields.Date.context_today(self).year - 1,
        help="Année terminée le 31 décembre précédent le calcul.")
    cpi_previous = fields.Float(
        string="IPC de l'année précédente", digits=(12, 3),
        help="Moyenne annuelle des indices mensuels des prix à la consommation au Canada "
             "(Statistique Canada) de l'année avant celle visée (art. 28).")
    cpi_current = fields.Float(string="IPC de l'année", digits=(12, 3))
    rate = fields.Float(
        compute='_compute_rate', store=True, string='Hausse de l’IPC (%)', digits=(12, 3),
        help="Arrondie à trois décimales (art. 28).")
    average_balance = fields.Monetary(
        string='Solde annuel moyen',
        help="Moyenne des soldes mensuels moyens des fonds en fidéicommis de l'année (art. 27). "
             "Calculée du registre ; à remplacer par celle du dépositaire au besoin.")
    amount_retained = fields.Monetary(compute='_compute_amounts', store=True, string='Part retenue')
    revenue_earned = fields.Monetary(
        string='Revenus de l’année selon le dépositaire',
        help="Total des revenus générés par les fonds en fidéicommis pendant l'année.")
    amount_seller = fields.Monetary(
        compute='_compute_amounts', store=True, string='Part du vendeur',
        help="Revenus qui excèdent la part retenue : ils appartiennent au vendeur (art. 30).")
    calculation_date = fields.Date(
        string='Date du calcul', required=True,
        default=lambda self: Date(fields.Date.context_today(self).year, 3, 15),
        help="Entre le 15 et le 31 mars (art. 27).")
    state = fields.Selection(
        [('draft', 'Brouillon'), ('done', 'Réparti')], default='draft', required=True, tracking=True)
    line_ids = fields.One2many('ofunero.trust.revenue.line', 'revenue_id', string='Répartition')

    _year_uniq = models.UniqueIndex('(depositary_id, year)')

    @api.depends('depositary_id', 'year')
    def _compute_name(self):
        for revenue in self:
            revenue.name = self.env._("Revenus %(year)s - %(depositary)s",
                                      year=revenue.year, depositary=revenue.depositary_id.name or '')

    @api.depends('cpi_previous', 'cpi_current')
    def _compute_rate(self):
        for revenue in self:
            if revenue.cpi_previous:
                revenue.rate = float_round(
                    (revenue.cpi_current - revenue.cpi_previous) / revenue.cpi_previous * 100.0,
                    precision_digits=3)
            else:
                revenue.rate = 0.0

    @api.depends('rate', 'average_balance', 'revenue_earned')
    def _compute_amounts(self):
        for revenue in self:
            retained = max(revenue.average_balance * revenue.rate / 100.0, 0.0)
            revenue.amount_retained = revenue.currency_id.round(retained) if revenue.currency_id else retained
            revenue.amount_seller = revenue.revenue_earned - revenue.amount_retained

    def _get_accounts(self):
        self.ensure_one()
        return self.env['ofunero.trust.account'].search([('depositary_id', '=', self.depositary_id.id)])

    def _compute_average_balance(self):
        """Average of the 12 monthly average balances of the year (art. 27)."""
        self.ensure_one()
        moves = self._get_accounts().movement_ids.filtered(
            lambda move: move.state == 'done' and move.movement_type in ('deposit', 'revenue', 'withdrawal'))
        deltas = {}
        for move in moves:
            sign = -1 if move.movement_type == 'withdrawal' else 1
            amount = move.amount + (move.revenue_amount if move.movement_type == 'withdrawal' else 0.0)
            deltas[move.date] = deltas.get(move.date, 0.0) + sign * amount
        start = Date(self.year, 1, 1)
        balance = sum(delta for day, delta in deltas.items() if day < start)
        monthly = []
        for month in range(1, 13):
            days = calendar.monthrange(self.year, month)[1]
            total = 0.0
            for day in range(1, days + 1):
                balance += deltas.get(Date(self.year, month, day), 0.0)
                total += balance
            monthly.append(total / days)
        return self.currency_id.round(sum(monthly) / 12.0)

    def action_compute(self):
        for revenue in self:
            if revenue.state == 'done':
                raise UserError(self.env._("Ces revenus sont déjà répartis."))
            if not 15 <= revenue.calculation_date.day <= 31 or revenue.calculation_date.month != 3:
                raise UserError(self.env._("Le calcul se fait entre le 15 et le 31 mars (art. 27)."))
            revenue.average_balance = revenue._compute_average_balance()
            revenue._compute_lines()

    def _compute_lines(self):
        """Share the retained part among the sums held for each buyer (art. 29)."""
        self.ensure_one()
        self.line_ids.unlink()
        held = {account: account._get_balance_at(self.calculation_date) for account in self._get_accounts()}
        held = {account: amount for account, amount in held.items()
                if not float_is_zero(amount, precision_rounding=self.currency_id.rounding) and amount > 0}
        total = sum(held.values())
        if not total:
            return
        lines, given = [], 0.0
        items = sorted(held.items(), key=lambda item: item[0].id)
        for index, (account, amount) in enumerate(items):
            if index == len(items) - 1:
                share = self.currency_id.round(self.amount_retained - given)
            else:
                share = self.currency_id.round(self.amount_retained * amount / total)
            given += share
            lines.append({'revenue_id': self.id, 'account_id': account.id, 'balance': amount, 'amount': share})
        self.env['ofunero.trust.revenue.line'].create(lines)

    def action_confirm(self):
        for revenue in self.filtered(lambda rev: rev.state == 'draft'):
            if not revenue.line_ids:
                raise UserError(self.env._("Calculez d'abord la répartition."))
            self.env['ofunero.trust.movement'].create([{
                'account_id': line.account_id.id,
                'movement_type': 'revenue',
                'date': revenue.calculation_date,
                'amount': line.amount,
                'name': self.env._("Revenus retenus %s (IPC)", revenue.year),
                'state': 'done',
            } for line in revenue.line_ids if line.amount])
            revenue.state = 'done'


class OfuneroTrustRevenueLine(models.Model):
    _name = 'ofunero.trust.revenue.line'
    _description = 'Répartition des revenus retenus'

    revenue_id = fields.Many2one('ofunero.trust.revenue', required=True, ondelete='cascade', index=True)
    currency_id = fields.Many2one(related='revenue_id.currency_id')
    account_id = fields.Many2one('ofunero.trust.account', string='Contrat', required=True, ondelete='cascade')
    buyer_id = fields.Many2one(related='account_id.buyer_id')
    balance = fields.Monetary(string='Détenu au calcul')
    amount = fields.Monetary(string='Part retenue')
