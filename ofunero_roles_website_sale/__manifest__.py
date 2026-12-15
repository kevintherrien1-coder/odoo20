{
    'name': 'Rôles Ofunero : contrat sans boutique en ligne',
    'version': '20.0.1.0.0',
    'category': 'Hidden',
    'summary': "Pont : cache le bouton de `website_sale` dans le contrat funéraire de `ofunero_roles`",
    'author': 'Ofunero',
    'depends': ['ofunero_roles', 'website_sale'],
    'data': [
        'views/sale_order_contract_views.xml',
    ],
    'installable': True,
    'auto_install': True,
    'license': 'LGPL-3',
}
