{
    'name': 'Gestion des messages de sympathie',
    'version': '20.0.1.1.0',
    'category': 'Sales/CRM',
    'summary': 'Messages de sympathie publiés par les proches d’un défunt',
    'description': """
Gestion des messages de sympathie
=================================
Un contact (res.partner) publie un message en hommage à un défunt
(res.partner avec l'indicateur « défunt » activé).

- visibilité : public / famille uniquement / sans afficher mon nom ;
- état de modération : brouillon / publié / rejeté ;
- option « planter un arbre » réservée au futur module de dons ;
- bouton intelligent « Messages » sur la fiche du défunt.
    """,
    'author': 'Maison Aurore',
    'website': 'https://www.maison-aurore.com',
    'depends': ['funeral_deceased'],
    'data': [
        'security/ir.access.csv',
        'views/ofunero_condolence_views.xml',
        'views/res_partner_views.xml',
        'views/obituary_templates.xml',
    ],
    'assets': {
        'web.assets_frontend': [
            'funeral_condolences/static/src/scss/obituary_condolences.scss',
        ],
    },
    'installable': True,
    'application': True,
    'auto_install': False,
    'license': 'LGPL-3',
}
