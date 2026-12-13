{
    'name': 'Registre des activités funéraires',
    'version': '20.0.1.1.0',
    'category': 'Services',
    'summary': "Registre exigé par la Loi sur les activités funéraires (A-5.02, art. 16 ; r. 1, art. 29 à 38)",
    'description': """
Registre des activités funéraires
=================================
- Onglet « Registre » du dossier : partie générale, transport de prise en charge,
  thanatopraxie, crémation, expositions, disposition et sous-traitance, au même
  endroit. Ce que les autres onglets tiennent déjà (identité, transfert, expositions,
  disposition) est repris, pas recopié.
- « Registre incomplet » et la liste de ce qui manque, selon le mode de disposition.
- N° de permis d'entreprise de services funéraires sur la société et les contacts
  (sous-traitants) ; transporteur sous contrat sur le transfert.
- Rapport PDF par dossier ; menu Familles > Registre des activités : liste par date de
  prise en charge et impression d'une période.
    """,
    'author': 'Ofunero',
    'depends': ['ofunero_roles'],
    'data': [
        'security/ir.access.csv',
        'views/res_partner_views.xml',
        'views/ofunero_funeral_case_views.xml',
        'report/register_report.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
    'license': 'LGPL-3',
}
