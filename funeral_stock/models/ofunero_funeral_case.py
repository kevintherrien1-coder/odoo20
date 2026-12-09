from odoo import models


class OfuneroFuneralCase(models.Model):
    _inherit = 'ofunero.funeral.case'

    def action_convert_to_at_need(self):
        prearrangements = self.filtered(lambda case: case.case_type == 'prearrangement')
        result = super().action_convert_to_at_need()
        for case in prearrangements:
            contracts = case.sudo().sale_order_ids.filtered(lambda order: order.state == 'sale')
            for contract in contracts:
                # Procurements count what is already planned: calling it again
                # never doubles a delivery.
                contract.order_line.with_company(contract.company_id)._action_launch_stock_rule()
            if pickings := contracts.picking_ids:
                case.message_post(body=self.env._(
                    "Bons de sortie du contrat créés au décès : %s.", ', '.join(pickings.mapped('name'))))
        return result
