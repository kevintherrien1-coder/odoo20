"""The screens of the funeral home, and the devices (Raspberry Pi) which show them.

A new device calls with a secret key it made up, and gets a pairing code to
show. Once a manager has typed that code, the device gets, at each call, the
address to show and the command waiting for it.
"""

import hashlib
import secrets
from datetime import datetime, time, timedelta

import pytz

from odoo import api, fields, models
from odoo.exceptions import ValidationError
from odoo.fields import Domain
from odoo.tools.binary import BinaryBytes

from odoo.addons.funeral_screen.models.ofunero_room import TOKEN_BYTES

# A device calls every 30 seconds.
ONLINE_DELAY = timedelta(minutes=2)
# A command which could not be delivered in time is dropped: a screen must not
# restart by surprise when it comes back.
COMMAND_LIFETIME = timedelta(minutes=5)
PAIRING_LIFETIME = timedelta(hours=1)
# Anybody can call as a new device: what they create is limited.
MAX_PENDING_SCREENS = 50
MAX_SCREENSHOT_BYTES = 2 * 1024 * 1024
JPEG_SIGNATURE = b'\xff\xd8\xff'
PAGE_STATES = ('ok', 'silent', 'waiting')
# The screens with an address of their own; a 'room' screen shows the address
# of its room, a 'url' screen any page.
OWN_PAGE_TYPES = ('promo', 'upcoming', 'door', 'kiosk')
MAX_UPCOMING_DAYS = 60
# Work of the staff, left out unless a screen asks for it.
OPERATION_EVENT_TYPES = ('transfer', 'preparation')


class OfuneroScreen(models.Model):
    _name = 'ofunero.screen'
    _description = 'Écran'
    _order = 'name, id'

    name = fields.Char(string='Nom', required=True, default='Nouvel écran')
    screen_type = fields.Selection(
        [
            ('room', 'Dans la salle'),
            ('promo', "À l'accueil (images promotionnelles)"),
            ('upcoming', 'Prochains décès'),
            ('door', 'Devant la salle'),
            ('kiosk', 'Borne de messages de sympathie'),
            ('url', 'Adresse libre'),
        ],
        string='Type', required=True, default='room')
    room_id = fields.Many2one(
        'ofunero.room', string='Salle', ondelete='set null', index=True,
        help="Sur une borne tactile : seulement les défunts exposés dans cette salle. "
             "Vide : tous ceux du jour.")
    room_show_promo = fields.Boolean(
        related='room_id.screen_show_promo', readonly=False,
        help="Vaut pour tous les écrans de cette salle. Jamais pendant une réservation.")
    url = fields.Char(string='Adresse libre', help="Page affichée par un écran de type « Adresse libre ».")
    token = fields.Char(
        string='Clé de la page', readonly=True, copy=False, groups='base.group_user')
    promo_image_count = fields.Integer(
        string="Images affichées aujourd'hui", compute='_compute_promo_image_count')
    page_url = fields.Char(string='Adresse de la page', compute='_compute_page_url')
    upcoming_days = fields.Integer(
        string='Nombre de jours', default=7, help="Aujourd'hui compris.")
    location_id = fields.Many2one(
        'res.partner', string='Lieu', ondelete='set null', domain=[('is_funeral_location', '=', True)],
        help="Seulement les événements de ce lieu. Vide : tous les lieux.")
    show_operations = fields.Boolean(
        string='Montrer aussi les transferts et les préparations',
        help="Sans cette case, l'écran montre tous les événements d'un défunt, sauf les transferts et "
             "les préparations.")
    state = fields.Selection(
        [('pending', 'En attente de jumelage'), ('paired', 'Jumelé')],
        default='pending', required=True, readonly=True, copy=False)
    # Only the hash of the key of the device is kept; none for a screen opened
    # by hand (tablet), without a Raspberry Pi.
    key_hash = fields.Char(readonly=True, copy=False, groups='base.group_system')
    pairing_code = fields.Char(readonly=True, copy=False, groups='base.group_system')
    pairing_date = fields.Datetime(readonly=True, copy=False)
    last_seen = fields.Datetime(string='Dernier contact', readonly=True, copy=False)
    page_state = fields.Selection(
        [('ok', 'Affichée'), ('silent', 'Figée'), ('waiting', 'En attente')],
        string='Page', readonly=True, copy=False)
    command = fields.Selection(
        [('reload', 'Recharger'), ('reboot', 'Redémarrer'), ('screenshot', "Capture d'écran")],
        string='Commande en attente', readonly=True, copy=False)
    command_date = fields.Datetime(readonly=True, copy=False)
    # Only the last capture is kept: it may show the album of a deceased.
    screenshot = fields.Image(
        string='Dernière capture', max_width=1280, max_height=1280, readonly=True, copy=False)
    screenshot_date = fields.Datetime(string='Capture prise le', readonly=True, copy=False)
    # A device may only send a capture which was asked for.
    screenshot_requested = fields.Datetime(readonly=True, copy=False)
    status = fields.Selection(
        [('online', 'En ligne'), ('silent', 'Page figée'), ('offline', 'Hors ligne'),
         ('manual', 'Sans Raspberry Pi')],
        string='Statut', compute='_compute_status')

    _unique_key_hash = models.Constraint('UNIQUE (key_hash)', "Cet appareil existe déjà.")
    _unique_token = models.Constraint('UNIQUE (token)', "Cette clé d'écran est déjà utilisée.")
    _upcoming_days_range = models.Constraint(
        'CHECK (upcoming_days BETWEEN 1 AND %s)' % MAX_UPCOMING_DAYS,
        "Le nombre de jours va de 1 à %s." % MAX_UPCOMING_DAYS)

    @api.depends('screen_type', 'token', 'url', 'room_id.screen_token')
    def _compute_page_url(self):
        for screen in self:
            address = screen._get_address()
            screen.page_url = screen.get_base_url() + address if address.startswith('/') else address

    @api.depends('screen_type')
    def _compute_promo_image_count(self):
        today = fields.Date.context_today(self)
        for screen in self:
            # _origin: the images point to the saved screen, also while it is edited.
            screen.promo_image_count = screen.screen_type == 'promo' \
                and len(self.env['ofunero.screen.image']._search_shown(screen._origin, today))

    @api.depends('last_seen', 'page_state', 'key_hash')
    def _compute_status(self):
        limit = fields.Datetime.now() - ONLINE_DELAY
        for screen in self:
            # sudo: only whether there is a device, its hash stays hidden.
            if not screen.sudo().key_hash:
                screen.status = 'manual'
            elif not screen.last_seen or screen.last_seen < limit:
                screen.status = 'offline'
            else:
                screen.status = 'silent' if screen.page_state == 'silent' else 'online'

    @api.constrains('url')
    def _check_url(self):
        for screen in self:
            if screen.url and not screen.url.startswith(('https://', 'http://')):
                raise ValidationError(self.env._("L'adresse doit commencer par https://"))

    @api.model_create_multi
    def create(self, vals_list):
        screens = super().create(vals_list)
        screens._ensure_address()
        return screens

    def write(self, vals):
        result = super().write(vals)
        if 'room_id' in vals or 'screen_type' in vals:
            self._ensure_address()
        return result

    def _ensure_address(self):
        """Give an address to the screens whose page has none."""
        self.filtered(lambda screen: screen.screen_type == 'room').room_id._ensure_screen_token()
        for screen in self.filtered(lambda s: s.screen_type in OWN_PAGE_TYPES and not s.token):
            screen.token = secrets.token_urlsafe(TOKEN_BYTES)

    def action_renew_token(self):
        """Give the page a new address; the previous one stops working."""
        self.ensure_one()
        if self.screen_type in OWN_PAGE_TYPES:
            self.token = secrets.token_urlsafe(TOKEN_BYTES)

    def action_reload(self):
        self._send_command('reload')

    def action_reboot(self):
        self._send_command('reboot')

    def action_screenshot(self):
        self._send_command('screenshot')

    def _send_command(self, command):
        self.check_access('read')
        now = fields.Datetime.now()
        values = {'command': command, 'command_date': now}
        if command == 'screenshot':
            values['screenshot_requested'] = now
        # sudo: the whole team may restart a screen, only some may configure it.
        self.sudo().write(values)

    def _get_address(self):
        """Return what the device shows: a path on this site for one of our
        pages, a full address otherwise, or an empty string."""
        self.ensure_one()
        if self.screen_type == 'url':
            return self.url or ''
        token = self.room_id.screen_token if self.screen_type == 'room' else self.token
        return '/ecran/%s' % token if token else ''

    # What the pages show. ``now`` is a naive UTC datetime, ``tz`` the time zone
    # of the funeral home.

    # Every event is shown, whether or not the obituary is published or
    # announces it (choice of Kevin, 20 December 2026).

    def _get_days_domain(self, now, tz, days):
        """Events of today and of the next days, ``days`` in all."""
        self.ensure_one()
        today = pytz.utc.localize(now).astimezone(tz).date()
        start, end = (
            tz.localize(datetime.combine(day, time.min)).astimezone(pytz.utc).replace(tzinfo=None)
            for day in (today, today + timedelta(days=days)))
        domain = Domain('state', '=', 'confirmed') & Domain('case_id.is_deceased', '=', True) \
            & Domain('date_start', '<', end) \
            & (Domain('date_end', '>=', start) | (Domain('date_end', '=', False) & Domain('date_start', '>=', start)))
        if not self.show_operations:
            domain &= Domain('event_type', 'not in', OPERATION_EVENT_TYPES)
        return domain

    def _get_upcoming_bookings(self, now, tz):
        """The events of the next days which are not over."""
        domain = self._get_days_domain(now, tz, self.upcoming_days) \
            & (Domain('date_end', '>=', now) | Domain('date_end', '=', False))
        if self.location_id:
            domain &= Domain('location_id', '=', self.location_id.id)
        return self.env['ofunero.room.booking'].search(domain, order='date_start, id')

    def _get_door_booking(self, now):
        """The booking of the room at ``now``, with the delays of its screen."""
        self.ensure_one()
        Booking = self.env['ofunero.room.booking']
        booking = self.room_id._get_current_booking(now) if self.room_id else Booking
        if not booking.case_id.is_deceased:
            return Booking
        if booking.event_type in OPERATION_EVENT_TYPES and not self.show_operations:
            return Booking
        return booking

    def _get_kiosk_bookings(self, now, tz):
        """The events of today, over or not: visitors write to their families."""
        domain = self._get_days_domain(now, tz, 1)
        if self.room_id:
            domain &= Domain('room_id', '=', self.room_id.id)
        return self.env['ofunero.room.booking'].search(domain, order='date_start, id')

    def _store_screenshot(self, key, image):
        """Keep the capture sent by the device of ``key``, if one was asked."""
        screen = self.search([
            ('key_hash', '=', self._hash_key(key)),
            ('state', '=', 'paired'),
            ('screenshot_requested', '>=', fields.Datetime.now() - COMMAND_LIFETIME),
        ], limit=1)
        if not screen or len(image) > MAX_SCREENSHOT_BYTES or not image.startswith(JPEG_SIGNATURE):
            return False
        screen.write({
            'screenshot': BinaryBytes(image),
            'screenshot_date': fields.Datetime.now(),
            'screenshot_requested': False,
        })
        return True

    @api.model
    def _hash_key(self, key):
        return hashlib.sha256(key.encode()).hexdigest()

    def _new_pairing_code(self):
        while True:
            code = '%06d' % secrets.randbelow(10 ** 6)
            if not self.search_count([('state', '=', 'pending'), ('pairing_code', '=', code)], limit=1):
                return code

    @api.model
    def _register_contact(self, key, page_state):
        """Note the call of the device of ``key`` and return what to answer."""
        now = fields.Datetime.now()
        key_hash = self._hash_key(key)
        screen = self.search([('key_hash', '=', key_hash)], limit=1)
        if not screen:
            self._remove_abandoned_screens()
            if self.search_count([('state', '=', 'pending')]) >= MAX_PENDING_SCREENS:
                return {'error': 'full'}
            screen = self.create({'key_hash': key_hash})
        values = {'last_seen': now, 'page_state': page_state}
        if screen.state == 'pending':
            if not screen.pairing_code or screen.pairing_date < now - PAIRING_LIFETIME:
                values.update(pairing_code=self._new_pairing_code(), pairing_date=now)
            screen.write(values)
            return {'code': screen.pairing_code}
        command = ''
        if screen.command and screen.command_date >= now - COMMAND_LIFETIME:
            command = screen.command
        screen.write(dict(values, command=False, command_date=False))
        return {'url': screen._get_address(), 'command': command}

    @api.autovacuum
    def _remove_abandoned_screens(self):
        """Remove the devices which called but were never paired."""
        self.search([
            ('state', '=', 'pending'),
            ('last_seen', '<', fields.Datetime.now() - PAIRING_LIFETIME),
        ]).unlink()
