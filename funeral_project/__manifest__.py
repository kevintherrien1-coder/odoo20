{
    'name': 'Tâches du dossier funéraire',
    'version': '20.0.1.2.1',
    'category': 'Services/Project',
    'summary': "Tâches créées par les items du contrat, liées au dossier, et réservations à planifier",
    'description': """
Tâches du dossier funéraire
===========================
Repose sur l'app Projet (Community) et ``sale_project`` :

- un item de service réglé sur « Projet et tâche » avec un modèle de tâche crée,
  à la confirmation du contrat, une tâche (et ses sous-tâches) dans le projet du
  dossier ;
- le projet porte le numéro et le nom du dossier, et y est lié (bouton
  « Tâches » sur le dossier) ;
- préarrangement : rien n'est créé à la signature, seulement à « Convertir au
  décès » ;
- un modèle de tâche peut demander une réservation (exposition, cérémonie...) :
  la tâche montre alors « Planifier la réservation », qui ouvre la réservation
  avec le dossier et le type déjà remplis.
    """,
    'author': 'Ofunero',
    'depends': ['funeral_prearrangement', 'funeral_room', 'sale_project'],
    'data': [
        'security/res_groups_data.xml',
        'views/project_task_views.xml',
        'views/project_project_views.xml',
        'views/ofunero_funeral_case_views.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
    'license': 'LGPL-3',
}
