from odoo import fields, models


class OfuneroFuneralCase(models.Model):
    _inherit = 'ofunero.funeral.case'

    # An employee opens the case from Ma journée: the family's papers stay
    # out of the form (see models/ir_access.py).
    family_step_done_ids = fields.One2many(groups='ofunero_roles.group_advisor')
    access_request_ids = fields.One2many(groups='ofunero_roles.group_advisor')
    form_ids = fields.One2many(groups='ofunero_roles.group_advisor')
    condolence_count = fields.Integer(groups='ofunero_roles.group_advisor')
    album_photo_count = fields.Integer(groups='ofunero_roles.group_advisor')
    trust_account_ids = fields.One2many(groups='funeral_trust.group_trust_user')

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
