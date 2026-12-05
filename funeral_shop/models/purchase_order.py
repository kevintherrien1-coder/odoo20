from datetime import UTC, timedelta
from zoneinfo import ZoneInfo

from odoo import api, fields, models
from odoo.fields import Domain

from odoo.addons.funeral_deceased.controllers.obituary import (
    DEFAULT_TZ,
    WEEKDAYS_FR,
    format_date_fr,
    format_time_fr,
)

# A paid sale still not confirmed after this delay needs an employee.
SALE_CONFIRMATION_DELAY = timedelta(minutes=15)
# The supplier has this long to confirm before an employee is asked to call.
CONFIRMATION_DELAY = timedelta(hours=4)


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    funeral_sale_order_id = fields.Many2one(
        'sale.order', string='Commande de fleurs', copy=False, index='btree_not_null')
    funeral_booking_id = fields.Many2one(
        related='funeral_sale_order_id.funeral_booking_id', string='Rassemblement')
    # A flower order belongs to the case of its gathering.
    case_id = fields.Many2one(compute='_compute_case_id', store=True, readonly=False)
    funeral_location_id = fields.Many2one(
        related='funeral_booking_id.location_id', string='Lieu')
    funeral_room_id = fields.Many2one(related='funeral_booking_id.room_id', string='Salle')
    funeral_card_message = fields.Text(
        related='funeral_sale_order_id.funeral_card_message', string='Message de la carte')
    funeral_sender = fields.Char(related='funeral_sale_order_id.funeral_sender', string='De la part de')
    funeral_when = fields.Char(string='Début du rassemblement', compute='_compute_funeral_details')
    funeral_delivery_when = fields.Char(string='Livraison demandée', compute='_compute_funeral_details')
    funeral_address = fields.Char(string='Adresse de livraison', compute='_compute_funeral_details')
    funeral_confirm_url = fields.Char(string='Lien de confirmation', compute='_compute_funeral_confirm_url')

    @api.depends('funeral_sale_order_id.funeral_booking_id.case_id')
    def _compute_case_id(self):
        for order in self:
            order.case_id = order.funeral_sale_order_id.funeral_booking_id.case_id or order.case_id

    @api.depends('funeral_booking_id.date_start', 'date_planned', 'funeral_location_id')
    def _compute_funeral_details(self):
        for order in self:
            # Local time of the funeral home and in French, whoever reads or
            # receives the order, even when French is not installed.
            tz = ZoneInfo(order.company_id.partner_id.tz or DEFAULT_TZ)
            when, delivery = (
                value and self._format_funeral_datetime(value.replace(tzinfo=UTC).astimezone(tz))
                for value in (order.funeral_booking_id.date_start, order.date_planned)
            )
            location = order.funeral_location_id
            order.funeral_when = when
            order.funeral_delivery_when = delivery if order.funeral_booking_id else False
            order.funeral_address = ', '.join(filter(None, [
                location.street, location.street2, location.city, location.state_id.code, location.zip,
            ]))

    @api.depends('funeral_booking_id')
    def _compute_funeral_confirm_url(self):
        for order in self:
            order.funeral_confirm_url = order.funeral_booking_id and '%s/fleuriste/commande/%d?access_token=%s' % (
                order.get_base_url(), order.id, order._portal_ensure_token())

    @api.model
    def _format_funeral_datetime(self, value):
        return '%s %s à %s' % (
            WEEKDAYS_FR[value.weekday()].capitalize(), format_date_fr(value), format_time_fr(value))

    @api.model
    def _cron_check_funeral_orders(self):
        """Alert an employee about flowers paid, confirmed or delivered late."""
        now = fields.Datetime.now()
        # An error while confirming a paid sale (e.g. its confirmation email)
        # leaves it as a quotation, without any purchase order.
        unconfirmed = self.env['sale.order'].search([
            ('funeral_booking_id', '!=', False),
            ('state', 'in', ('draft', 'sent')),
            ('transaction_ids', 'any', [
                ('state', '=', 'done'),
                ('last_state_change', '<=', now - SALE_CONFIRMATION_DELAY),
            ]),
        ])
        for sale in unconfirmed:
            sale._funeral_alert(
                self.env._("Fleurs payées, commande non confirmée"),
                self.env._("Confirmez la commande %s pour que le fleuriste la reçoive.", sale.name))
        orders = self.search(Domain([
            ('funeral_sale_order_id', '!=', False),
            ('state', '=', 'purchase'),
        ]))
        for order in orders:
            deliveries = order.picking_ids.filtered(lambda p: p.state not in ('done', 'cancel'))
            if not order.acknowledged and (
                order.date_approve <= now - CONFIRMATION_DELAY or order.date_planned <= now + CONFIRMATION_DELAY
            ):
                order.funeral_sale_order_id._funeral_alert(
                    self.env._("Le fleuriste n'a pas confirmé"), order.name)
            if deliveries and order.date_planned < now:
                order.funeral_sale_order_id._funeral_alert(
                    self.env._("Livraison de fleurs non validée"), order.name)
