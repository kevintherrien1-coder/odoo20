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
  venir des années plus tard ; tout se crée à « Convertir au décès » ;
- bien sur mesure (urne gravée, signets) : avec la route « Réapprovisionner sur
  commande » (réactivée à l'installation) et un fournisseur sur le produit, le
  contrat crée une demande de prix liée au dossier, une par dossier.
    """,
    'author': 'Ofunero',
    'depends': ['funeral_prearrangement', 'sale_stock', 'purchase_stock'],
    'data': [],
    'post_init_hook': '_activate_mto_route',
    'installable': True,
    'application': False,
    'auto_install': False,
    'license': 'LGPL-3',
}
