# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
{
    'name': 'Carte des transports',
    'version': '20.0.1.0.0',
    'category': 'Services/Project',
    'summary': "Carte (OpenStreetMap, OCA) des transferts et des opérations du jour",
    'description': """
Carte des transports
====================
Pont vers la vue carte de l'OCA (``web_view_leaflet_map``, dans ``oca/``), à la
place de la vue Map d'Enterprise :

- menu Opérations > Transports > Carte du jour : les transferts du jour sur la
  carte, au lieu de prise en charge ;
- la bulle d'un point montre le défunt, l'heure, le lieu, le véhicule et
  l'équipe, avec le lien « Itinéraire » (Google Maps).

La position des lieux vient de ``base_geolocalize`` (voir ``funeral_staffing``).
En production, mettre l'adresse d'un fournisseur de fonds de carte dans le
paramètre système ``leaflet.tile_url`` (MapTiler, Stadia...) : les serveurs
d'OpenStreetMap ne sont pas faits pour un service commercial.

Module AGPL-3 comme les modules OCA dont il dépend ; aucun autre module Ofunero
n'en dépend.
    """,
    'author': 'Ofunero',
    'depends': ['web_view_leaflet_map', 'funeral_staffing'],
    'data': [
        'views/ofunero_room_booking_views.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'funeral_map/static/src/**/*',
        ],
    },
    'installable': True,
    'application': False,
    'auto_install': False,
    'license': 'AGPL-3',
    'post_init_hook': 'post_init_hook',
}
