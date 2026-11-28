from odoo import api, fields, models


class OfuneroDeliveryService(models.Model):
    _name = 'ofunero.delivery.service'
    _description = "Desserte d'un lieu par un fournisseur"
    _order = 'location_id, supplier_id, id'

    location_id = fields.Many2one(
        'res.partner',
        string='Lieu',
        required=True,
        domain=[('is_funeral_location', '=', True)],
        ondelete='cascade',
    )
    supplier_id = fields.Many2one(
        'res.partner',
        string='Fournisseur',
        required=True,
        index=True,
        ondelete='cascade',
    )
    active = fields.Boolean(string='Active', default=True)
    currency_id = fields.Many2one('res.currency', compute='_compute_currency_id')
    delivery_fee = fields.Monetary(string='Frais de livraison')
    notice_hours = fields.Integer(
        string='Délai minimal (heures)',
        help="Nombre d'heures requises entre la commande et le début du rassemblement.",
    )
    instructions = fields.Text(string='Consignes de livraison')

    _location_supplier_unique = models.Constraint(
        'UNIQUE (location_id, supplier_id)',
        "Ce fournisseur dessert déjà ce lieu (la desserte est peut-être archivée).",
    )
    _delivery_fee_positive = models.Constraint(
        'CHECK (delivery_fee >= 0)',
        "Les frais de livraison ne peuvent pas être négatifs.",
    )
    _notice_hours_positive = models.Constraint(
        'CHECK (notice_hours >= 0)',
        "Le délai minimal ne peut pas être négatif.",
    )

    @api.depends_context('company')
    def _compute_currency_id(self):
        self.currency_id = self.env.company.currency_id

    @api.depends('supplier_id.name', 'location_id.name')
    def _compute_display_name(self):
        for service in self:
            service.display_name = '%s - %s' % (service.supplier_id.name or '', service.location_id.name or '')
