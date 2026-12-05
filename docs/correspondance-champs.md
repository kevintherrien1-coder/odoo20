# Correspondance entre le canevas et les champs Odoo

Référence : canevas de design « Avis de décès – base Odoo 20 »
(https://claude.ai/artifact/Czeghsw4TBtGmKWNDkJyVF, `project/Main.dc.html`). Les attributs
`data-odoo-field` / `data-odoo-model` du canevas indiquent la source des données. Ce tableau
dit d'où vient chaque donnée **aujourd'hui** et ce qui manque.

Légende : ✅ existe et affiché · 🟡 existe mais à ajuster · ❌ manquant (à créer) · ⏸ reporté

## Dossier funéraire (`ofunero.funeral.case`, module `funeral_deceased`)

L'avis est sur le dossier ; nom, dates et photo sont sur la personne (`partner_id`).

| Bloc du canevas | Champ | État | Note |
|---|---|---|---|
| « En souvenir de » | `heading_label` | ✅ | Char traduisible. Vide : « En souvenir de ». |
| Nom | `partner_id._get_obituary_name()` | ✅ | Prénom (nom usuel) nom : « Paul (Ti-Paul) Tremblay ». |
| Années (1942 – 2026) | `birth_date`, `death_date` | ✅ | Le contrôleur calcule `birth_year` et `death_year`. |
| Photo | `image_1920` | ✅ | Sert aussi d'avatar du contact. Route publique `/avis-de-deces/<id du dossier>/photo` (sert `image_1024`). Silhouette si vide. |
| Texte de l'avis | `obituary_html` (Html, nettoyé, traduisible) | ✅ | Sur le dossier. |
| Lieux de naissance et de décès | `birth_place`, `death_place` | ✅ | Pas affichés (déjà dans le texte de l'avis). |
| Imprimer / Partager | — | ✅ | Interaction `funeral_deceased.obituary_tools`. |
| Bloc « Faire un don en son nom » | — | ⏸ | Retiré pour l'instant (décision du 28 novembre 2026). |
| Publication | `obituary_published` | ✅ | |
| Adresse de la page | `get_obituary_url()` | ✅ | `/avis-de-deces/<slug>-<id>` |
| Icônes (lampion, arbre, fleurs, message) | gabarit `funeral_deceased.icon` | ✅ | `t-call` avec `kind` et `size`. |

## Rassemblements (`ofunero.room.booking`, module `funeral_room`)

Le canevas nomme ce modèle `ofunero.service.event`. Il a été remplacé par la réservation de
salle (choix de Kevin, 28 novembre).

| Bloc | Champ | État | Note |
|---|---|---|---|
| Jour, date, mois | `date_start` | ✅ | En heure locale (`_to_local`). |
| Titre (Exposition, Cérémonie) | `event_type` | ✅ | Libellé de la sélection (`funeral` = « Cérémonie »). « Rassemblement » si vide. |
| Heures (14 h à 21 h) | `date_start`, `date_end` | ✅ | Format québécois, « Jeudi 3 décembre · 14 h à 21 h ». |
| Lieu et adresse | `location_id` (nom, adresse du contact), `room_id` | ✅ | Sert aussi d'adresse de livraison des fleurs. |
| Lien Itinéraire | nom et adresse du lieu | ✅ | Google Maps, adresse encodée. |
| Bouton « Envoyer des fleurs » | dessertes, `product.supplierinfo` | ✅ | Module `funeral_shop` : la commande est liée au rassemblement (voir « Commandes de fleurs »). |
| Filtre | `show_on_obituary`, `state = confirmed` | ✅ | Coché par défaut pour une cérémonie avec défunt. L'objet et les notes ne sont jamais publiés. |

## Commandes de fleurs (module `funeral_shop`)

Hors canevas, sauf le bouton « Envoyer des fleurs ». Flux et décisions :
`docs/plan-boutique.md`.

| Élément | Champ | État | Note |
|---|---|---|---|
| Produit de fleuriste | `product.template.is_funeral_flower` | ✅ | Type « Biens », un seul fournisseur, route Dropship ajoutée. |
| Offre selon le lieu | `ofunero.delivery.service` (`funeral_room`), `product.supplierinfo` | ✅ | `supplier_id`, `delivery_fee`, `notice_hours`. Délai d'au moins 2 h. |
| Rassemblement et fleuriste | `sale.order.funeral_booking_id`, `funeral_supplier_id` | ✅ | Un rassemblement et un fleuriste par panier. |
| Carte | `sale.order.funeral_card_message`, `funeral_sender` | ✅ | 500 et 100 caractères au maximum. |
| Frais de livraison | `sale.order.line.is_funeral_fee` | ✅ | Gardés par nous, absents du bon de commande. |
| Livraison | `partner_shipping_id`, `commitment_date` | ✅ | Au lieu, 2 h avant. Si le lieu est la société, adresse de livraison sous son contact. |
| Bon de commande | `purchase.order.funeral_sale_order_id` | ✅ | Confirmé et envoyé au fleuriste, qui le confirme sur `/fleuriste/commande/<id>`. |
| Commandes d'un rassemblement | `ofunero.room.booking.flower_order_ids` | ✅ | Un changement au rassemblement crée une activité. |

## Messages de sympathie (`ofunero.condolence`, module `funeral_condolences`)

| Bloc | Champ | État | Note |
|---|---|---|---|
| Nom de l'auteur | `author_name` | ✅ | Saisi dans le formulaire. « Un proche » si `visibility = anonymous`. `author_id` : facultatif, rempli seulement par un employé. |
| Courriel | `author_email` | ✅ | Obligatoire, normalisé, jamais affiché. |
| Lien (Voisins, Ancienne élève…) | `relation` | ✅ | Selection facultative (friend, colleague, student, family, neighbor, other), libellés du select du canevas. Pas affiché si vide ou « Autre ». |
| Date | `date` | ✅ | « 25 novembre 2026 », en heure locale. |
| Texte | `message` | ✅ | Affiché entre « ». |
| Puce de geste (lampion, arbre, fleurs) | — | ⏸ | `plant_tree` retiré le 28 novembre 2026, sans migration. Les gestes (arbre, don) seront repensés avec la boutique en ligne et l'achat commémoratif (étape 8). |
| Case « Message privé » | `visibility = family` | ✅ | Coché → `family`. |
| Modération | `state` | ✅ | Créé en `draft`, affiché si `published`. |

## Calculés (aucun champ stocké)

| Bloc | Calcul | État |
|---|---|---|
| Compteurs (3 lampions, 2 arbres, 2 bouquets) | À définir avec l'achat commémoratif (étape 8) | ⏸ |
| Mur commémoratif | À définir avec l'achat commémoratif (étape 8) | ⏸ |

## Formulaire (canevas)

| Élément | État | Note |
|---|---|---|
| Nom, courriel, message, message privé | ✅ | Validation serveur, champ piège, CSRF. |
| Lien avec le défunt | ✅ | Select avec `relation`, option vide « Choisir… ». |
| Boutons d'inspiration (Classique, Souvenir chaleureux, Sobre & court) | ✅ | Interaction `funeral_condolences.condolence_presets`. Textes dans le gabarit (`data-text`), tournés au neutre (pas « elle »). |
| Choix du geste, résumé, zone de paiement | ⏸ | Module de vente en ligne (étape 8, à part). |
| reCAPTCHA | ✅ | v3 par `google_recaptcha` : `data-captcha="funeral_condolence"`, vérifié dans le contrôleur. Inactif tant qu'aucune clé n'est configurée. |

## Gestes payants (paiement)

| Élément | Source proposée |
|---|---|
| Cartes « Arbre 35 $ », « Lampion 10 $ » | `product.product` (prix et description gérés dans Odoo, pas codés en dur) |
| Paiement | Module `payment` d'Odoo : transaction liée au message, fournisseur Stripe ou Moneris. Le message passe en attente de modération seulement après la confirmation du paiement. |
| Certificat pour la famille | Rapport QWeb PDF (étape ultérieure) |
