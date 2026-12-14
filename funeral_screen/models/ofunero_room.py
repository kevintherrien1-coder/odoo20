import secrets
from datetime import timedelta

from odoo import api, fields, models
from odoo.fields import Domain

# A key long enough that it cannot be guessed.
TOKEN_BYTES = 32
MAX_MARGIN_MINUTES = 24 * 60


class OfuneroRoom(models.Model):
    _inherit = 'ofunero.room'

    screen_token = fields.Char(
        string="Clé de l'écran", copy=False, readonly=True, groups='base.group_user')
    screen_url = fields.Char(
        string="Adresse de l'écran", compute='_compute_screen_url', groups='base.group_user')
    screen_before_minutes = fields.Integer(
        string='Minutes avant le début', default=30,
        help="L'écran montre l'album à partir de ce délai avant la réservation.")
    screen_after_minutes = fields.Integer(
        string='Minutes après la fin', default=15,
        help="L'écran garde l'album pendant ce délai après la réservation.")
    screen_show_request_qr = fields.Boolean(
        string='Code QR pour ajouter des photos', default=True,
        help="Pendant une réservation, l'écran montre un petit code QR : un proche qui le balaie "
             "demande au responsable de la famille de l'inviter pour ajouter ses photos.")

    _unique_screen_token = models.Constraint(
        'UNIQUE (screen_token)', "Cette clé d'écran est déjà utilisée.")
    _screen_margins = models.Constraint(
        'CHECK (screen_before_minutes BETWEEN 0 AND %s AND screen_after_minutes BETWEEN 0 AND %s)'
        % (MAX_MARGIN_MINUTES, MAX_MARGIN_MINUTES),
        "Les délais de l'écran vont de 0 à 1440 minutes.")

    @api.depends('screen_token')
    def _compute_screen_url(self):
        for room in self:
            room.screen_url = room.screen_token and '%s/ecran/%s' % (room.get_base_url(), room.screen_token)

    def action_generate_screen_token(self):
        """Give the room a new address; the previous one stops working."""
        self.ensure_one()
        self.screen_token = secrets.token_urlsafe(TOKEN_BYTES)

    def _ensure_screen_token(self):
        """Give an address to the rooms which have none."""
        # sudo: called when a device is assigned to the room.
        for room in self.sudo().filtered(lambda room: not room.screen_token):
            room.action_generate_screen_token()

    def action_disable_screen(self):
        self.ensure_one()
        self.screen_token = False

    def _get_screen_booking(self, now):
        """Return the booking whose album the screen shows at ``now``, or an
        empty recordset.

        The booking in progress wins over the next one, which wins over the one
        that just ended. When the chosen booking shows no album, the screen
        stays idle rather than taking a neighbour's.
        """
        self.ensure_one()
        before = timedelta(minutes=self.screen_before_minutes)
        after = timedelta(minutes=self.screen_after_minutes)
        Booking = self.env['ofunero.room.booking']
        bookings = Booking.search(Domain([
            ('room_id', '=', self.id),
            ('state', '=', 'confirmed'),
            ('date_start', '<=', now + before),
            ('date_end', '>=', now - after),
        ]), order='date_start, id')
        current = bookings.filtered(lambda b: b.date_start <= now <= b.date_end)
        upcoming = bookings.filtered(lambda b: b.date_start > now)
        chosen = (current or upcoming)[:1] or bookings[-1:]
        if not chosen.show_album_on_screen or not chosen.case_id.is_deceased:
            return Booking
        return chosen
