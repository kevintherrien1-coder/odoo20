{
    'name': 'Réservation des salles',
    'version': '20.0.4.3.1',
    'category': 'Services',
    'summary': 'Réserver les salles du salon et annoncer les rassemblements sur l\'avis de décès',
    'description': """
Réservation des salles
======================
Un lieu (salon funéraire, église, cimetière) est un contact qui regroupe des
salles. Une réservation porte sur un lieu et, au besoin, sur une de ses salles.
Elle est refusée si elle chevauche une autre réservation de la même salle,
temps de préparation compris. Les réservations cochées « Afficher sur l'avis de
décès » paraissent sur la page publique du défunt. Une réservation est aussi une
opération du dossier funéraire (transfert, préparation, exposition, cérémonie,
disposition), listée dans l'onglet « Services » ; le lieu y est facultatif. Les dessertes indiquent quels
fournisseurs livrent à un lieu, avec leurs frais et leur délai.
    """,
    'author': 'Maison Aurore',
    'website': 'https://www.maison-aurore.com',
    'depends': ['funeral_deceased'],
    'data': [
        'security/ir.access.csv',
        'data/ir_cron_data.xml',
        'views/ofunero_room_booking_views.xml',
        'views/ofunero_room_views.xml',
        'views/ofunero_delivery_service_views.xml',
        'views/res_partner_views.xml',
        'wizard/ofunero_room_slot_finder_views.xml',
        'views/ofunero_funeral_case_views.xml',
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
