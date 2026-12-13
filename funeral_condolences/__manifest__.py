{
    'name': 'Gestion des messages de sympathie',
    'version': '20.0.1.3.0',
    'category': 'Sales/CRM',
    'summary': 'Messages de sympathie publiés par les proches d’un défunt',
    'description': """
Gestion des messages de sympathie
=================================
Un contact (res.partner) publie un message en hommage à un défunt
(res.partner avec l'indicateur « défunt » activé).

- visibilité : public / famille uniquement / sans afficher mon nom ;
- état de modération : brouillon / publié / rejeté ;
- un message publié peut être masqué de l'avis public sans être retiré à la famille ;
- bouton intelligent « Messages » sur la fiche du défunt.
    """,
    'author': 'Maison Aurore',
    'website': 'https://www.maison-aurore.com',
    'depends': ['funeral_deceased', 'google_recaptcha'],
    'data': [
        'security/ir.access.csv',
        'views/ofunero_condolence_views.xml',
        'views/ofunero_funeral_case_views.xml',
        'views/obituary_templates.xml',
    ],
    'assets': {
        'web.assets_frontend': [
            'funeral_condolences/static/src/scss/obituary_condolences.scss',
            'funeral_condolences/static/src/interactions/condolence_presets.js',
        ],
    },
    'installable': True,
    'application': False,
    'auto_install': False,
    'license': 'LGPL-3',
}
