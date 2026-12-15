{
    'name': 'Rôles Ofunero : contrat sans livraison',
    'version': '20.0.1.0.0',
    'category': 'Hidden',
    'summary': "Pont : cache le bouton de `delivery` dans le contrat funéraire de `ofunero_roles`",
    'author': 'Ofunero',
    'depends': ['ofunero_roles', 'delivery'],
    'data': [
        'views/sale_order_contract_views.xml',
    ],
    'installable': True,
    'auto_install': True,
    'license': 'LGPL-3',
}
