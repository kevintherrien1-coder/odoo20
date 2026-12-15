# Modules tiers (AGPL-3)

Code de l'OCA (Odoo Community Association), licence AGPL-3 (voir `LICENSE`). Gardé à part
de nos modules : Ofunero sera vendu en SaaS, et l'AGPL oblige à offrir le code source de ces
modules (et de leurs modifications) aux utilisateurs du service. Aucun module Ofunero ne doit
en dépendre, sauf les ponts `funeral_timeline` et `funeral_map` (eux-mêmes AGPL-3).

Comptabilité (phase B) : les modules OCA de comptabilité sont installés tels quels dans une
base de salon ; aucun module Ofunero n'en dépend. Les modules en LGPL-3 sont indiqués.

| Module | Source | Commit | Changements |
|---|---|---|---|
| `web_timeline` | https://github.com/OCA/web, branche 20.0 | 2486b3a | aucun |
| `project_timeline` | https://github.com/OCA/project, branche 19.0 | 8060894 | version 20.0.1.0.0, `report/project_report.py` en objets `SQL` (Odoo 20), `t-esc` → `t-out` (interdit dans les arch en Odoo 20), tests avec le groupe Projet / Administrateur (`BaseCommon` d'Odoo 20) et étape liée au projet de test |
| `web_leaflet_lib` | https://github.com/OCA/geospatial, branche 19.0 | 400a57c | version 20.0.1.0.0, `get_param` → `get_str` (API `ir.config_parameter` d'Odoo 20), test HTTP avec un utilisateur créé (pas de `admin`/`admin` hors démo) |
| `web_view_leaflet_map` | https://github.com/OCA/geospatial/pull/485 (migration 19.0, pas encore fusionnée) | 87e9907 | version 20.0.1.0.0 ; JS refait pour Owl 3 (`useProps`, `signal.ref`, gabarits en `this.`) ; bulle construite en nœuds DOM (`textContent`) au lieu de HTML concaténé (XSS) ; `date_localization` lu seulement s'il existe ; icône `map` |
| `date_range` | https://github.com/OCA/server-ux, branche 20.0 | aaf46cb | aucun |
| `report_xlsx`, `report_xlsx_helper` | https://github.com/OCA/reporting-engine, branche 20.0 | 945204c | aucun |
| `account_usability`, `account_lock_date_update` | https://github.com/OCA/account-financial-tools, branche 20.0 | 5e3461b | aucun |
| `account_tax_balance` | https://github.com/OCA/account-financial-reporting, branche 20.0 | f8f25b2 | aucun |
| `account_statement_base` | https://github.com/OCA/account-reconcile, branche 20.0 | d8b8e47 | aucun (LGPL-3) |
| `account_statement_import_base` | https://github.com/OCA/bank-statement-import, branche 20.0 | 082a865 | aucun (LGPL-3) |
| `mis_builder` | https://github.com/OCA/mis-builder/pull/842 (migration 20.0, pas encore fusionnée, CI OCA verte) | 9b90474 | aucun. 2 tests échouent dans une base canadienne seulement (`test_get_account_names` : nom avec code ; `test_inactive_tax` : pays du groupe de taxes) ; `test_render` exige l'anglais actif dans la base |
| `mis_builder_budget` | https://github.com/OCA/mis-builder/pull/853 (migration 20.0, pas encore fusionnée) | 65c6d04 | aucun |
| `account_reconcile_oca` | https://github.com/OCA/account-reconcile/pull/1049 (migration 20.0, pas encore fusionnée, CI OCA verte) | 7c5e8b4 | aucun |
| `account_statement_import_file` | https://github.com/OCA/bank-statement-import/pull/1031 (migration 20.0, CI verte) | b4b2b26 | aucun (LGPL-3) |
| `account_statement_import_ofx` | https://github.com/OCA/bank-statement-import/pull/1090 (migration 20.0 ; CI OCA rouge car #1031 pas fusionnée, tests verts ici) | ff26636 | aucun ; lib `ofxparse` déjà dans le venv |
| `account_statement_import_sheet_file` | https://github.com/OCA/bank-statement-import/pull/1032 (migration 20.0, CI verte) | 8f3961e | aucun ; pas de modèle CSV Desjardins (pas de format public fiable) |
| `account_financial_report` | https://github.com/OCA/account-financial-reporting/pull/1584 (migration 20.0, pas encore fusionnée, CI OCA verte) | 7fd6234 | comptes sans numéro (plan `l10n_ca`) : code vide au lieu de `False` dans `report/abstract_report.py`, `journal_ledger.py`, `trial_balance.py` (l'Excel du grand livre, de l'âge des comptes et des postes ouverts plantait), et un test. Les visites `TestReportTours` échouent ici : la feuille de style des rapports se compile en 11 s sous Windows (limite de 10 s), et `trial_balance_analytic` cherche un libellé anglais |
| `partner_statement` | https://github.com/OCA/account-financial-reporting/pull/1598 (migration 20.0, pas encore fusionnée, CI OCA verte) | 29c3e23 | comptes sans numéro : un sélecteur « comptes à exclure » vide excluait tous les comptes, donc un relevé toujours vide (`wizard/statement_common.py`), et tests |
| `account_asset_management` | https://github.com/OCA/account-financial-tools/pull/2408 (migration 20.0, pas encore fusionnée, CI OCA verte) | 03875f7 | aucune |
| `account_fiscal_year_closing` | https://github.com/OCA/account-closing/pull/395 (migration 20.0, pas encore fusionnée, CI OCA verte) | 62ff033 | aucune. Choisit les comptes par numéro seulement : avec un plan sans numéros (`l10n_ca`), il prépare une écriture vide sans avertir. La visite `test_fiscal_year_closing_flow` échoue en français (elle cherche le libellé anglais « Processed ») |

Fonds de carte : paramètre système `leaflet.tile_url` (`funeral_map` y met OpenStreetMap s'il est vide). Pour un
service commercial, prendre un fournisseur (MapTiler, Stadia...) : la politique d'OpenStreetMap l'exige.

Dossier à ajouter à `addons_path` (`C:\Dev\custom-addons\odoo20\oca`). Ne pas le nommer `vendor` : la compilation SCSS de Bootstrap cherche `vendor/rfs` dans les chemins des modules.
