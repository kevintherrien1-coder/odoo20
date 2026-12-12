{
    'name': 'Tâches assistées du dossier',
    'version': '20.0.1.2.0',
    'category': 'Services/Project',
    'summary': "Les tâches du dossier font le travail : un bouton par étape, cochée toute seule",
    'description': """
Tâches assistées du dossier
===========================
Une sous-tâche d'un modèle de tâche peut nommer une étape assistée. La tâche montre
alors « Prochaine étape » avec un bouton qui fait le travail, et l'étape se coche
d'elle-même quand c'est fait :

- Faire remplir la déclaration de décès : invite le responsable de la famille à son
  espace et lui envoie le lien direct vers le questionnaire ; faite quand la famille
  l'a soumise (le salon reçoit déjà un rappel « Déclaration de décès à valider »).
- Vérifier et valider la déclaration : ouvre la déclaration ; faite à la validation.
- Transmettre au Directeur de l'état civil : ajoute le formulaire « Déclaration de
  décès » au dossier ; faite quand il est marqué remis ou transmis.
- Donner accès à l'espace famille : invite le responsable ; faite dès l'invitation.
- Fixer la rencontre : date et heure, inscrite au dossier et dans Ma journée.
- Envoyer le récapitulatif des services : courriel au responsable avec l'exposition,
  la cérémonie et leurs lieux ; faite à l'envoi.

La tâche principale se ferme quand toutes ses sous-tâches sont fermées.
    """,
    'author': 'Ofunero',
    'depends': ['funeral_staffing', 'funeral_portal', 'funeral_forms', 'funeral_meeting'],
    'data': [
        'security/ir.access.csv',
        'data/ir_cron_data.xml',
        'data/mail_template_data.xml',
        'views/ofunero_assist_meeting_wizard_views.xml',
        'views/project_task_views.xml',
        'views/ofunero_work_item_views.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
    'license': 'LGPL-3',
}
