{
    'name': 'Site de démonstration : maison funéraire',
    'version': '20.0.1.11.0',
    'category': 'Website/Website',
    'summary': "Thème et pages d'une maison funéraire fictive, vitrine d'Ofunero",
    'description': """
Site de démonstration d'une maison funéraire
============================================
Maison funéraire fictive « Les Trois-Saules », pour montrer Ofunero aux clients :

- logo, couleurs et polices sobres (mêmes teintes que la page d'avis de décès) ;
- accueil avec les derniers avis publiés ;
- liste des avis de décès ``/avis-de-deces`` (recherche par nom) ;
- services : funérailles, crémation, préarrangements ;
- forfaits fictifs (crémation directe, crémation avec exposition, inhumation
  traditionnelle), préarrangement en ligne ``/prearrangement`` ;
- plan comptable canadien (l10n_ca) chargé sur la société tant qu'elle n'a
  aucune écriture, TPS + TVQ sur les items (sauf débours) ;
- tâches des items (modèles de tâche avec liste à cocher, projet « Dossier
  funéraire ») créées à la confirmation du contrat, avec leurs échéances ;
- personnel et véhicules fictifs, postes requis par les items (exposition,
  cérémonie, transfert, cimetière) ;
- un écran de chaque type (salle, accueil, prochains décès, porte, borne
  tactile) et deux images promotionnelles ;
- à propos et nous joindre (formulaire envoyé au courriel de la société).

À installer dans une base de démonstration ; jamais dans celle d'Ofunero.
    """,
    'author': 'Ofunero',
    'depends': ['ofunero_l10n_ca', 'funeral_deceased', 'funeral_prearrangement', 'funeral_project', 'funeral_staffing', 'funeral_task_assist',
                'funeral_online_request', 'funeral_screen'],
    'data': [
        'views/layout_templates.xml',
        'views/page_templates.xml',
        'data/website_data.xml',
        'data/prearrangement_data.xml',
        'data/project_data.xml',
        'data/staffing_data.xml',
        'data/transport_data.xml',
        'data/screen_data.xml',
    ],
    'assets': {
        'web.assets_frontend': [
            'funeral_website_demo/static/src/scss/funeral_website_demo.scss',
        ],
    },
    'post_init_hook': '_post_init_hook',
    'installable': True,
    'application': False,
    'auto_install': False,
    'license': 'LGPL-3',
}
