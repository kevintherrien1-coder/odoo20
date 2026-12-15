{
    'name': 'Dossier funéraire',
    'version': '20.0.2.3.0',
    'category': 'Sales/CRM',
    'summary': "Dossier funéraire : personne, étapes, contrat, achats et avis de décès",
    'description': """
Dossier funéraire
=================
Un dossier par personne (``ofunero.funeral.case``), ouvert dès la fin de vie :

- identité de la personne gardée sur le contact (prénoms, nom, nom usuel,
  naissance, décès) et modifiée depuis le dossier ;
- étapes : fin de vie, premier appel, arrangements, service, disposition,
  clôturé ;
- contrat (``sale.order``) au nom du répondant, achats (``purchase.order``) ;
- avis de décès publié sur ``/avis-de-deces/<slug>-<id du dossier>``.

La fiche contact reste standard ; une personne décédée est retirée des envois
courriel (liste d'exclusion).

Un nouveau contact est en français (fr_CA, si cette langue est active) : la
langue par défaut de la base ne l'emporte plus, et les factures et courriels
partent en français.
    """,
    'author': 'Maison Aurore',
    'website': 'https://www.maison-aurore.com',
    'depends': ['website', 'sale', 'purchase'],
    'data': [
        'security/ir.access.csv',
        'data/ir_sequence_data.xml',
        'views/ofunero_funeral_case_views.xml',
        'views/res_partner_views.xml',
        'views/sale_order_views.xml',
        'views/purchase_order_views.xml',
        'views/obituary_templates.xml',
        'views/private_page_templates.xml',
    ],
    'assets': {
        'web.assets_frontend': [
            'funeral_deceased/static/src/scss/obituary.scss',
            'funeral_deceased/static/src/interactions/obituary_tools.js',
        ],
    },
    'post_init_hook': '_post_init_hook',
    'installable': True,
    'application': False,
    'auto_install': False,
    'license': 'LGPL-3',
}
