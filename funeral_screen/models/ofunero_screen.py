"""The devices (Raspberry Pi) which show the screens.

A new device calls with a secret key it made up, and gets a pairing code to
show. Once a manager has typed that code, the device gets, at each call, the
address to show and the command waiting for it.
"""

import hashlib
import secrets
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import ValidationError
from odoo.tools.binary import BinaryBytes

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


class OfuneroScreen(models.Model):
    _name = 'ofunero.screen'
    _description = 'Écran'
    _order = 'name, id'

    name = fields.Char(string='Nom', required=True, default='Nouvel écran')
    room_id = fields.Many2one('ofunero.room', string='Salle', ondelete='set null', index=True)
    url = fields.Char(
        string='Adresse libre', help="Page affichée quand aucune salle n'est choisie.")
    state = fields.Selection(
        [('pending', 'En attente de jumelage'), ('paired', 'Jumelé')],
        default='pending', required=True, readonly=True, copy=False)
    # Only the hash of the key of the device is kept.
    key_hash = fields.Char(required=True, readonly=True, copy=False, groups='base.group_system')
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
        [('online', 'En ligne'), ('silent', 'Page figée'), ('offline', 'Hors ligne')],
        string='Statut', compute='_compute_status')

    _unique_key_hash = models.Constraint('UNIQUE (key_hash)', "Cet appareil existe déjà.")

    @api.depends('last_seen', 'page_state')
    def _compute_status(self):
        limit = fields.Datetime.now() - ONLINE_DELAY
        for screen in self:
            if not screen.last_seen or screen.last_seen < limit:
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
        screens.room_id._ensure_screen_token()
        return screens

    def write(self, vals):
        result = super().write(vals)
        if vals.get('room_id'):
            self.room_id._ensure_screen_token()
        return result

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
        """Return what the device shows: a path on this site for a room, a full
        address otherwise, or an empty string."""
        self.ensure_one()
        if self.room_id:
            token = self.room_id.screen_token
            return '/ecran/%s' % token if token else ''
        return self.url or ''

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
