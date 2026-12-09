{
    'name': 'Inventaire du dossier funéraire',
    'version': '20.0.1.0.0',
    'category': 'Inventory/Inventory',
    'summary': "Bons de sortie et achats des biens du contrat, retenus jusqu'au décès pour un préarrangement",
    'description': """
Inventaire du dossier funéraire
===============================
Module facultatif : une maison sans inventaire ne l'installe pas.

- contrat au décès : la confirmation crée, comme dans Odoo, les bons de sortie
  (et achats selon les routes) des biens (urne, cercueil...) ;
- préarrangement : rien n'est créé à la signature, puisque la livraison peut
  venir des années plus tard ; tout se crée à « Convertir au décès ».
    """,
    'author': 'Ofunero',
    'depends': ['funeral_prearrangement', 'sale_stock', 'purchase_stock'],
    'data': [],
    'installable': True,
    'application': False,
    'auto_install': False,
    'license': 'LGPL-3',
}
