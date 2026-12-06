# Ofunero – modules Odoo 20 (avis de décès et événements funéraires)

Réponds en français québécois, direct, sans blabla. Code, noms techniques et commits en
anglais (conventions Odoo) ; texte affiché aux utilisateurs en français.

## Environnement

- Windows 11, PowerShell. Chemins avec `/` (`C:/Dev/...`), valides aussi dans Git Bash.
- Dépôt : `C:/Dev/custom-addons/odoo20`, remote `origin`, branche `main`.
- Modules tiers OCA (AGPL-3) : `oca/` (dans `addons_path` ; ne jamais le renommer `vendor`, ça casse
  la compilation SCSS de Bootstrap). Kevin vendra Ofunero en SaaS : on n'y copie rien de nos modules,
  et seuls les ponts `funeral_timeline` et `funeral_map` (AGPL-3) en dépendent. Détail : `oca/README.md`.
- Source Odoo 20 : `C:/Dev/Odoo20` — **lecture seule, ne jamais modifier**.
  Python `C:/Dev/Odoo20/.venv/Scripts/python.exe`, config `C:/Dev/Odoo20/odoo.conf`
  (base `odoo`, port 8069). **La config contient des mots de passe : ne jamais l'afficher,
  la copier ni la commiter.**
- Serveurs lancés avec `--dev=` (le `dev_mode = all` de la config rend les pages très
  lentes) : rien n'est relu à chaud, tout changement (XML, Python, champ, manifeste,
  sécurité) exige un `-u`, qui redémarre le serveur.

### Boucle rapide : `dev/odoo.ps1` (un seul démarrage, ~20 s)

```
powershell -File dev/odoo.ps1 up funeral_room              # arrête 8069 et redémarre avec -u (plusieurs : a,b)
powershell -File dev/odoo.ps1 test funeral_room            # tests sur 8070, 8069 continue de tourner
powershell -File dev/odoo.ps1 restart                      # sans -u
powershell -File dev/odoo.ps1 up ofunero_website -Database ofunero -Port 8071
```

- Utilise toujours ce script ; jamais `-u --stop-after-init` suivi d'un redémarrage (deux
  démarrages). Il affiche les ERROR du journal (`dev/odoo-<port>.log`).
- Regroupe tes modifications et fais **un seul** `up` par lot, sur le module modifié
  seulement : un `-u funeral_deceased` remet à jour tous les modules qui en dépendent.
- Ne modifie aucun fichier pendant un `up` ou un `test`.
- Les `PermissionError ... filestore ... .__gc` pendant les tests sont du bruit (fichiers
  tenus par le serveur 8069), pas un échec.

## Odoo 20 : vérifier dans le code, ne pas deviner

Tes connaissances viennent surtout d'Odoo 16–18. Avant d'utiliser une API, un widget, un
attribut de vue ou un pattern JS, **trouve un exemple dans `C:/Dev/Odoo20/addons` ou
`C:/Dev/Odoo20/odoo`** et fais pareil. Le source fait 4 Go : cherche seulement quand c'est
incertain, dans le module ciblé (`addons/website`, `addons/portal`...), jamais tout
`C:/Dev/Odoo20` ; ce qui est déjà confirmé ci-dessous ne se revérifie pas :

- Sécurité : `security/ir.access.csv` (modèle `ir.access`), colonnes
  `id,name,model_id,group_id/id,operation,domain` ; `model_id` = nom du modèle
  (`ofunero.condolence`), pas un ID XML. `ir.model.access.csv` et `ir.rule` n'existent plus.
- Routes : `type='http'`, `'jsonrpc'` ou `'json2'` (`'json'` est obsolète).
- JS public : classe `Interaction`, registre `public.interactions` (voir
  `addons/website/static/src`).
- Site courant : `request.env.website` (plus `request.website`) ; site par défaut
  `base.default_website`.
- `@web/core/browser/browser` est obsolète : utilise `window`.
- Tests HTTP avec formulaire : `self.authenticate(None, None)` avant `self.csrf_token()`.

## Skills Odoo (`.claude/skills/`, copiés de `C:/Dev/Odoo20/skills`)

Charge celui qui correspond à la tâche, pas tous :
`odoo-guidelines` (fichiers hors `static/`), `odoo-web-guidelines` (JS/SCSS/Owl sous
`static/`), `odoo-security` (contrôleurs, `auth='public'`, `sudo()`, `ir.access`),
`odoo-review` (revue), `odoo-git` (commits `[ADD] funeral_room: ...`).

## Modules

Détail (champs, routes, points d'extension) : `docs/modules.md` — lis la ligne du module
avant d'y toucher.

| Module | Rôle | Dépend de |
|---|---|---|
| `funeral_deceased` | Dossier funéraire `ofunero.funeral.case` (identité sur `res.partner`), contrat et achats, page `/avis-de-deces/<slug>-<id>` | `website`, `sale`, `purchase` |
| `funeral_family` | Proches du dossier (avis et portail), démarches, déclaration de décès (sensible) | `funeral_deceased` |
| `funeral_portal` | Espace famille `/my/defunt/<id du dossier>`, invitations, courriel récapitulatif | `funeral_family`, `funeral_room`, `funeral_condolences`, `portal`, `auth_signup` |
| `funeral_room` | Lieux, salles, réservations, dessertes | `funeral_deceased` |
| `funeral_condolences` | Messages de condoléances modérés | `funeral_deceased` |
| `funeral_album` | Album photo, diaporama | `funeral_portal`, `partner_image_editor` |
| `funeral_screen` | Écran de salle `/ecran/<clé>` | `funeral_album`, `funeral_room` |
| `funeral_shop` | Fleurs à partir de l'avis (dropship) | `funeral_room`, `website_sale`, `stock_dropshipping` |
| `funeral_portal_shop` | Pont fleurs ↔ espace famille (auto-install) | `funeral_portal`, `funeral_shop` |
| `partner_image_editor` | Éditeur de photo de contact, tout dans le navigateur | `web`, `html_editor` |
| `ofunero_website` | Site vitrine, **base `ofunero` seulement** (port 8071) | `website_crm` |
| `funeral_prearrangement` | Forfaits (modèles de devis), type d'item service/bien/débours, dossier « Préarrangement » et conversion au décès, fidéicommis et annulation au contrat, demande en ligne `/prearrangement` | `funeral_deceased`, `sale_management` |
| `funeral_trust` | Fidéicommis des préarrangements (loi A-23.001) : registre par contrat, dépôts en 45 jours, bordereaux, versements, résolution, décès, revenus IPC | `funeral_prearrangement`, `account` |
| `funeral_meeting` | Écrans guidés de la rencontre avec la famille (au décès, préarrangement), liste « à ne pas oublier », fin de rencontre | `funeral_family`, `funeral_room`, `funeral_trust` |
| `funeral_contract_sign` | Signature du contrat (acheteur ou répondant) dans l'espace famille : salon d'abord, double PDF, 30 jours, avis de résolution en ligne | `funeral_portal`, `funeral_trust` |
| `funeral_project` | Tâches créées par les items du contrat (app Projet), projet lié au dossier, report au décès pour un préarrangement, « Planifier la réservation » depuis une tâche | `funeral_prearrangement`, `funeral_room`, `sale_project` |
| `funeral_staffing` | Planning du personnel et des véhicules : rôles, postes requis par item, postes à combler sur les réservations, conflits refusés ; app « Opérations » (Transports, Horaire, Salles) ; lieux de prise en charge (hôpital, CHSLD, domicile), position GPS, « Itinéraire » | `funeral_project`, `hr`, `fleet`, `base_geolocalize` |
| `funeral_timeline` | **AGPL-3** : ligne du temps OCA (Gantt) des tâches, réservations par salle, postes par employé ; aucun autre module n'en dépend | `project_timeline` (OCA), `funeral_project`, `funeral_staffing` |
| `funeral_map` | **AGPL-3** : carte OCA (OpenStreetMap) des transferts du jour, Opérations > Transports > Carte du jour ; aucun autre module n'en dépend | `web_view_leaflet_map` (OCA), `funeral_staffing` |
| `funeral_website_demo` | Site de démo d'une maison funéraire fictive (thème, pages, liste des avis, forfaits fictifs, TPS/TVQ, modèles de tâches, personnel, véhicules et lieux fictifs) | `funeral_deceased`, `funeral_prearrangement`, `funeral_project`, `funeral_staffing` |
| `vending` | Projet séparé : **n'y touche pas sans demande explicite** | `product`, `stock`, `website`, `payment` |

Modèles préfixés `ofunero.` (choix de Kevin) malgré les modules `funeral_*` ; ne renomme
rien sans demande. Un module de base ne lit jamais les modèles d'un module qui dépend de lui.

## Page d'avis de décès

- Spécification unique : canevas « Avis de décès – base Odoo 20 »
  (https://claude.ai/artifact/Czeghsw4TBtGmKWNDkJyVF, `project/Main.dc.html`, icônes dans
  `project/Icone.dc.html`), y compris pour les noms de modèles et champs. Reproduis rendu et
  comportement en vrai QWeb, SCSS dans `assets` et JS Odoo 20 ; ne colle pas le HTML.
- Layout `website.layout` (pas de page autonome).
- Extension : gabarit `deceased_obituary_page` et `_prepare_obituary_values`
  (`funeral_deceased/controllers/obituary.py`), ancres `aside#o_funeral_side` et
  `div#o_funeral_main`. Heures via `_to_local` (fuseau de la société, `America/Toronto`).
- CSS : préfixe `o_funeral_`, nommage plat ; variables `$o-funeral-*` dans
  `funeral_deceased/static/src/scss/obituary.scss` ; polices locales dans
  `funeral_deceased/static/fonts/` (pas de Google Fonts).
- Docs au besoin : `docs/correspondance-champs.md` (blocs ↔ champs), `docs/mise-en-ligne.md`.

## Règles du projet

- **Paiement** : seulement via le module `payment` d'Odoo ; jamais de champ carte/expiration/CVC.
- **Pages privées** (espace famille, écran, diaporama, page fleuriste) : passer
  `funeral_private_page` au rendu (aucun traceur) ; portraits via `get_portrait_stream`.
- **Formulaire public** : `csrf_token`, validation serveur, `sudo()` minimal et commenté,
  messages créés en `draft` puis modérés.
- **Données de test** : `dev/seed_demo.py` (données « [TEST] », comptes ; mots de passe dans
  un fichier ignoré) ; `SEED_DEMO=remove` les désactive.
- Pas de `.bak`, logs ni `__pycache__` dans git.

## Façon de travailler

1. Début de session : lis la section « État » de `docs/plan-de-travail.md` ; tiens-la à jour.
2. Nouveau module, nouveau modèle ou changement de données (champs, migration, données
   existantes) : explore et propose un plan court ; Kevin le valide avant le code. Petite
   modif (texte, vue, style, bug évident) : fais-la directement et dis ce que tu as fait.
3. Une étape à la fois : `-u`, vérification (navigateur ou tests), puis commit.
4. Tests (`tests/test_*.py`, importés dans `tests/__init__.py`) pour toute logique métier
   et tout contrôleur public.
5. Si une consigne d'ici contredit le code d'Odoo 20, dis-le au lieu de choisir en silence.
