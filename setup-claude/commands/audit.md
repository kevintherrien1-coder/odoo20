---
description: Revue et audit de sécurité des modules funéraires, sans rien modifier
argument-hint: "[module, par défaut tous les funeral_*]"
---

Modules visés : $ARGUMENTS. Si rien n'est indiqué, prends `funeral_deceased`,
`funeral_events` et `funeral_condolences`.

Fais-en la revue avec les skills `odoo-review` et `odoo-security`.

- Lecture seule : ne modifie aucun fichier.
- Compare au vrai code d'Odoo 20 dans `C:/Dev/Odoo20` quand tu doutes d'une API.
- Rapport en français, classé par gravité (bloquant, important, mineur), avec le fichier,
  la ligne et une correction minimale pour chaque point.
- Termine par les 3 corrections à faire en premier.
