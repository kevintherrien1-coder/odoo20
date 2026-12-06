from odoo import fields, models


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    copy_recipient_id = fields.Many2one(
        'res.partner', string='Copie du contrat à',
        help="Personne désignée par l'acheteur, à qui le vendeur transmet une copie du contrat "
             "dans les 10 jours de sa conclusion (art. 6 et 7, 8°).")
    copy_waived = fields.Boolean(
        string='Acheteur renonce à la copie',
        help="L'acheteur préfère ne désigner personne ; sa volonté est écrite au contrat avec une "
             "signature particulière (art. 6, al. 2).")
    registry_consulted_date = fields.Date(
        string='Registre consulté le', copy=False,
        help="Le vendeur consulte le registre des contrats et remet la preuve écrite à l'acheteur "
             "avant de conclure (Règlement sur le registre, art. 7).")
    registry_proof = fields.Binary(string='Preuve de consultation', attachment=True, copy=False)
    registry_proof_filename = fields.Char(copy=False)
    trust_account_ids = fields.One2many('ofunero.trust.account', 'order_id', string='Registre de fidéicommis')

    def _get_trust_rate(self):
        company = self.company_id or self.env.company
        return (100.0 - company.trust_retention_rate) / 100.0

    def action_confirm(self):
        res = super().action_confirm()
        prearrangements = self.filtered('is_prearrangement')
        if prearrangements:
            self.env['ofunero.trust.account']._create_from_orders(prearrangements)
            for order in prearrangements.filtered(lambda order: not order.registry_consulted_date):
                order.trust_account_ids._schedule_deadline(
                    self.env._("Registre des contrats non consulté"), fields.Date.context_today(order),
                    self.env._("Le registre doit être consulté et la preuve remise à l'acheteur avant "
                               "la conclusion du contrat (Règlement sur le registre, art. 7)."))
        return res

    def action_view_trust_account(self):
        self.ensure_one()
        if not self.trust_account_ids:
            self.env['ofunero.trust.account']._create_from_orders(self)
        return self.trust_account_ids._get_records_action(name=self.env._("Registre de fidéicommis"))
