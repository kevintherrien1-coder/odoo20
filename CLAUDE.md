# Ofunero – modules Odoo 20 (avis de décès et événements funéraires)

Réponds en français québécois, direct, sans blabla. Le code, les noms techniques et les
messages de commit restent en anglais, selon les conventions d'Odoo. Le texte affiché aux
utilisateurs est en français.

## Environnement

- Windows 11, PowerShell. Dans les commandes, utilise des chemins avec des barres obliques
  (`C:/Dev/...`) : ils fonctionnent dans PowerShell comme dans Git Bash.
- Dépôt (ce dossier) : `C:/Dev/custom-addons/odoo20`, remote GitHub `origin`, branche `main`.
- Source d'Odoo 20 (lecture seule, ne jamais modifier) : `C:/Dev/Odoo20`.
  - Python : `C:/Dev/Odoo20/.venv/Scripts/python.exe`
  - Config : `C:/Dev/Odoo20/odoo.conf` (base `odoo`, port 8069, `dev_mode = all`).
    **Contient des mots de passe : ne jamais afficher, copier ni commiter son contenu.**
  - `addons_path` = `C:/Dev/Odoo20/addons,C:/Dev/custom-addons/odoo20`
- Site local : http://localhost:8069

### Commandes

```
# Mettre à jour un module (Odoo arrêté)
C:/Dev/Odoo20/.venv/Scripts/python.exe C:/Dev/Odoo20/odoo-bin -c C:/Dev/Odoo20/odoo.conf --dev=xml -u funeral_deceased --stop-after-init

# Lancer les tests d'un module
C:/Dev/Odoo20/.venv/Scripts/python.exe C:/Dev/Odoo20/odoo-bin -c C:/Dev/Odoo20/odoo.conf --dev=xml -u funeral_deceased --test-enable --test-tags /funeral_deceased --stop-after-init
```

- `--dev=xml` remplace `dev_mode = all` pour la commande : sans ça, l'autoreload relance
  Odoo pendant un `-u` (segfault ou verrou de base). Ne modifie aucun fichier pendant
  l'exécution.
- Dans Git Bash, préfixe la commande par `MSYS_NO_PATHCONV=1`, sinon `/funeral_deceased`
  devient un chemin Windows. Pas nécessaire dans PowerShell.

Avec `dev_mode = all`, les gabarits XML sont relus à chaud. Un changement de modèle Python,
de champ, de manifeste ou de sécurité exige un `-u` et un redémarrage.

## Odoo 20 : vérifier dans le code, ne pas deviner

Odoo 20 est récent. Tes connaissances viennent surtout des versions 16 à 18 et plusieurs
choses ont changé. Avant d'utiliser une API, un widget, un attribut de vue ou un pattern
JavaScript, **trouve un exemple dans `C:/Dev/Odoo20/addons` ou `C:/Dev/Odoo20/odoo`** et
fais pareil. Points déjà confirmés :

- Sécurité : `security/ir.access.csv` (modèle `ir.access`), colonnes
  `id,name,model_id,group_id/id,operation,domain`. L'ancien `ir.model.access.csv` et
  `ir.rule` n'existent plus. Détails : skill `odoo-guidelines`, section Access rights.
- Routes : `type='http'`, `'jsonrpc'` ou `'json2'` (`'json'` est obsolète).
- JS public du site web : regarde comment `C:/Dev/Odoo20/addons/website/static/src` le fait
  aujourd'hui avant d'en écrire (classe `Interaction`, registre `public.interactions`).
- Site courant : `request.env.website` (`request.website` n'existe plus). Le site par
  défaut est `base.default_website` : le modèle `website` est dans `base`.
- `@web/core/browser/browser` (`browser`) est obsolète : utilise `window`.
- `ir.access.csv` : la colonne `model_id` contient le nom du modèle (`ofunero.condolence`),
  pas un ID XML.
- Tests HTTP avec formulaire : `self.authenticate(None, None)` avant `self.csrf_token()`.

## Skills Odoo officiels (dans `.claude/skills/`)

Copiés tels quels de `C:/Dev/Odoo20/skills`. Utilise-les systématiquement :

- `odoo-guidelines` : avant d'écrire ou de modifier un fichier hors de `static/`
- `odoo-web-guidelines` : JS, SCSS et gabarits Owl sous `static/`
- `odoo-security` : contrôleurs, routes `auth='public'`, `sudo()`, `ir.access`
- `odoo-review` : revue d'un module ou d'un diff
- `odoo-git` : format des messages de commit (`[ADD] funeral_room: ...`)

## Modules du dépôt

| Module | Rôle | Dépend de |
|---|---|---|
| `funeral_deceased` | Étend `res.partner` (défunt, dates, lieux, `heading_label`, `obituary_html`, photo dans `image_1920`; pas de biographie), page publique `/avis-de-deces/<slug>-<id>`, gabarit d'icône `funeral_deceased.icon` | `website` |
| `funeral_family` | Prénom, nom et nom à la naissance sur `res.partner`; deux listes distinctes : accès au portail (`ofunero.family.member` : contact, lien, rôle) et proches à nommer dans l'avis (`ofunero.obituary.relative`, sans contact). Déclaration de décès (`ofunero.death.declaration`, renseignements sensibles : ne pas les recopier dans les notes ni les exposer ailleurs). Voir `docs/plan-portail.md`. | `funeral_deceased` |
| `funeral_portal` | Espace famille `/my/defunt/<id>` : invitations (assistant sur le défunt), accès, proches de l'avis, déclaration de décès et démarches tenus par le responsable, courriel récapitulatif (tâche planifiée inactive par défaut ; extension par `_get_digest_news`), rassemblements, messages. Aucun droit portail sur les modèles : contrôleur avec `_get_family_member`. Blocs ajoutés par héritage de `_prepare_family_values` et des conteneurs `#o_funeral_portal_main` / `#o_funeral_portal_side`. | `funeral_family`, `funeral_room`, `funeral_condolences`, `portal`, `auth_signup` |
| `funeral_screen` | Écran de salle : adresse secrète par salle (`/ecran/<clé>`, sans connexion) qui montre l'album du défunt pendant la réservation. Tout passe par `_get_screen_room` puis `_get_screen_booking`. Guide : `docs/ecran-de-salle.md`. | `funeral_album`, `funeral_room` |
| `funeral_portal_shop` | Pont : fleurs reçues dans l'espace famille, pour le responsable (sans prix ni acheteur), et dans son courriel récapitulatif. Installation automatique. | `funeral_portal`, `funeral_shop` |
| `funeral_album` | Album photo du défunt (`ofunero.album.photo`) : envoi depuis le portail, légendes, ordre, retouche (éditeur de `partner_image_editor`) et retrait selon le rôle ; photos réenregistrées sans métadonnées, original conservé et jamais public ; seules les photos `show_on_obituary` paraissent sur l'avis publié ; diaporama plein écran. Vue salon par le bouton « Photos ». | `funeral_portal`, `partner_image_editor` |
| `funeral_room` | Lieux (`res.partner` avec `is_funeral_location`), salles `ofunero.room` (rattachées à un lieu), réservations `ofunero.room.booking` (lieu, salle facultative, calendrier, chevauchement refusé), dessertes `ofunero.delivery.service` (fournisseur par lieu : frais, délai, consignes). Menu « Salles », bouton « Salles » sur le défunt, bloc des rassemblements sur la page (`show_on_obituary`, coché par défaut pour les cérémonies). N'utilise pas `stock.location` (inventaire). | `funeral_deceased` |
| `funeral_shop` | Commande de fleurs à partir de l'avis : produits `is_funeral_flower` (un seul fournisseur, route Dropship), panier lié au rassemblement avec frais de la desserte, paiement immédiat seulement, PO confirmé et envoyé au fleuriste (page `/fleuriste/commande/<id>` avec jeton, confirmation par POST), livraison demandée 2 h avant, activités pour les cas à traiter. | `funeral_room`, `website_sale`, `stock_dropshipping` |
| `funeral_condolences` | Modèle `ofunero.condolence` (auteur saisi, `relation`, visibilité, modération), formulaire public et bloc des messages | `funeral_deceased` |
| `partner_image_editor` | Bouton d'édition sur la photo d'un contact : recadrage, rotation, retournement, zoom (Cropper.js de `html_editor`), fond de couleur, dégradé ou image (`image_composer.js`) et retrait du fond (`background_remover.js` : MODNet + onnxruntime-web dans `static/lib/`, chargés au premier usage). Tout dans le navigateur. Tests hoot : `/web/tests?debug=assets&filter=@partner_image_editor`. | `web`, `html_editor` |
| `ofunero_website` | Site vitrine d'Ofunero (services offerts aux maisons funéraires) : accueil, `/services`, `/a-propos`, `/demo` (formulaire qui crée une piste `crm.lead`), pied de page. À installer dans la base séparée `ofunero` (config `ofunero-site` du `launch.json`, port 8071), jamais dans celle d'une maison funéraire. | `website_crm` |
| `vending` | Machine distributrice (projet séparé : n'y touche pas sans demande explicite) | `product`, `stock`, `website`, `payment` |

Les modèles portent le préfixe `ofunero.` (choix de Kevin, issu du canevas de design),
même si les modules s'appellent `funeral_*`. Ne renomme pas les modules sans demande.

Extension de la page : `funeral_deceased` fournit le gabarit `deceased_obituary_page` et la
méthode `_prepare_obituary_values` du contrôleur (`controllers/obituary.py`). Les autres
modules héritent du contrôleur et du gabarit, ancrés sur `aside#o_funeral_side` (colonne de
gauche) et `div#o_funeral_main` (colonne principale). Aucun module de base ne lit les
modèles d'un module qui dépend de lui. Les heures passent par `_to_local` (fuseau du
contact de la société du site, `America/Toronto` par défaut).

## Page d'avis de décès : référence visuelle

- Seule référence : le canevas de design épinglé « Avis de décès – base Odoo 20 »
  (https://claude.ai/artifact/Czeghsw4TBtGmKWNDkJyVF, fichier `project/Main.dc.html`, icônes
  dans `project/Icone.dc.html`), y compris pour les noms de modèles et de champs. L'ancienne
  maquette HTML a été supprimée. Il sert de **spécification** : reproduis
  le rendu et le comportement, mais en vrai QWeb, en SCSS déclaré dans `assets` et avec le
  pattern JS d'Odoo 20. Ne le colle pas tel quel.
- Correspondance entre blocs et champs, et champs manquants : `docs/correspondance-champs.md`.
- Mise en ligne : `docs/mise-en-ligne.md`.
- Ordre de travail : `docs/plan-de-travail.md`. Sa section « État » dit ce qui est fait et
  ce qui reste à faire : lis-la au début de chaque session et tiens-la à jour.
- Classes CSS : préfixe `o_funeral_`, nommage plat (`o_funeral_event_title`), même si le
  canevas utilise `ofn-*`. Les variables SCSS (`$o-funeral-*`) sont définies dans
  `funeral_deceased/static/src/scss/obituary.scss` et réutilisées par les autres modules
  (même bundle `web.assets_frontend`). Polices Inter et Fraunces : dans
  `funeral_deceased/static/fonts/` (pas de lien Google Fonts).
- La page doit utiliser le layout du site (`website.layout`) et non une page HTML autonome,
  pour garder l'en-tête, le pied de page et l'éditeur du site.

## Règles du projet

- **Paiement** : uniquement par le module `payment` d'Odoo (fournisseur Stripe ou autre).
  Jamais de champ de numéro de carte, de date d'expiration ou de CVC dans nos gabarits.
- **Pages privées** (espace famille, écran de salle, diaporama, page du fleuriste) : le
  contrôleur passe `funeral_private_page` au rendu, pour qu'aucun traceur ni code
  personnalisé du site ne soit chargé. Un portrait se sert par `get_portrait_stream`.
- **Essais dans le navigateur** : `dev/seed_demo.py` crée les données « [TEST] » et les comptes
  de test (mots de passe dans un fichier ignoré par git) ; `SEED_DEMO=remove` les désactive.
- **Formulaire public** : `csrf_token` obligatoire, validation côté serveur, aucun `sudo()`
  plus large que nécessaire, avec un commentaire qui explique chaque `sudo()`. Les messages
  sont créés en `draft` et publiés après modération.
- Ne jamais toucher à `C:/Dev/Odoo20`. Tout ce qui est propre au projet va dans ce dépôt.
- Pas de fichiers `.bak`, de logs ni de `__pycache__` dans git (voir `.gitignore`).

## Façon de travailler

1. Explore et propose un plan avant de coder. Kevin valide le plan.
2. Une étape à la fois (un modèle, un gabarit, un contrôleur…). Après chaque étape :
   `-u` du module, vérification dans le navigateur ou les tests, puis commit.
3. Ajoute des tests (`tests/test_*.py`, importés dans `tests/__init__.py`) pour toute
   logique métier et pour le contrôleur public.
4. Si une consigne de ce fichier contredit ce que tu vois dans le code d'Odoo 20, dis-le
   au lieu de choisir en silence.
