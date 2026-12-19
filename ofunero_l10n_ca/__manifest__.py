{
    'name': 'Ofunero : plan comptable canadien numéroté',
    'version': '20.0.1.0.0',
    'category': 'Accounting/Localizations/Account Charts',
    'summary': "Donne un numéro à chaque compte du plan canadien d'Odoo",
    'description': """
Plan comptable canadien numéroté
================================
Le plan canadien d'Odoo (``l10n_ca``) n'a pas de numéros de compte. Ce module en
donne un de 4 chiffres à chaque compte quand le plan est chargé :

- 1000 actif, 2000 passif, 3000 capitaux propres ;
- 4000 revenus, 5000 coût des ventes, 6000 charges.

Le code IGRF (GIFI) de l'ARC reste dans la description du compte. Les nouveaux
comptes de banque suivent à partir de 1011, les nouvelles caisses à partir de 1001.

Installé tout seul avec ``l10n_ca``. Une société qui a déjà des écritures ne
change pas : ``dev/number_ca_chart.py`` remplit les numéros manquants sur demande.
    """,
    'author': 'Ofunero',
    'depends': ['l10n_ca'],
    'post_init_hook': '_post_init_hook',
    'installable': True,
    'application': False,
    'auto_install': True,
    'license': 'LGPL-3',
}
