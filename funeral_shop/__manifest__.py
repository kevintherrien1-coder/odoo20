{
    'name': 'Fleurs pour les rassemblements',
    'version': '20.0.2.0.0',
    'category': 'Website/Website',
    'summary': "Commander des fleurs à partir de l'avis de décès",
    'description': """
Fleurs pour les rassemblements
==============================
Sur l'avis de décès, un rassemblement offre le bouton « Envoyer des fleurs »
seulement si un fournisseur dessert son lieu et peut encore livrer. Le panier
est lié au rassemblement et à un seul fleuriste, avec les frais de la desserte.
La vente payée crée un bon de commande en livraison directe, confirmé et envoyé
au fleuriste, qui le confirme à partir du courriel. Les commandes non
confirmées, non livrées ou touchées par un changement créent une activité.
    """,
    'author': 'Maison Aurore',
    'website': 'https://www.maison-aurore.com',
    'depends': ['funeral_room', 'website_sale', 'stock_dropshipping'],
    'data': [
        'data/product_data.xml',
        'data/mail_template_data.xml',
        'data/ir_cron_data.xml',
        'views/obituary_templates.xml',
        'views/supplier_templates.xml',
        'views/product_views.xml',
        'views/sale_order_views.xml',
        'views/purchase_order_views.xml',
    ],
    'assets': {
        'web.assets_frontend': [
            'funeral_shop/static/src/scss/flowers.scss',
        ],
    },
    'installable': True,
    'application': False,
    'auto_install': False,
    'license': 'LGPL-3',
}
