{
    'name': 'Formulaires et rapports du dossier',
    'version': '20.0.1.0.0',
    'category': 'Sales/CRM',
    'summary': "Formulaires à remettre à la famille ou au gouvernement, signés ou non",
    'description': """
Formulaires et rapports du dossier
==================================
Onglet « Formulaires » du dossier funéraire, d'après une liste tenue par le salon
(déjà remplie pour le Québec) :

- qui signe chaque formulaire et où il en est : à faire, à signer, prêt, remis ou
  transmis, sans objet ;
- documents faits par le salon (autorisation de crémation, remise des cendres,
  effets personnels, thanatopraxie) : signés sur place sur l'appareil du salon ou
  par le répondant dans l'espace famille, puis gardés en PDF avec leur empreinte ;
- formulaires du gouvernement (Directeur de l'état civil, Retraite Québec,
  aide sociale, Fonds du Souvenir) : jamais recopiés, mais une fiche pré-remplie
  à reporter dans le formulaire officiel, le lien officiel et la copie signée
  numérisée ;
- documents reçus d'un tiers (constat de décès, autorisation du coroner) :
  copie numérisée ;
- dans l'espace famille, les responsables et le répondant voient les documents
  qui leur sont remis.
    """,
    'author': 'Ofunero',
    'depends': ['funeral_portal', 'account'],
    'data': [
        'security/ir.access.csv',
        'data/ofunero_form_type_data.xml',
        'report/form_reports.xml',
        'wizard/ofunero_form_sign_views.xml',
        'views/ofunero_form_type_views.xml',
        'views/ofunero_form_views.xml',
        'views/ofunero_funeral_case_views.xml',
        'views/portal_templates.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
    'license': 'LGPL-3',
}
