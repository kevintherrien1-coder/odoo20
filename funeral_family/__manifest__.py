{
    'name': 'Famille du défunt',
    'version': '20.0.2.0.0',
    'category': 'Sales/CRM',
    'summary': "Famille et proches du dossier, démarches et déclaration de décès",
    'description': """
Famille du défunt
=================
Tient pour chaque dossier funéraire :

- une seule liste de proches : nommés dans l'avis (nom, lien, ordre) et, pour
  ceux qui ont un accès au portail famille, un contact et un rôle ;
- les renseignements de la déclaration de décès, validés par le salon ;
- les démarches après le décès déjà faites, d'après une liste tenue par le salon.
    """,
    'author': 'Maison Aurore',
    'website': 'https://www.maison-aurore.com',
    'depends': ['funeral_deceased'],
    'data': [
        'security/ir.access.csv',
        'data/ofunero_family_step_data.xml',
        'views/ofunero_death_declaration_views.xml',
        'views/ofunero_family_step_views.xml',
        'views/ofunero_funeral_case_views.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
    'license': 'LGPL-3',
}
