{
    'name': 'Rôles et menus Ofunero',
    'version': '20.0.1.0.0',
    'category': 'Services',
    'summary': "Trois rôles (Employé, Conseiller, Direction) et quatre apps simples : Ma journée, Familles, Fidéicommis, Réglages du salon",
    'description': """
Rôles et menus Ofunero
======================
- Rôles : Employé (journée, transferts, horaire), Conseiller (+ familles,
  contrats), Direction (+ fidéicommis, réglages, apps Odoo standards).
- « Opérations » devient « Ma journée », première app : chaque employé arrive
  sur son tableau du jour.
- « Familles » regroupe dossiers, préarrangements, contrats et condoléances.
- « Réglages du salon » regroupe ce qui se paramètre une fois : forfaits,
  salles, lieux, personnel, rôles, véhicules, démarches, rencontre, formulaires.
- Discussion, To-do, Contacts, Ventes, Tableaux de bord, Projet, Site Web et
  Employés : Direction seulement. Apps et Tests : administrateurs seulement.
    """,
    'author': 'Ofunero',
    'depends': [
        'funeral_staffing',
        'funeral_trust',
        'funeral_meeting',
        'funeral_forms',
        'funeral_condolences',
        'sale_management',
    ],
    'data': [
        'security/ofunero_roles_groups.xml',
        'views/ofunero_roles_menus.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
    'license': 'LGPL-3',
}
