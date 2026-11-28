---
description: Réalise une étape du plan de travail, avec un plan validé avant de coder
argument-hint: <numéro ou description de l'étape>
---

Étape à réaliser : $ARGUMENTS (voir `docs/plan-de-travail.md`).

1. Lis les fichiers concernés et, si l'étape touche la page publique, le canevas épinglé
   « Avis de décès – base Odoo 20 » (voir CLAUDE.md) et `docs/correspondance-champs.md`.
2. Vérifie dans `C:/Dev/Odoo20` comment Odoo 20 fait la même chose (trouve un exemple réel).
3. Présente un plan court : fichiers créés ou modifiés, champs, routes et tests. **Attends
   mon OK.**
4. Code l'étape, rien de plus. Lance `/maj-module` puis les tests du module.
5. Propose un message de commit au format `odoo-git`. Ne commite pas sans mon OK.
