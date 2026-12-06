{
    'name': 'Signature des contrats en ligne',
    'version': '20.0.1.0.0',
    'category': 'Sales/Sales',
    'summary': "L'acheteur signe son contrat dans l'espace famille, comme la loi le prévoit",
    'description': """
Signature des contrats en ligne
===============================
Contrat d'arrangements préalables et contrat conclu après le décès (Loi sur les
arrangements de services funéraires et de sépulture, art. 4 et 18.2, qui renvoient
aux art. 24 à 33 de la Loi sur la protection du consommateur) :

- le salon signe en premier (« Signer pour le salon ») ; toute modification efface
  sa signature ;
- seul l'acheteur (le répondant au décès) signe, sur des écrans simples
  ``/my/contrat/<id>`` : tout le contrat à l'écran, autorisation du format
  électronique, personne qui reçoit une copie ou renonciation signée à part,
  signature, double PDF envoyé par courriel avec son empreinte ;
- corriger ou refuser avant de signer (contrat à distance, LPC art. 54.5) ;
- préarrangement : aucun paiement en ligne, délai de 30 jours compté du double,
  « Mettre fin à mon contrat » par avis écrit (art. 11, 14 et 15) ;
- mentions du contrat au décès (art. 18.3, r. 1 art. 5.2) et présentation du PDF
  (r. 1 art. 1 à 3).
    """,
    'author': 'Ofunero',
    'depends': ['funeral_portal', 'funeral_trust'],
    'data': [
        'security/ir.access.csv',
        'data/mail_template_data.xml',
        'report/contract_report_templates.xml',
        'views/sale_order_views.xml',
        'views/portal_contract_templates.xml',
    ],
    'assets': {
        'web.assets_frontend': [
            'funeral_contract_sign/static/src/scss/contract.scss',
        ],
    },
    'installable': True,
    'application': False,
    'auto_install': False,
    'license': 'LGPL-3',
}
