{
    'name': 'Préarrangements funéraires',
    'version': '20.0.1.1.0',
    'category': 'Sales/Sales',
    'summary': "Forfaits, contrats d'arrangements préalables et demande en ligne",
    'description': """
Préarrangements funéraires
==========================
- Type d'item sur le produit : service, bien ou débours de tiers.
- Forfaits : modèles de devis offerts en préarrangement, avec options.
- Dossier funéraire de type « Préarrangement », converti au décès dans le même
  dossier (le contrat signé est joint au dossier en PDF).
- Contrat : totaux des services, des biens et des débours, montant à déposer en
  fidéicommis (au moins 90 % de toute somme perçue, taxes incluses), mentions
  obligatoires et formule de résolution (Loi sur les arrangements de services
  funéraires et de sépulture, RLRQ c. A-23.001, et son règlement d'application).
- Page publique ``/prearrangement`` : choix du forfait et des options, demande
  enregistrée en devis brouillon pour le conseiller.
    """,
    'author': 'Ofunero',
    'depends': ['funeral_deceased', 'sale_management'],
    'data': [
        'views/product_template_views.xml',
        'views/sale_order_template_views.xml',
        'views/sale_order_views.xml',
        'views/ofunero_funeral_case_views.xml',
        'report/sale_order_report_templates.xml',
        'views/website_templates.xml',
    ],
    'assets': {
        'web.assets_frontend': [
            'funeral_prearrangement/static/src/scss/prearrangement.scss',
        ],
    },
    'installable': True,
    'application': False,
    'auto_install': False,
    'license': 'LGPL-3',
}
