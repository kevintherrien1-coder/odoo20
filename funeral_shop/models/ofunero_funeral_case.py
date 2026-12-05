from odoo import models


class OfuneroFuneralCase(models.Model):
    _inherit = 'ofunero.funeral.case'

    def _get_flower_order_count(self):
        """Paid flower orders sent to the gatherings of this case (one bouquet each)."""
        self.ensure_one()
        return self.env['sale.order'].search_count([
            ('funeral_booking_id.case_id', '=', self.id),
            ('state', '=', 'sale'),
        ])
