from odoo import fields, models


class OfuneroFuneralCase(models.Model):
    _inherit = 'ofunero.funeral.case'

    trust_account_ids = fields.One2many('ofunero.trust.account', 'case_id', string='Registres de fidéicommis')

    def action_convert_to_at_need(self):
        res = super().action_convert_to_at_need()
        for account in self.trust_account_ids.filtered(lambda acc: acc.state in ('active', 'default', 'cooling_off')):
            account._schedule_deadline(
                self.env._("Exécution au décès : demander le retrait"), fields.Date.context_today(account),
                self.env._("Une fois les biens et services fournis, enregistrer l'exécution du contrat "
                           "pour retirer les sommes en fidéicommis (art. 31, 6°)."))
        return res

    def action_view_trust_accounts(self):
        self.ensure_one()
        return self.trust_account_ids._get_records_action(name=self.env._("Registres de fidéicommis"))
