{
    'name': 'Site vitrine Ofunero',
    'version': '20.0.1.0.0',
    'category': 'Website/Website',
    'summary': "Site d'Ofunero : services offerts aux maisons funéraires et demande de démo",
    'description': """
Site vitrine Ofunero
====================
Pages publiques qui présentent les services d'Ofunero aux maisons funéraires :

- accueil (proposition de valeur et problèmes réglés) ;
- services (plateforme, avis de décès, espace famille, boutique de sympathie,
  marketing numérique, implantation) ;
- pourquoi Ofunero ;
- demande de démo, qui crée une piste dans le CRM.

À installer dans la base d'Ofunero, pas dans celle d'une maison funéraire.
    """,
    'author': 'Ofunero',
    'depends': ['website_crm'],
    'data': [
        'views/ofunero_website_templates.xml',
        'data/website_page_data.xml',
        'data/website_menu_data.xml',
    ],
    'assets': {
        'web.assets_frontend': [
            'ofunero_website/static/src/scss/ofunero_website.scss',
        ],
    },
    'installable': True,
    'application': False,
    'auto_install': False,
    'license': 'LGPL-3',
}
