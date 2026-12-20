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

    screen_show_welcome = fields.Boolean(
        string="Écran d'accueil quand la salle est libre", default=True,
        help="Sans défunt exposé, l'écran montre le logo, l'image et le message du salon "
             "(« Écran d'accueil » dans la liste des écrans). Sinon, seulement le nom du salon et de la salle.")

    screen_show_promo = fields.Boolean(
        string='Images promotionnelles quand la salle est libre', default=True,
        help="Sans réservation, les écrans dans la salle et devant la salle alternent l'accueil et les "
             "images promotionnelles. Jamais pendant une réservation, même si elle ne montre pas d'album.")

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

        When the booking of the moment shows no album, the screen stays idle
        rather than taking a neighbour's.
        """
        booking = self._get_current_booking(now)
        if not booking.show_album_on_screen or not booking.case_id.is_deceased:
            return self.env['ofunero.room.booking']
        return booking

    def _shows_promo_images(self, now):
        """A room whose booking shows nothing is not free: a family may be there."""
        self.ensure_one()
        return self.screen_show_promo and not self._get_current_booking(now)

    def _get_current_booking(self, now):
        """Return the booking of the room at ``now``, within the delays of its
        screen, or an empty recordset.

        The booking in progress wins over the next one, which wins over the one
        that just ended.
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
        return (current or upcoming)[:1] or bookings[-1:]
