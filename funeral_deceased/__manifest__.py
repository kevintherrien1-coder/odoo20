{
    'name': 'Gestion des défunts',
    'version': '20.0.1.2.0',
    'category': 'Sales/CRM',
    'summary': 'Gestion des personnes décédées : dates, lieux et avis de décès',
    'description': """
Gestion des défunts
===================
Ce module étend les contacts (res.partner) avec les informations nécessaires
à la gestion des personnes décédées :

- dates et lieux de naissance / décès ;
- avis de décès (texte) ;
- photo commémorative ;
- indicateur « défunt » utilisé par les autres modules funéraires.
    """,
    'author': 'Maison Aurore',
    'website': 'https://www.maison-aurore.com',
    'depends': ['website'],
    'data': [
        'views/res_partner_views.xml',
        'views/obituary_templates.xml',
        'views/private_page_templates.xml',
    ],
    'assets': {
        'web.assets_frontend': [
            'funeral_deceased/static/src/scss/obituary.scss',
            'funeral_deceased/static/src/interactions/obituary_tools.js',
        ],
    },
    'installable': True,
    'application': False,
    'auto_install': False,
    'license': 'LGPL-3',
}
