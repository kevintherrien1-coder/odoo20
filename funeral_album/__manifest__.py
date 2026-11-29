{
    'name': 'Album photo du défunt',
    'version': '20.0.1.0.0',
    'category': 'Website/Website',
    'summary': "Photos partagées par la famille dans l'album du défunt",
    'description': """
Album photo du défunt
=====================
Chaque défunt a un album. La famille y ajoute des photos à partir du portail,
même d'un téléphone, avec une légende ; le salon les gère aussi à partir de la
fiche du défunt. Les renseignements cachés des photos (position GPS, appareil)
sont retirés à l'ajout, et une copie en pleine résolution est conservée.
Les photos ne sont jamais publiques.
    """,
    'author': 'Maison Aurore',
    'website': 'https://www.maison-aurore.com',
    'depends': ['funeral_portal'],
    'data': [
        'security/ir.access.csv',
        'views/ofunero_album_photo_views.xml',
        'views/res_partner_views.xml',
        'views/portal_templates.xml',
    ],
    'assets': {
        'web.assets_frontend': [
            'funeral_album/static/src/scss/family_album.scss',
            'funeral_album/static/src/interactions/album_upload.js',
        ],
    },
    'installable': True,
    'application': False,
    'auto_install': False,
    'license': 'LGPL-3',
}
