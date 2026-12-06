# Modules tiers (AGPL-3)

Code de l'OCA (Odoo Community Association), licence AGPL-3 (voir `LICENSE`). Gardé à part
de nos modules : Ofunero sera vendu en SaaS, et l'AGPL oblige à offrir le code source de ces
modules (et de leurs modifications) aux utilisateurs du service. Aucun module Ofunero ne doit
en dépendre, sauf le pont `funeral_timeline` (lui-même AGPL-3).

| Module | Source | Commit | Changements |
|---|---|---|---|
| `web_timeline` | https://github.com/OCA/web, branche 20.0 | 2486b3a | aucun |
| `project_timeline` | https://github.com/OCA/project, branche 19.0 | 8060894 | version 20.0.1.0.0, `report/project_report.py` en objets `SQL` (Odoo 20), `t-esc` → `t-out` (interdit dans les arch en Odoo 20), tests avec le groupe Projet / Administrateur (`BaseCommon` d'Odoo 20) et étape liée au projet de test |

Dossier à ajouter à `addons_path` (`C:\Dev\custom-addons\odoo20\oca`). Ne pas le nommer `vendor` : la compilation SCSS de Bootstrap cherche `vendor/rfs` dans les chemins des modules.
