"""The address a screen device calls, every 30 seconds, without signing in."""

import base64
import binascii

from odoo import http
from odoo.http import request

from odoo.addons.funeral_screen.models.ofunero_screen import PAGE_STATES

# The device makes up its key; a short one could be guessed.
KEY_MIN_LENGTH = 32
KEY_MAX_LENGTH = 64
NO_STORE = {'Cache-Control': 'no-store'}
# A capture of 2 MiB, written in base64 in JSON.
MAX_UPLOAD_BYTES = 3 * 1024 * 1024


class ScreenDeviceController(http.Controller):

    # csrf=False: the caller is a program without session, and nothing is done
    # on behalf of a signed-in user.
    @http.route('/ecran/appareil', type='http', auth='public', methods=['POST'],
                csrf=False, sitemap=False, save_session=False)
    def screen_device(self, **kwargs):
        data, key = self._read_device_call()
        if not key:
            return request.make_json_response({'error': 'key'}, headers=NO_STORE, status=400)
        page_state = data.get('page') if data.get('page') in PAGE_STATES else False
        # sudo: the device is not signed in; its secret key only reaches its own screen.
        answer = request.env['ofunero.screen'].sudo()._register_contact(key, page_state)
        return request.make_json_response(answer, headers=NO_STORE)

    # csrf=False: as above.
    @http.route('/ecran/appareil/capture', type='http', auth='public', methods=['POST'],
                csrf=False, sitemap=False, save_session=False, max_content_length=MAX_UPLOAD_BYTES)
    def screen_device_screenshot(self, **kwargs):
        data, key = self._read_device_call()
        try:
            image = base64.b64decode(data.get('image') or '', validate=True)
        except (binascii.Error, TypeError, ValueError):
            image = b''
        # sudo: as above, and only a capture which was asked for is kept.
        stored = bool(key) and request.env['ofunero.screen'].sudo()._store_screenshot(key, image)
        return request.make_json_response(
            {'stored': stored}, headers=NO_STORE, status=200 if stored else 400)

    def _read_device_call(self):
        """Return the JSON of the call, and the key of the device if valid."""
        try:
            data = request.get_json_data()
        except ValueError:
            data = None
        if not isinstance(data, dict):
            data = {}
        key = data.get('key')
        if not isinstance(key, str) or not KEY_MIN_LENGTH <= len(key) <= KEY_MAX_LENGTH:
            key = None
        return data, key
