{
    'name': 'Rencontre avec la famille',
    'version': '20.0.1.0.0',
    'category': 'Sales/CRM',
    'summary': "Écrans guidés de la rencontre au décès et de la rencontre de préarrangement",
    'description': """
Rencontre avec la famille
=========================
Deux écrans guidés sur le dossier funéraire, pour un conseiller qui ne connaît
pas encore tout le domaine :

- rencontre au décès : volontés, identité, déclaration de décès, disposition,
  hommage, avis, contrat, ce qu'on remet avant que la famille parte ;
- rencontre de préarrangement : pour qui, volontés, forfait, registre de l'OPC,
  lieu de signature, fidéicommis, copie au tiers, signature.

Les sections suivent l'ordre de la rencontre, avec une explication courte des
termes. Ce qui est obligatoire et manque reste affiché en haut. « Terminer la
rencontre » passe le dossier à l'étape Arrangements et crée une activité pour
ce qui reste à compléter. Une liste « à ne pas oublier » est tenue par le salon.
    """,
    'author': 'Ofunero',
    'depends': ['funeral_family', 'funeral_room', 'funeral_trust'],
    'data': [
        'security/ir.access.csv',
        'data/ofunero_meeting_item_data.xml',
        'views/ofunero_meeting_item_views.xml',
        'views/ofunero_funeral_case_meeting_views.xml',
        'views/ofunero_funeral_case_views.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
    'license': 'LGPL-3',
}
