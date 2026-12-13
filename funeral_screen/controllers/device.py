"""The address a screen device calls, every 30 seconds, without signing in."""

from odoo import http
from odoo.http import request

from odoo.addons.funeral_screen.models.ofunero_screen import PAGE_STATES

# The device makes up its key; a short one could be guessed.
KEY_MIN_LENGTH = 32
KEY_MAX_LENGTH = 64
NO_STORE = {'Cache-Control': 'no-store'}


class ScreenDeviceController(http.Controller):

    # csrf=False: the caller is a program without session, and nothing is done
    # on behalf of a signed-in user.
    @http.route('/ecran/appareil', type='http', auth='public', methods=['POST'],
                csrf=False, sitemap=False, save_session=False)
    def screen_device(self, **kwargs):
        try:
            data = request.get_json_data()
        except ValueError:
            data = None
        if not isinstance(data, dict):
            data = {}
        key = data.get('key')
        if not isinstance(key, str) or not KEY_MIN_LENGTH <= len(key) <= KEY_MAX_LENGTH:
            return request.make_json_response({'error': 'key'}, headers=NO_STORE, status=400)
        page_state = data.get('page') if data.get('page') in PAGE_STATES else False
        # sudo: the device is not signed in; its secret key only reaches its own screen.
        answer = request.env['ofunero.screen'].sudo()._register_contact(key, page_state)
        return request.make_json_response(answer, headers=NO_STORE)
