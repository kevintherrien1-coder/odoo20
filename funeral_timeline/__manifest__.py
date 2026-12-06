# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
{
    'name': 'Ligne du temps du dossier funéraire',
    'version': '20.0.1.0.0',
    'category': 'Services/Project',
    'summary': "Ligne du temps (OCA) pour les tâches du dossier, les salles et l'horaire du personnel",
    'description': """
Ligne du temps du dossier funéraire
===================================
Pont vers la vue « Ligne du temps » de l'OCA (``web_timeline``, ``project_timeline``,
dans ``oca/``), à la place du Gantt d'Enterprise :

- tâches du dossier : début prévu à la création de la tâche, fin prévue à
  l'échéance (et qui la suit tant qu'on ne l'a pas changée) ;
- réservations par salle (tableau de la semaine), glisser pour déplacer ;
- postes du personnel et des véhicules par employé.

Module AGPL-3 comme les modules OCA dont il dépend ; aucun autre module Ofunero
n'en dépend.
    """,
    'author': 'Ofunero',
    'depends': ['project_timeline', 'funeral_project', 'funeral_staffing'],
    'data': [
        'views/project_task_views.xml',
        'views/ofunero_room_booking_views.xml',
        'views/ofunero_shift_views.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
    'license': 'AGPL-3',
    'uninstall_hook': 'uninstall_hook',
}
