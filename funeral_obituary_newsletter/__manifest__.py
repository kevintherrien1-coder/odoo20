{
    'name': 'Infolettre des avis de décès',
    'version': '20.0.1.0.0',
    'category': 'Marketing/Email Marketing',
    'summary': "Envoi quotidien des nouveaux avis de décès à une liste d'envoi",
    'description': """
Infolettre des avis de décès
============================
Chaque jour, à l'heure choisie par le salon, une infolettre part à sa liste
d'envoi avec les avis de décès publiés depuis la dernière : une carte par
défunt (photo, nom, années, décès, bouton « Lire l'avis »). Aucun envoi s'il
n'y a aucun nouvel avis. Les désabonnements passent par le Marketing par
courriel d'Odoo.
    """,
    'author': 'Ofunero',
    'depends': ['funeral_deceased', 'mass_mailing'],
    'data': [
        'data/ir_cron_data.xml',
        'data/mail_templates.xml',
        'views/res_company_views.xml',
        'views/ofunero_funeral_case_views.xml',
    ],
    'post_init_hook': '_post_init_hook',
    'installable': True,
    'application': False,
    'auto_install': False,
    'license': 'LGPL-3',
}
