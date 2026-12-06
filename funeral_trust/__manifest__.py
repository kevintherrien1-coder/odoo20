{
    'name': 'Fidéicommis des préarrangements',
    'version': '20.0.1.0.0',
    'category': 'Sales/Sales',
    'summary': "Sommes en fidéicommis des contrats d'arrangements préalables (Québec)",
    'description': """
Fidéicommis des préarrangements
===============================
Registre de fidéicommis de chaque contrat d'arrangements préalables de services
funéraires, selon la Loi sur les arrangements de services funéraires et de
sépulture (RLRQ c. A-23.001) et ses règlements (r. 1 et r. 2).

- Paiement comptant ou par versements ; aucun paiement pendant le délai de
  résolution de 30 jours d'un contrat conclu hors de l'établissement.
- Part à déposer de chaque perception (au moins 90 %) et échéance de 45 jours,
  bordereaux de dépôt et de retrait pour le dépositaire.
- Résolution avec ou sans pénalité, modification, bien fourni avant le décès,
  exécution au décès, défaut de paiement, transfert, jugement.
- Revenus retenus indexés à l'IPC, changement de dépositaire, registre des
  fonds, rapprochement, écritures comptables facultatives.
- Copie au tiers désigné, registre des contrats et autres délais suivis par
  des activités.

Ce module n'est pas un avis juridique.
    """,
    'author': 'Ofunero',
    'depends': ['funeral_prearrangement', 'account'],
    'data': [
        'security/funeral_trust_security.xml',
        'security/ir.access.csv',
        'data/ir_sequence_data.xml',
        'data/ir_cron_data.xml',
        'report/funeral_trust_reports.xml',
        'report/sale_order_report_templates.xml',
        'views/ofunero_trust_account_views.xml',
        'views/ofunero_trust_depositary_views.xml',
        'views/ofunero_trust_wizard_views.xml',
        'views/inherited_views.xml',
        'views/funeral_trust_menus.xml',
    ],
    'post_init_hook': '_post_init_hook',
    'installable': True,
    'application': False,
    'auto_install': False,
    'license': 'LGPL-3',
}
