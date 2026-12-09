from odoo import api, models


class StockRule(models.Model):
    _inherit = 'stock.rule'

    @api.model
    def _get_procurement_case(self, values):
        """Return the funeral case a procurement is bought for, if any.

        ``sale_line_id`` comes from the contract line, directly or through the
        make-to-order move; the stock references are the fallback.
        """
        case = self.env['ofunero.funeral.case']
        if sale_line_id := values.get('sale_line_id'):
            case = self.env['sale.order.line'].browse(sale_line_id).sudo().order_id.case_id
        if not case and (references := values.get('reference_ids')):
            cases = references.sudo().sale_ids.case_id
            case = cases if len(cases) == 1 else case
        return case

    def _make_po_get_domain(self, company_id, values, partner):
        # One request for quotation per case: the supplier engraves or prints
        # for one family, and the purchase is followed from the case.
        domain = super()._make_po_get_domain(company_id, values, partner)
        return domain + (('case_id', '=', self._get_procurement_case(values).id),)

    def _prepare_purchase_order(self, company_id, origins, values):
        vals = super()._prepare_purchase_order(company_id, origins, values)
        if case := self._get_procurement_case(values[0]):
            vals['case_id'] = case.id
        return vals
