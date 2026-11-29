{
    'name': 'Famille du défunt',
    'version': '20.0.1.2.0',
    'category': 'Sales/CRM',
    'summary': "Proches du défunt : accès au portail famille et liste pour l'avis",
    'description': """
Famille du défunt
=================
Ajoute aux contacts le prénom, le nom de famille et le nom à la naissance, et
tient deux listes par défunt :

- les accès : des contacts reliés au défunt avec leur rôle dans le portail
  famille, ni enfants du défunt ni marqués comme défunts du salon ;
- les proches à nommer dans l'avis de décès (nom, lien), sans contact.
    """,
    'author': 'Maison Aurore',
    'website': 'https://www.maison-aurore.com',
    'depends': ['funeral_deceased'],
    'data': [
        'security/ir.access.csv',
        'views/res_partner_views.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
    'license': 'LGPL-3',
}
