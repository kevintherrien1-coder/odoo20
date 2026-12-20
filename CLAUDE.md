# Ofunero – modules Odoo 20 pour maisons funéraires

Réponds en français québécois, direct, sans blabla. Code, noms techniques et commits en
anglais (conventions Odoo) ; texte affiché aux utilisateurs en français.

## Environnement

- Windows 11, PowerShell. Chemins avec `/` (`C:/Dev/...`), valides aussi dans Git Bash.
- Dépôt `C:/Dev/custom-addons/odoo20`, branche `main`, remote `origin`.
- Source Odoo 20 Community : `C:/Dev/Odoo20`, **lecture seule**. Python
  `C:/Dev/Odoo20/.venv/Scripts/python.exe`, config `C:/Dev/Odoo20/odoo.conf` (base `odoo`,
  port 8069). **La config contient des mots de passe : ne jamais l'afficher, la copier ni la
  commiter.**
- Serveurs en `--dev=` : rien n'est relu à chaud, tout changement (XML, Python, manifeste,
  sécurité) exige un `up`.

## Boucle de dev : `dev/odoo.ps1` (toujours ce script)

```
powershell -File dev/odoo.ps1 up funeral_room          # arrête 8069 et redémarre avec -u (plusieurs : a,b)
powershell -File dev/odoo.ps1 test funeral_room        # tests sur le port 8070, 8069 continue de tourner
powershell -File dev/odoo.ps1 restart                  # sans -u
powershell -File dev/odoo.ps1 stop
powershell -File dev/odoo.ps1 up ofunero_website -Database ofunero -Port 8071
```

- Jamais `-u --stop-after-init` puis un redémarrage : deux démarrages pour rien.
- Un seul `up` par lot de modifications, sur le module modifié seulement (un `-u` remet à
  jour tous les modules qui en dépendent). Ne modifie aucun fichier pendant un `up` ou un `test`.
- Tests : pendant que tu itères, seulement la classe touchée
  (`test funeral_portal -Tags /funeral_portal:TestFamilyPortal`) ; le module entier une fois
  avant le commit ; jamais tous les `funeral_*` pour un petit changement. Jamais `--dev=xml`
  (cache QWeb coupé : chaque requête de test prend ~5 s).
- Erreurs : `dev/odoo-<port>.log`. Les `PermissionError ... filestore ... .__gc` pendant
  les tests sont du bruit, pas un échec.

## Licences et SaaS (non négociable)

Kevin vendra Ofunero en SaaS.

- **Jamais de code Odoo Enterprise** : ni dépendance à un module Enterprise, ni code copié
  ou imité de lui. Seulement Odoo Community et nos modules.
- Nos modules sont en LGPL-3 (garder cette licence pour un nouveau module).
- Le code OCA (AGPL-3) vit seulement dans `oca/` (dans `addons_path` ; ne pas le renommer
  `vendor`, ça casse le SCSS de Bootstrap). Rien de nos modules n'y est copié. Seuls les ponts
  `funeral_timeline` et `funeral_map` (AGPL-3) en dépendent, et aucun module n'en dépend
  à son tour. Ajouter un module OCA : nouveau pont AGPL isolé, et ligne dans `oca/README.md`.
- Paiement seulement via le module `payment` d'Odoo ; jamais de champ carte/CVC.

## Odoo 20 : vérifier dans le code, ne pas deviner

Tes connaissances viennent surtout d'Odoo 16–18. Avant une API, un widget, un attribut de vue
ou un pattern JS incertain, trouve un exemple dans le module ciblé de `C:/Dev/Odoo20/addons`
ou `C:/Dev/Odoo20/odoo` (jamais une recherche sur tout `C:/Dev/Odoo20`, 4 Go). Déjà confirmé :

- Sécurité : `security/ir.access.csv` (modèle `ir.access`), colonnes
  `id,name,model_id,group_id/id,operation,domain`, `model_id` = nom du modèle.
  `ir.model.access.csv` et `ir.rule` n'existent plus.
- Routes : `type='http'`, `'jsonrpc'` ou `'json2'` (`'json'` est obsolète).
- JS public : classe `Interaction`, registre `public.interactions`.
- Site courant : `request.env.website` ; `@web/core/browser/browser` obsolète, utilise `window`.
- Tests HTTP avec formulaire : `self.authenticate(None, None)` avant `self.csrf_token()`.

Skills dans `.claude/skills/`, charge seulement celui qui sert : `odoo-guidelines`,
`odoo-web-guidelines` (sous `static/`), `odoo-security`, `odoo-review`, `odoo-git` (commits
`[ADD] funeral_room: ...`).

## Modules

Détail (champs, routes, points d'extension) dans `docs/modules.md` : lis la ligne du module
avant d'y toucher. Modèles préfixés `ofunero.` (choix de Kevin) ; ne renomme rien. Un module
de base ne lit jamais les modèles d'un module qui dépend de lui.

| Module | Rôle | Dépend de |
|---|---|---|
| `funeral_deceased` | Dossier `ofunero.funeral.case`, contrat, achats, page d'avis | `website`, `sale`, `purchase` |
| `funeral_family` | Proches, démarches, déclaration de décès | `funeral_deceased` |
| `funeral_room` | Lieux, salles, réservations | `funeral_deceased` |
| `funeral_condolences` | Condoléances modérées | `funeral_deceased` |
| `funeral_portal` | Espace famille `/my/defunt/<id>`, invitations | `funeral_family`, `funeral_room`, `funeral_condolences` |
| `funeral_album` | Album photo, diaporama | `funeral_portal`, `partner_image_editor` |
| `funeral_screen` | Écrans du salon `/ecran/<clé>` : salle, accueil promo, prochains décès, porte, borne de messages | `funeral_album`, `funeral_room`, `funeral_condolences` |
| `funeral_shop` / `funeral_portal_shop` | Fleurs (dropship) et pont avec l'espace famille | `funeral_room`, `website_sale` |
| `funeral_prearrangement` | Forfaits, préarrangements, demande en ligne | `funeral_deceased`, `sale_management` |
| `funeral_trust` | Fidéicommis (loi A-23.001) | `funeral_prearrangement`, `account` |
| `funeral_meeting` | Écrans guidés de la rencontre famille | `funeral_family`, `funeral_room`, `funeral_trust`, `partner_image_editor` |
| `funeral_meeting_portal` | Pont : modèles d'invitation qui confirment la rencontre ou listent les documents à apporter | `funeral_meeting`, `funeral_portal` |
| `funeral_contract_sign` | Signature du contrat dans l'espace famille | `funeral_portal`, `funeral_trust` |
| `funeral_online_request` | Formulaire `/soumission`, accès portail dès une demande en ligne, suivi `/my/demandes` | `funeral_contract_sign` |
| `funeral_forms` | Formulaires et rapports du dossier (signés ou non) | `funeral_portal`, `account` |
| `funeral_project` | Tâches des items du contrat | `funeral_prearrangement`, `funeral_room`, `sale_project` |
| `funeral_stock` | Bons de sortie et demandes de prix des biens (une par dossier), retenus jusqu'au décès pour un préarrangement (facultatif) | `funeral_prearrangement`, `sale_stock`, `purchase_stock` |
| `funeral_staffing` | Personnel, véhicules, transports (app Opérations) | `funeral_project`, `hr`, `fleet` |
| `funeral_timeline` | **AGPL** : ligne du temps OCA | `project_timeline`, `funeral_staffing` |
| `funeral_map` | **AGPL** : carte OCA des transferts | `web_view_leaflet_map`, `funeral_staffing` |
| `funeral_website_demo` | Maison funéraire fictive de démo | plusieurs `funeral_*` |
| `partner_image_editor` | Éditeur de photo de contact | `web`, `html_editor` |
| `funeral_task_assist` | Tâches assistées : un bouton par étape (déclaration envoyée à la famille, validée, transmise ; accès famille), cochée toute seule | `funeral_staffing`, `funeral_portal`, `funeral_forms` |
| `funeral_obituary_newsletter` | Infolettre quotidienne des nouveaux avis de décès à une liste d'envoi | `funeral_deceased`, `mass_mailing` |
| `funeral_register` | Registre des activités funéraires (Loi A-5.02, art. 16), PDF par dossier ou par période | `ofunero_roles` |
| `ofunero_backend_theme` | Thème de l'interface de gestion (couleurs, polices, barre du haut) | `web` |
| `ofunero_roles` | Rôles Employé / Conseiller / Direction et menus (Ma journée, Familles, Fidéicommis, Réglages du salon) | `funeral_staffing`, `funeral_trust`, `funeral_meeting`, `funeral_forms`, `funeral_condolences`, `delivery`, `website_sale` |
| `ofunero_l10n_ca` | Numéros de compte (4 chiffres) du plan canadien, installé tout seul avec `l10n_ca` | `l10n_ca` |
| `ofunero_website` | Site vitrine, **base `ofunero` seulement** (port 8071) | `website_crm` |
| `vending` | Projet séparé : **n'y touche pas sans demande explicite** | |

Page d'avis de décès : spécification dans le canevas « Avis de décès – base Odoo 20 »
(https://claude.ai/artifact/Czeghsw4TBtGmKWNDkJyVF) ; reproduis-la en vrai QWeb sur
`website.layout`, sans coller le HTML. CSS préfixé `o_funeral_`, polices locales. Blocs ↔
champs : `docs/correspondance-champs.md`.

## Règles du projet

- Pages privées (espace famille, écran, diaporama) : passer `funeral_private_page` au rendu
  (aucun traceur) ; portraits via `get_portrait_stream`.
- Formulaire public : `csrf_token`, validation serveur, `sudo()` minimal et commenté.
- Données de test : `dev/seed_demo.py` (« [TEST] » ; mots de passe dans `*.local.env`, ignoré).
- Script dans l'odoo shell : `dev/odoo.ps1 shell <fichier>`, jamais `python odoo-bin shell < f`
  sans `PYTHONUTF8=1` (Windows lit stdin en cp1252 : « Ã© » en base). Réparer : `dev/fix_mojibake.py`.
- Pas de `.bak`, logs ni `__pycache__` dans git.

## Façon de travailler

1. Début de session : lis « État » dans `docs/plan-de-travail.md` ; tiens-la à jour.
2. Nouveau module, modèle ou changement de données : propose un plan court, Kevin le valide
   avant le code. Petite modif (texte, vue, style, bug évident) : fais-la et dis-le.
3. Une étape à la fois : `up`, vérification (navigateur ou tests), puis commit.
4. Tests (`tests/test_*.py`) pour toute logique métier et tout contrôleur public.
5. Si une consigne d'ici contredit le code d'Odoo 20, dis-le au lieu de choisir en silence.
