{
    'name': 'Gestion des événements funéraires',
    'version': '20.0.1.1.0',
    'category': 'Sales/CRM',
    'summary': 'Événements funéraires liés à un défunt (exposition, funérailles, réception)',
    'description': """
Gestion des événements funéraires
=================================
Permet d'ajouter des événements (exposition, funérailles, réception, …)
à la fiche d'un défunt et de les afficher sur sa page d'avis de décès
publique.
    """,
    'author': 'Maison Aurore',
    'website': 'https://www.maison-aurore.com',
    'depends': ['funeral_deceased'],
    'data': [
        'security/ir.access.csv',
        'views/ofunero_service_event_views.xml',
        'views/res_partner_views.xml',
        'views/obituary_templates.xml',
    ],
    'assets': {
        'web.assets_frontend': [
            'funeral_events/static/src/scss/obituary_events.scss',
        ],
    },
    'installable': True,
    'application': False,
    'auto_install': False,
    'license': 'LGPL-3',
}
