{
    'name': 'Portail famille',
    'version': '20.0.1.12.0',
    'category': 'Website/Website',
    'summary': 'Espace privé des proches du défunt : accès, rassemblements et messages',
    'description': """
Portail famille
===============
Un espace privé par défunt sur le portail client. Le salon invite les proches
par un message de bienvenue ; le responsable de la famille peut ensuite inviter
d'autres proches, corriger les renseignements, tenir la liste des proches à
nommer dans l'avis et remplir la déclaration de décès pour le salon. Chacun y
voit les prochains rassemblements, les messages de sympathie, la liste des
proches et les coordonnées du salon. Le responsable suit les démarches après le
décès, et un courriel récapitulatif, inactif tant que le salon ne l'active pas,
annonce les nouveautés.

Un proche qui balaie le code QR de l'écran d'une salle (funeral_screen) demande
à être invité pour ajouter ses photos ; le responsable de la famille accepte ou
refuse dans l'espace famille, le salon aussi depuis le dossier.
    """,
    'author': 'Maison Aurore',
    'website': 'https://www.maison-aurore.com',
    'depends': ['funeral_family', 'funeral_room', 'funeral_condolences', 'portal', 'auth_signup'],
    'data': [
        'security/ir.access.csv',
        'data/mail_layout_data.xml',
        'data/mail_template_data.xml',
        'data/portal_entry_data.xml',
        'data/family_digest_data.xml',
        'data/obituary_approval_data.xml',
        'data/access_request_data.xml',
        'wizard/ofunero_family_invite_views.xml',
        'views/mail_template_views.xml',
        'views/ofunero_funeral_case_views.xml',
        'views/portal_templates.xml',
        'views/portal_declaration_templates.xml',
        'views/portal_steps_templates.xml',
        'views/access_request_templates.xml',
    ],
    'assets': {
        'web.assets_frontend': [
            'funeral_portal/static/src/scss/family_portal.scss',
        ],
    },
    'installable': True,
    'application': False,
    'auto_install': False,
    'license': 'LGPL-3',
}
