{
    'name': 'Réservation des salles',
    'version': '20.0.2.0.0',
    'category': 'Services',
    'summary': 'Réserver les salles du salon et annoncer les rassemblements sur l\'avis de décès',
    'description': """
Réservation des salles
======================
Salles (adresse, capacité, temps de préparation) et réservations affichées dans
un calendrier. Une réservation porte sur une salle ou sur un lieu externe
(église, cimetière). Elle est refusée si elle chevauche une autre réservation
de la même salle, temps de préparation compris. Les réservations cochées
« Afficher sur l'avis de décès » paraissent sur la page publique du défunt.
    """,
    'author': 'Maison Aurore',
    'website': 'https://www.maison-aurore.com',
    'depends': ['funeral_deceased'],
    'data': [
        'security/ir.access.csv',
        'views/ofunero_room_booking_views.xml',
        'views/ofunero_room_views.xml',
        'views/res_partner_views.xml',
        'views/funeral_room_menus.xml',
        'views/obituary_templates.xml',
    ],
    'assets': {
        'web.assets_frontend': [
            'funeral_room/static/src/scss/obituary_bookings.scss',
        ],
    },
    'installable': True,
    'application': False,
    'auto_install': False,
    'license': 'LGPL-3',
}
