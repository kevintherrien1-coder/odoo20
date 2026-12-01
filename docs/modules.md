# Modules du dépôt : détail

Lu au besoin (référencé par `CLAUDE.md`). Tiens-le à jour quand un module change de rôle.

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
