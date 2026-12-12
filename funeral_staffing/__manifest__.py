{
    'name': 'Planning du personnel et des véhicules',
    'version': '20.0.1.3.5',
    'category': 'Services',
    'summary': "Postes à combler par rôle sur les opérations du dossier, employés et véhicules sans conflit",
    'description': """
Planning du personnel et des véhicules
======================================
- Rôles (Conseiller, Accueil, Porteur, Chauffeur...) donnés aux employés.
- Besoins par item du contrat : postes requis par rôle ou véhicule, avec
  l'arrivée avant et le départ après l'opération.
- Postes : créés à la réservation planifiée depuis une tâche du dossier, ou à
  la main sur la réservation ; ils suivent les heures de la réservation.
- Un employé ou un véhicule ne peut pas avoir deux postes en même temps.
- Menu « Horaire » : calendrier, « Mon horaire », postes à combler.
- Transferts : bouton « Transfert complété » (état Complété, date et auteur),
  « Rouvrir », filtres « À faire » (aujourd'hui et jours passés) et « En retard ».
- Menu « Tâches » : tâches de tous les dossiers, par assigné, pour les assigner.
- « Tableau du jour » : tâches et opérations (transferts, cérémonies) en une liste,
  une ligne par personne, postes à combler, rappels des dossiers et retards.
    """,
    'author': 'Ofunero',
    'depends': ['funeral_project', 'hr', 'fleet', 'base_geolocalize'],
    'data': [
        'security/ir.access.csv',
        'data/ofunero_staff_role_data.xml',
        'views/ofunero_shift_views.xml',
        'views/ofunero_staff_role_views.xml',
        'views/hr_employee_views.xml',
        'views/product_template_views.xml',
        'views/ofunero_room_booking_views.xml',
        'views/project_task_views.xml',
        'views/ofunero_work_item_views.xml',
        'views/funeral_staffing_menus.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
    'license': 'LGPL-3',
}
