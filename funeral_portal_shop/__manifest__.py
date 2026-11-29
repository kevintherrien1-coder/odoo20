{
    'name': 'Portail famille : fleurs reçues',
    'version': '20.0.1.0.0',
    'category': 'Website/Website',
    'summary': 'Le responsable de la famille voit les fleurs reçues',
    'description': """
Fleurs reçues
=============
Dans l'espace famille, le responsable voit les fleurs commandées pour les
rassemblements du défunt : de la part de qui, le message de la carte et le
rassemblement, sans les prix ni les coordonnées de l'acheteur. Le courriel
récapitulatif du responsable les annonce.
    """,
    'author': 'Maison Aurore',
    'website': 'https://www.maison-aurore.com',
    'depends': ['funeral_portal', 'funeral_shop'],
    'data': [
        'views/portal_templates.xml',
    ],
    'installable': True,
    'application': False,
    # Link module: installed with the family portal and the flower orders.
    'auto_install': True,
    'license': 'LGPL-3',
}
