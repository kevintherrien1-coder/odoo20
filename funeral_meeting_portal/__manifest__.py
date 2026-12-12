{
    'name': 'Rencontre famille : invitations à l\'espace famille',
    'version': '20.0.1.2.0',
    'category': 'Website/Website',
    'summary': "Modèles d'invitation qui confirment la rencontre avec la famille",
    'description': """
Invitations liées à la rencontre
================================
Deux modèles de courriel proposés dans « Inviter la famille », en plus de
l'invitation habituelle :

- invitation + confirmation de la rencontre (date, heure, lieu et conseiller) ;
- invitation + documents à apporter à la rencontre.

Le bloc de la rencontre ne paraît que si la date est fixée. Les modèles se
modifient dans Paramètres > Technique > Modèles de courriel.
    """,
    'author': 'Ofunero',
    'depends': ['funeral_meeting', 'funeral_portal'],
    'data': [
        'data/mail_template_data.xml',
    ],
    'installable': True,
    'application': False,
    # Link module: installed with the meeting screens and the family portal.
    'auto_install': True,
    'license': 'LGPL-3',
}
