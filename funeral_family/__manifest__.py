{
    'name': 'Famille du défunt',
    'version': '20.0.1.1.0',
    'category': 'Sales/CRM',
    'summary': 'Proches du défunt : liens familiaux et rôle dans le portail famille',
    'description': """
Famille du défunt
=================
Ajoute aux contacts le prénom, le nom de famille et le nom à la naissance, et
relie au défunt ses proches (conjoint, parents, enfants, etc.). Chaque lien
porte le rôle que le proche aura dans le portail famille. Un proche reste un
contact ordinaire : ni enfant du défunt, ni marqué comme défunt du salon.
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
