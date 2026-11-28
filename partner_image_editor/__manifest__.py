{
    'name': "Éditeur de photo des contacts",
    'version': '20.0.1.1.0',
    'category': 'Productivity',
    'summary': "Recadrer, mettre un fond et retirer l'arrière-plan de la photo d'un contact",
    'description': """
Éditeur de photo des contacts
=============================
Ajoute un bouton d'édition sur la photo d'un contact :

- recadrage (ratios, rotation, retournement, zoom) ;
- fond de couleur, dégradé ou image ;
- retrait du fond autour de la personne, cheveux compris, avec le modèle MODNet
  (Apache-2.0) exécuté par onnxruntime-web (MIT).

Tout se fait côté navigateur : aucune dépendance Python, aucune API externe.
La librairie et le modèle (environ 41 Mo, servis par Odoo) ne sont téléchargés
qu'au premier retrait de fond.
    """,
    'author': 'Maison Aurore',
    'website': 'https://www.maison-aurore.com',
    'depends': ['web', 'html_editor'],
    'data': [
        'views/res_partner_views.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'partner_image_editor/static/src/**/*',
        ],
        'web.assets_unit_tests': [
            'partner_image_editor/static/tests/**/*',
        ],
    },
    'installable': True,
    'application': False,
    'auto_install': False,
    'license': 'LGPL-3',
}
