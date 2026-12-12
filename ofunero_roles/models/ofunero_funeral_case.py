from odoo import models


class OfuneroFuneralCase(models.Model):
    _inherit = 'ofunero.funeral.case'

    def action_view_sale_orders(self):
        """Open the contract in its funeral form, not the sales one."""
        action = super().action_view_sale_orders()
        contract_form = self.env.ref('ofunero_roles.sale_order_view_form_contract').id
        if action.get('views') == [(False, 'form')]:
            action['views'] = [(contract_form, 'form')]
        else:
            action['views'] = [(self.env.ref('ofunero_roles.ofunero_contract_view_list').id, 'list'),
                               (contract_form, 'form')]
        action['name'] = self.env._("Contrat")
        return action
