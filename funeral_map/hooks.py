# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

OSM_TILE_URL = 'https://tile.openstreetmap.org/{z}/{x}/{y}.png'


def post_init_hook(env):
    """web_leaflet_lib only fills the tile address on demo databases: without
    one, the map is grey. OpenStreetMap is fine to try; production should use a
    tile provider (system parameter leaflet.tile_url).
    """
    params = env['ir.config_parameter'].sudo()
    if params.get_str('leaflet.tile_url') in (None, '', 'False'):
        params.set_str('leaflet.tile_url', OSM_TILE_URL)
