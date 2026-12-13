{
    'name': 'Écran de salle',
    'version': '20.0.1.2.0',
    'category': 'Website/Website',
    'summary': "Diaporama de l'album du défunt sur l'écran d'une salle réservée",
    'description': """
Écran de salle
==============
Chaque salle peut recevoir une adresse secrète, à ouvrir en plein écran sur un
Raspberry Pi ou une tablette. Pendant une réservation, de quelques minutes avant
le début à quelques minutes après la fin, l'écran montre l'album du défunt ; le
reste du temps, le nom du salon et de la salle. La page s'actualise seule.
L'adresse se remplace ou se désactive en tout temps.

Un Raspberry Pi (dossier pi/room_screen) se jumelle par un code : on choisit
alors dans Odoo la salle qu'il affiche, on voit s'il est en ligne et on peut le
recharger ou le redémarrer. Guide d'installation :
docs/ecran-de-salle.md.
    """,
    'author': 'Maison Aurore',
    'website': 'https://www.maison-aurore.com',
    'depends': ['funeral_album', 'funeral_room'],
    'data': [
        'security/funeral_screen_groups.xml',
        'security/ir.access.csv',
        'views/ofunero_room_views.xml',
        'views/ofunero_room_booking_views.xml',
        'views/screen_templates.xml',
        'wizard/ofunero_screen_pair_views.xml',
        'views/ofunero_screen_views.xml',
    ],
    'assets': {
        'web.assets_frontend': [
            'funeral_screen/static/src/screen/room_screen.js',
            'funeral_screen/static/src/screen/room_screen.scss',
        ],
    },
    'installable': True,
    'application': False,
    'auto_install': False,
    'license': 'LGPL-3',
}
