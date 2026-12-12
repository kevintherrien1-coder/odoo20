{
    'name': 'Thème backend Ofunero',
    'version': '20.0.1.0.0',
    'category': 'Hidden',
    'summary': "Couleurs, polices et barre du haut d'Ofunero dans l'interface de gestion",
    'description': """
Thème backend Ofunero
=====================
Remplace le look par défaut de l'interface de gestion (barre mauve, gris froids)
par celui d'Ofunero : vert forêt, fond crème chaud, accent bronze, polices Inter
et Fraunces. Seulement des variables SCSS du backend : le site web et le portail
gardent leur propre thème.
    """,
    'author': 'Ofunero',
    'depends': ['web'],
    'data': [],
    'assets': {
        # Before Odoo's own variables, which are all !default: ours win, in the
        # backend only (the frontend bundles do not get this file).
        'web.assets_backend': [
            ('before', 'web/static/src/scss/primary_variables.scss',
             'ofunero_backend_theme/static/src/scss/primary_variables.scss'),
            'ofunero_backend_theme/static/src/scss/fonts.scss',
            'ofunero_backend_theme/static/src/scss/backend.scss',
        ],
        'web.assets_backend_lazy': [
            ('before', 'web/static/src/scss/primary_variables.scss',
             'ofunero_backend_theme/static/src/scss/primary_variables.scss'),
        ],
    },
    'installable': True,
    'application': False,
    'auto_install': False,
    'license': 'LGPL-3',
}
