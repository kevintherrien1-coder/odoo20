from odoo import api, fields, models
from odoo.exceptions import ValidationError
from odoo.fields import Domain

MIN_DURATION = 3
MAX_DURATION = 3600


class OfuneroScreenImage(models.Model):
    _name = 'ofunero.screen.image'
    _description = "Image promotionnelle de l'accueil"
    _order = 'sequence, id'

    name = fields.Char(string='Titre', required=True, help="Pour vous y retrouver : pas affiché à l'écran.")
    sequence = fields.Integer(string='Séquence', default=10)
    active = fields.Boolean(string='Active', default=True)
    image_1920 = fields.Image(string='Image', max_width=1920, max_height=1920, required=True)
    duration = fields.Integer(string='Durée (secondes)', default=10, required=True)
    date_start = fields.Date(string='À partir du', help="Vide : dès maintenant.")
    date_end = fields.Date(string="Jusqu'au", help="Ce jour compris. Vide : sans fin.")
    screen_ids = fields.Many2many(
        'ofunero.screen', string='Écrans', domain=[('screen_type', 'in', ('promo', 'room', 'door'))],
        help="Vide : tous les écrans à l'accueil, et ceux des salles libres.")

    _duration_range = models.Constraint(
        'CHECK (duration BETWEEN %s AND %s)' % (MIN_DURATION, MAX_DURATION),
        "La durée d'une image va de %s à %s secondes." % (MIN_DURATION, MAX_DURATION))

    @api.constrains('date_start', 'date_end')
    def _check_dates(self):
        for image in self:
            if image.date_start and image.date_end and image.date_end < image.date_start:
                raise ValidationError(self.env._("La date de fin doit suivre la date de début."))

    @api.model
    def _search_shown(self, screens, today):
        """Return the images ``screens`` show on the day ``today``."""
        return self.search(
            (Domain('date_start', '=', False) | Domain('date_start', '<=', today))
            & (Domain('date_end', '=', False) | Domain('date_end', '>=', today))
            & (Domain('screen_ids', '=', False) | Domain('screen_ids', 'in', screens.ids)))
