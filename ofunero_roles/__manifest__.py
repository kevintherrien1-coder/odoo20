{
    'name': 'Rôles et menus Ofunero',
    'version': '20.0.1.8.0',
    'category': 'Services',
    'summary': "Trois rôles (Employé, Conseiller, Direction) et quatre apps simples : Ma journée, Familles, Fidéicommis, Réglages du salon",
    'description': """
Rôles et menus Ofunero
======================
- Rôles : Employé (journée, transferts, horaire), Conseiller (+ familles,
  contrats), Direction (+ fidéicommis, réglages, comptabilité complète, apps Odoo
  standards).
- « Opérations » devient « Ma journée », première app : chaque employé arrive
  sur son tableau du jour.
- « Familles » regroupe dossiers, contrats, salles, préarrangements, condoléances
  et archives, du plus au moins utilisé.
- « Réglages du salon » regroupe ce qui se paramètre une fois : forfaits,
  salles, lieux, personnel, rôles, véhicules, démarches, rencontre, formulaires.
- Discussion, To-do, Contacts, Ventes, Tableaux de bord, Projet, Site Web et
  Employés : Direction seulement. Apps et Tests : administrateurs seulement.
- Contrat : le bon de commande vu comme un contrat funéraire (signature, services
  et biens), sans livraison, facturation par ligne ni projet.
    """,
    'author': 'Ofunero',
    'depends': [
        'account',
        'funeral_staffing',
        'funeral_trust',
        'funeral_meeting',
        'funeral_forms',
        'funeral_condolences',
        'sale_management',
        'sale_stock',
        'funeral_contract_sign',
        'funeral_screen',
        # The contract form hides one button of each.
        'delivery',
        'website_sale',
    ],
    'data': [
        'security/ofunero_roles_groups.xml',
        'security/ir.access.csv',
        'security/ofunero_roles_access.xml',
        'views/sale_order_contract_views.xml',
        'views/ofunero_funeral_case_views.xml',
        'views/ofunero_roles_menus.xml',
    ],
    'uninstall_hook': 'uninstall_hook',
    'installable': True,
    'application': False,
    'auto_install': False,
    'license': 'LGPL-3',
}
