{
    'name': 'Fleurs pour les rassemblements',
    'version': '20.0.1.0.0',
    'category': 'Website/Website',
    'summary': "Bouton « Envoyer des fleurs » sur l'avis de décès",
    'description': """
Fleurs pour les rassemblements
==============================
Sur l'avis de décès, un rassemblement offre le bouton « Envoyer des fleurs »
seulement si un fournisseur dessert son lieu, que son délai est respecté et
qu'il a des produits publiés dans la boutique. La page ouverte par le bouton
n'affiche que ces produits.
    """,
    'author': 'Maison Aurore',
    'website': 'https://www.maison-aurore.com',
    'depends': ['funeral_room', 'website_sale'],
    'data': [
        'views/obituary_templates.xml',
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
