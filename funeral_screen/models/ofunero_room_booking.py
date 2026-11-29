from odoo import fields, models


class OfuneroRoomBooking(models.Model):
    _inherit = 'ofunero.room.booking'

    show_album_on_screen = fields.Boolean(
        string="Album sur l'écran de la salle",
        default=True,
        help="Montre l'album du défunt sur l'écran de la salle pendant la réservation.",
    )
