from odoo import Command, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

from .ofunero_room_booking import DELIVERY_MARGIN


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    funeral_booking_id = fields.Many2one(
        'ofunero.room.booking',
        string='Rassemblement',
        copy=False,
        index='btree_not_null',
        ondelete='set null',
    )
    funeral_supplier_id = fields.Many2one('res.partner', string='Fleuriste', copy=False)
    funeral_card_message = fields.Text(string='Message de la carte', copy=False)
    funeral_sender = fields.Char(string='De la part de', copy=False)

    def _get_funeral_flower_lines(self):
        return self.order_line.filtered('product_id.is_funeral_flower')

    def _get_funeral_website(self):
        return self.website_id or self.env.ref('base.default_website')

    def _get_funeral_cart_error(self):
        """Return why the flowers of this cart cannot be sold, or False."""
        self.ensure_one()
        flowers = self._get_funeral_flower_lines()
        if not flowers:
            return False
        # sudo: the buyer cannot read bookings, delivery services nor vendors.
        order = self.sudo()
        if not order.funeral_booking_id:
            return self.env._("Les fleurs se commandent à partir d'un avis de décès.")
        if order.order_line.filtered(
            lambda line: line.product_id and not line.product_id.is_funeral_flower and not line.is_funeral_fee
        ):
            return self.env._("Les fleurs doivent être commandées séparément des autres produits.")
        services, products = order.funeral_booking_id._get_flower_offer(order._get_funeral_website())
        if (
            order.funeral_supplier_id not in services.supplier_id
            or flowers.product_id.product_tmpl_id - products
            or flowers.product_id.sudo().product_tmpl_id.seller_ids.partner_id != order.funeral_supplier_id
        ):
            return self.env._(
                "Ces fleurs ne peuvent plus être livrées pour ce rassemblement. Videz le panier pour continuer."
            )
        return False

    def _sync_funeral_fee(self):
        """Keep exactly one fee line, matching the delivery service of the cart."""
        for order in self.filtered(lambda order: order.state == 'draft'):
            fee_lines = order.order_line.filtered('is_funeral_fee')
            if not order._get_funeral_flower_lines():
                if fee_lines:
                    fee_lines.unlink()
                if order.funeral_booking_id:
                    order.write({'funeral_booking_id': False, 'funeral_supplier_id': False})
                continue
            service = order.sudo().funeral_booking_id.location_id.delivery_service_ids.filtered(
                lambda s: s.active and s.supplier_id == order.sudo().funeral_supplier_id
            )
            if not service:
                continue
            values = {'product_uom_qty': 1, 'price_unit': service.delivery_fee}
            if not fee_lines:
                product = self.env.ref('funeral_shop.product_delivery_fee')
                order.write({'order_line': [Command.create({
                    'product_id': product.id, 'is_funeral_fee': True, 'sequence': 999, **values,
                })]})
                continue
            fee_lines[1:].unlink()
            fee = fee_lines[:1]
            if fee.product_uom_qty != 1 or order.currency_id.compare_amounts(fee.price_unit, service.delivery_fee):
                fee.write(values)

    # Shop

    def _cart_add(self, product_id, quantity=1.0, **kwargs):
        product = self.env['product.product'].browse(product_id)
        if product.is_funeral_flower:
            order = self.sudo()
            if not order.funeral_booking_id:
                raise UserError(self.env._("Les fleurs se commandent à partir d'un avis de décès."))
            if product.sudo().product_tmpl_id.seller_ids.partner_id != order.funeral_supplier_id:
                raise UserError(self.env._("Un panier de fleurs vient d'un seul fleuriste."))
        elif self.sudo().funeral_booking_id:
            raise UserError(self.env._("Les fleurs doivent être commandées séparément des autres produits."))
        return super()._cart_add(product_id, quantity, **kwargs)

    def _verify_cart_after_update(self):
        res = super()._verify_cart_after_update()
        self._sync_funeral_fee()
        return res

    def _has_deliverable_products(self):
        # The delivery address is the gathering and the fee comes from the
        # delivery service: no address nor carrier to ask to the buyer.
        if self._get_funeral_flower_lines():
            return False
        return super()._has_deliverable_products()

    def _is_cart_ready_for_checkout(self):
        if self._get_funeral_flower_lines():
            self._sync_funeral_fee()
            if error := self._get_funeral_cart_error():
                self._add_blocking_alert(error)
                return False
        return super()._is_cart_ready_for_checkout()

    # Confirmation

    def _action_confirm(self):
        flower_orders = self.filtered(lambda order: order.funeral_booking_id and order._get_funeral_flower_lines())
        # Set before the procurement: the supplier delivers to the gathering.
        for order in flower_orders:
            booking = order.sudo().funeral_booking_id
            order.write({
                'partner_shipping_id': order._get_funeral_delivery_address(booking.location_id).id,
                'commitment_date': booking.date_start - DELIVERY_MARGIN,
            })
        res = super()._action_confirm()
        for order in flower_orders:
            order.sudo()._confirm_funeral_purchase()
        return res

    def _get_funeral_delivery_address(self, location):
        """Return the address the supplier delivers to for ``location``.

        The contact of our own company is an inter-company transit destination,
        where nothing can be dropshipped: its flowers go to a delivery address
        under it, which is a customer destination.
        """
        self.ensure_one()
        # sudo: who confirms a sale may not manage contacts.
        location = location.sudo().with_company(self.company_id)
        if location.property_stock_customer.usage == 'customer':
            return location
        values = {
            name: location[name].id if name in ('state_id', 'country_id') else location[name]
            for name in ('name', 'street', 'street2', 'city', 'zip', 'state_id', 'country_id', 'phone')
        }
        values['property_stock_customer'] = self.env.ref('stock.stock_location_customers').id
        address = location.child_ids.filtered(
            lambda child: child.type == 'delivery' and child.name == location.name)[:1]
        if address:
            address.write(values)
            return address
        return location.create({**values, 'parent_id': location.id, 'type': 'delivery'})

    def _confirm_funeral_purchase(self):
        """Confirm the dropship order of the flowers and email it to the supplier.

        The buyer has already paid: a problem never cancels the sale, it asks an
        employee to step in.
        """
        self.ensure_one()
        booking = self.funeral_booking_id
        delivery_date = booking.date_start - DELIVERY_MARGIN
        orders = self._get_funeral_flower_lines().purchase_line_ids.order_id
        if not orders:
            self._funeral_alert(self.env._("Fleurs sans bon de commande"), self.env._(
                "Aucun bon de commande n'a été créé. Vérifiez le fournisseur et la route du produit."
            ))
            return
        orders.write({'funeral_sale_order_id': self.id})
        if booking.state != 'confirmed' or delivery_date <= fields.Datetime.now():
            self._funeral_alert(self.env._("Fleurs à vérifier avant l'envoi au fleuriste"), self.env._(
                "Le rassemblement est annulé ou trop proche : le bon de commande reste en brouillon."
            ))
            return
        template = self.env.ref('funeral_shop.mail_template_funeral_order')
        for purchase in orders.filtered(lambda order: order.state in ('draft', 'sent')):
            try:
                with self.env.cr.savepoint():
                    purchase.order_line.date_planned = delivery_date
                    purchase.button_confirm()
                    if purchase.state != 'purchase':
                        self._funeral_alert(
                            self.env._("Bon de commande de fleurs à approuver"), purchase.name)
                    elif not purchase.partner_id.email:
                        self._funeral_alert(self.env._("Fleuriste sans courriel"), self.env._(
                            "Transmettez le bon de commande %s au fleuriste.", purchase.name))
                    else:
                        template.send_mail(purchase.id)
            except (AccessError, UserError, ValidationError) as error:
                self._funeral_alert(
                    self.env._("Échec de l'envoi au fleuriste"), '%s : %s' % (purchase.name, error))

    def _funeral_alert(self, summary, note):
        """Ask an employee to act on this order; one open activity per subject."""
        self.ensure_one()
        if self.activity_ids.filtered(lambda activity: activity.summary == summary):
            return
        user = self.case_id._get_alert_user(self.funeral_booking_id.user_id, self.user_id)
        self.activity_schedule('mail.mail_activity_data_todo', summary=summary, note=note, user_id=user.id)

    def _funeral_delivery_alert_summary(self):
        return self.env._("Livraison de fleurs non validée")

    def _funeral_open_dropships(self):
        """Direct deliveries of the florist not validated yet."""
        return self.picking_ids.filtered(lambda picking: picking.is_dropship and picking.state not in ('done', 'cancel'))
