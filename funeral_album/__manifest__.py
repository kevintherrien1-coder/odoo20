{
    'name': 'Album photo du défunt',
    'version': '20.0.1.4.0',
    'category': 'Website/Website',
    'summary': "Photos partagées par la famille dans l'album du défunt",
    'description': """
Album photo du défunt
=====================
Chaque défunt a un album. La famille y ajoute des photos à partir du portail,
même d'un téléphone, avec une légende ; le salon les gère aussi à partir de la
fiche du défunt. Les renseignements cachés des photos (position GPS, appareil)
sont retirés à l'ajout, et une copie en pleine résolution est conservée. Le
responsable change l'ordre des photos ; une photo se recadre, se pivote et se
retourne, puis l'original peut être rétabli.
Les photos sont masquées au public, sauf celles que le responsable ou le salon
choisit pour l'avis de décès. Un diaporama plein écran sert à la famille et à
l'écran d'une salle.
    """,
    'author': 'Maison Aurore',
    'website': 'https://www.maison-aurore.com',
    'depends': ['funeral_condolences', 'funeral_portal', 'partner_image_editor'],
    'data': [
        'security/ir.access.csv',
        'views/ofunero_album_photo_views.xml',
        'views/ofunero_funeral_case_views.xml',
        'views/portal_templates.xml',
        'views/slideshow_templates.xml',
        'views/obituary_templates.xml',
    ],
    'assets': {
        'web.assets_frontend': [
            'funeral_album/static/src/scss/family_album.scss',
            'funeral_album/static/src/interactions/album_manage.js',
            'funeral_album/static/src/interactions/album_upload.js',
            'funeral_album/static/src/slideshow/slideshow.js',
            'funeral_album/static/src/slideshow/slideshow.scss',
        ],
        # Loaded when a photo is edited for the first time.
        'funeral_album.assets_editor': [
            'partner_image_editor/static/src/image_editor/background_remover.js',
            'partner_image_editor/static/src/image_editor/image_composer.js',
            'partner_image_editor/static/src/image_editor/image_editor_dialog.js',
            'partner_image_editor/static/src/image_editor/image_editor_dialog.scss',
            'partner_image_editor/static/src/image_editor/image_editor_dialog.xml',
            'funeral_album/static/src/editor/album_editor.js',
        ],
    },
    'installable': True,
    'application': False,
    'auto_install': False,
    'license': 'LGPL-3',
}
