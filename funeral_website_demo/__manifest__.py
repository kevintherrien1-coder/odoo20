{
    'name': 'Site de démonstration : maison funéraire',
    'version': '20.0.1.0.0',
    'category': 'Website/Website',
    'summary': "Thème et pages d'une maison funéraire fictive, vitrine d'Ofunero",
    'description': """
Site de démonstration d'une maison funéraire
============================================
Maison funéraire fictive « Les Trois-Saules », pour montrer Ofunero aux clients :

- logo, couleurs et polices sobres (mêmes teintes que la page d'avis de décès) ;
- accueil avec les derniers avis publiés ;
- liste des avis de décès ``/avis-de-deces`` (recherche par nom) ;
- services : funérailles, crémation, préarrangements ;
- à propos et nous joindre (formulaire envoyé au courriel de la société).

À installer dans une base de démonstration ; jamais dans celle d'Ofunero.
    """,
    'author': 'Ofunero',
    'depends': ['funeral_deceased'],
    'data': [
        'views/layout_templates.xml',
        'views/page_templates.xml',
        'data/website_data.xml',
    ],
    'assets': {
        'web.assets_frontend': [
            'funeral_website_demo/static/src/scss/funeral_website_demo.scss',
        ],
    },
    'installable': True,
    'application': False,
    'auto_install': False,
    'license': 'LGPL-3',
}
