from odoo import api, fields, models
from odoo.exceptions import ValidationError

RESOURCE_TYPES = [('employee', 'Employé'), ('vehicle', 'Véhicule')]


class OfuneroStaffNeed(models.Model):
    _name = 'ofunero.staff.need'
    _description = "Poste requis par un item"
    _order = 'product_tmpl_id, sequence, id'

    product_tmpl_id = fields.Many2one(
        'product.template', string='Item', required=True, index=True, ondelete='cascade')
    sequence = fields.Integer(string='Séquence', default=10)
    resource_type = fields.Selection(RESOURCE_TYPES, string='Ressource', required=True, default='employee')
    role_id = fields.Many2one('ofunero.staff.role', string='Rôle', ondelete='restrict')
    vehicle_category_id = fields.Many2one(
        'fleet.vehicle.model.category', string='Catégorie de véhicule', ondelete='restrict',
        help="Facultatif : propose seulement les véhicules de cette catégorie (ex. Corbillard).")
    quantity = fields.Integer(string='Nombre', default=1, required=True)
    minutes_before = fields.Integer(string='Arrivée avant (min)', default=0)
    minutes_after = fields.Integer(string='Départ après (min)', default=0)

    _quantity_positive = models.Constraint('CHECK (quantity > 0)', "Le nombre de postes doit être positif.")

    @api.constrains('resource_type', 'role_id')
    def _check_role(self):
        if any(need.resource_type == 'employee' and not need.role_id for need in self):
            raise ValidationError(self.env._("Choisissez le rôle du poste requis."))

    def _prepare_shift_values(self, booking):
        """Values of the open shifts this need asks for on ``booking``."""
        self.ensure_one()
        return [{
            'booking_id': booking.id,
            'resource_type': self.resource_type,
            'role_id': self.role_id.id if self.resource_type == 'employee' else False,
            'vehicle_category_id': self.vehicle_category_id.id if self.resource_type == 'vehicle' else False,
            'minutes_before': self.minutes_before,
            'minutes_after': self.minutes_after,
        } for _index in range(self.quantity)]
