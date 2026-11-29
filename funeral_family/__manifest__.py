{
    'name': 'Famille du défunt',
    'version': '20.0.1.4.0',
    'category': 'Sales/CRM',
    'summary': "Famille du défunt : accès au portail, proches de l'avis et déclaration de décès",
    'description': """
Famille du défunt
=================
Ajoute aux contacts le prénom, le nom de famille et le nom à la naissance, et
tient pour chaque défunt :

- les accès : des contacts reliés au défunt avec leur rôle dans le portail
  famille, ni enfants du défunt ni marqués comme défunts du salon ;
- les proches à nommer dans l'avis de décès (nom, lien), sans contact ;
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
        'views/res_partner_views.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
    'license': 'LGPL-3',
}
