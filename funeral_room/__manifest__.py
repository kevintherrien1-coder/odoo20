{
    'name': 'Réservation des salles',
    'version': '20.0.1.1.0',
    'category': 'Services',
    'summary': 'Réserver les salles du salon et voir lesquelles sont déjà prises',
    'description': """
Réservation des salles
======================
Salles (capacité, temps de préparation) et réservations affichées dans un
calendrier. Une réservation qui chevauche une autre réservation de la même
salle, temps de préparation compris, est refusée. Un événement funéraire qui
indique une salle la réserve automatiquement aux mêmes heures. Chaque
réservation peut porter un défunt et un type d'événement, et la fiche du
défunt ouvre le calendrier des salles.
    """,
    'author': 'Maison Aurore',
    'website': 'https://www.maison-aurore.com',
    'depends': ['funeral_events'],
    'data': [
        'security/ir.access.csv',
        'views/ofunero_room_booking_views.xml',
        'views/ofunero_room_views.xml',
        'views/ofunero_service_event_views.xml',
        'views/res_partner_views.xml',
        'views/funeral_room_menus.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
    'license': 'LGPL-3',
}
