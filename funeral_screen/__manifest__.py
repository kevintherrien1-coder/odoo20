{
    'name': 'Écrans du salon',
    'version': '20.0.1.7.0',
    'category': 'Website/Website',
    'summary': "Écrans du salon : salle, porte, accueil, prochains décès et borne de messages",
    'description': """
Écrans du salon
===============
Cinq types d'écran, chacun avec son adresse secrète :

- dans la salle : l'album du défunt pendant la réservation ;
- à l'accueil : images promotionnelles, avec ordre, durée et dates ;
- prochains décès : événements des prochains jours, avec photo, salle et heures ;
- devant la salle : photo et heures du défunt exposé ;
- borne : message de sympathie écrit avec un clavier branché, modéré comme ceux du site.

Sans rien à montrer, un écran affiche l'accueil du salon (logo, image, message).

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
    'depends': ['funeral_album', 'funeral_condolences', 'funeral_room'],
    'data': [
        'security/funeral_screen_groups.xml',
        'security/ir.access.csv',
        'views/ofunero_room_views.xml',
        'views/ofunero_room_booking_views.xml',
        'views/screen_templates.xml',
        'wizard/ofunero_screen_pair_views.xml',
        'wizard/ofunero_screen_welcome_views.xml',
        'views/ofunero_screen_image_views.xml',
        'views/ofunero_screen_views.xml',
    ],
    'assets': {
        'web.assets_frontend': [
            'funeral_screen/static/src/screen/promo_loop.js',
            'funeral_screen/static/src/screen/screen_page.js',
            'funeral_screen/static/src/screen/room_screen.js',
            'funeral_screen/static/src/screen/promo_screen.js',
            'funeral_screen/static/src/screen/upcoming_screen.js',
            'funeral_screen/static/src/screen/door_screen.js',
            'funeral_screen/static/src/screen/kiosk_screen.js',
            'funeral_screen/static/src/screen/room_screen.scss',
            'funeral_screen/static/src/screen/other_screens.scss',
            'funeral_screen/static/src/screen/kiosk_screen.scss',
        ],
    },
    'installable': True,
    'application': False,
    'auto_install': False,
    'license': 'LGPL-3',
}
