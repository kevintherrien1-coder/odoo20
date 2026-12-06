# Modules tiers (AGPL-3)

Code de l'OCA (Odoo Community Association), licence AGPL-3 (voir `LICENSE`). Gardé à part
de nos modules : Ofunero sera vendu en SaaS, et l'AGPL oblige à offrir le code source de ces
modules (et de leurs modifications) aux utilisateurs du service. Aucun module Ofunero ne doit
en dépendre, sauf les ponts `funeral_timeline` et `funeral_map` (eux-mêmes AGPL-3).

| Module | Source | Commit | Changements |
|---|---|---|---|
| `web_timeline` | https://github.com/OCA/web, branche 20.0 | 2486b3a | aucun |
| `project_timeline` | https://github.com/OCA/project, branche 19.0 | 8060894 | version 20.0.1.0.0, `report/project_report.py` en objets `SQL` (Odoo 20), `t-esc` → `t-out` (interdit dans les arch en Odoo 20), tests avec le groupe Projet / Administrateur (`BaseCommon` d'Odoo 20) et étape liée au projet de test |
| `web_leaflet_lib` | https://github.com/OCA/geospatial, branche 19.0 | 400a57c | version 20.0.1.0.0, `get_param` → `get_str` (API `ir.config_parameter` d'Odoo 20), test HTTP avec un utilisateur créé (pas de `admin`/`admin` hors démo) |
| `web_view_leaflet_map` | https://github.com/OCA/geospatial/pull/485 (migration 19.0, pas encore fusionnée) | 87e9907 | version 20.0.1.0.0 ; JS refait pour Owl 3 (`useProps`, `signal.ref`, gabarits en `this.`) ; bulle construite en nœuds DOM (`textContent`) au lieu de HTML concaténé (XSS) ; `date_localization` lu seulement s'il existe ; icône `map` |

Fonds de carte : paramètre système `leaflet.tile_url` (`funeral_map` y met OpenStreetMap s'il est vide). Pour un
service commercial, prendre un fournisseur (MapTiler, Stadia...) : la politique d'OpenStreetMap l'exige.

Dossier à ajouter à `addons_path` (`C:\Dev\custom-addons\odoo20\oca`). Ne pas le nommer `vendor` : la compilation SCSS de Bootstrap cherche `vendor/rfs` dans les chemins des modules.
