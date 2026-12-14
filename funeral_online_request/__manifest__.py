{
    'name': 'Demandes en ligne et suivi au portail',
    'version': '20.0.1.0.0',
    'category': 'Website',
    'summary': "Demande de soumission sur le site et suivi des demandes et préarrangements au portail",
    'description': """
Demandes en ligne
=================
- ``/soumission`` : demande de soumission sans forfait (planifier d'avance ou décès
  survenu) ; crée un dossier, les contacts (sans doublon) et une activité au conseiller.
- Toute demande en ligne (celle-ci ou ``/prearrangement``) ouvre l'accès au portail
  du demandeur et lui envoie un courriel de confirmation.
- ``/my/demandes`` : ses demandes et ses préarrangements, avec l'étape où ils en sont
  (demande reçue, contrat à signer, signé et annulable jusqu'au…, payé). La signature
  reste celle de ``funeral_contract_sign`` ; aucun paiement avant la fin du délai de
  30 jours (Loi sur les arrangements de services funéraires et de sépulture, art. 12).
    """,
    'author': 'Ofunero',
    'depends': ['funeral_contract_sign'],
    'data': [
        'data/mail_template_data.xml',
        'data/portal_entry_data.xml',
        'views/ofunero_funeral_case_views.xml',
        'views/website_templates.xml',
        'views/portal_templates.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
    'license': 'LGPL-3',
}
