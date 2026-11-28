# Correspondance entre le canevas et les champs Odoo

Référence : canevas de design « Avis de décès – base Odoo 20 »
(https://claude.ai/artifact/Czeghsw4TBtGmKWNDkJyVF, `project/Main.dc.html`). Les attributs
`data-odoo-field` / `data-odoo-model` du canevas indiquent la source des données. Ce tableau
dit d'où vient chaque donnée **aujourd'hui** et ce qui manque.

Légende : ✅ existe et affiché · 🟡 existe mais à ajuster · ❌ manquant (à créer)

## Défunt (`res.partner`, module `funeral_deceased`)

| Bloc du canevas | Champ | État | Note |
|---|---|---|---|
| « En souvenir de » | `heading_label` | ✅ | Char traduisible. Vide : « En souvenir de ». |
| Nom | `name` | ✅ | |
| Années (1942 – 2026) | `birth_date`, `death_date` | ✅ | Le contrôleur calcule `birth_year` et `death_year`. |
| Photo | `image_1920` | ✅ | Sert aussi d'avatar du contact. Route publique `/avis-de-deces/<id>/photo` (sert `image_1024`). Silhouette si vide. |
| Texte de l'avis | `obituary_html` (Html, nettoyé, traduisible) | ✅ | Remplace l'ancien `obituary` (Text), migré en 20.0.1.2.0. |
| Biographie (« Sa vie ») | `biography` (Text) | ✅ | Pas dans le canevas ; affichée sous l'avis, une ligne par paragraphe. |
| Lieux de naissance et de décès | `birth_place`, `death_place` | ✅ | Pas affichés (déjà dans le texte de l'avis). |
| Imprimer / Partager | — | ✅ | Interaction `funeral_deceased.obituary_tools`. |
| Bloc « Faire un don en son nom » | `donation_partner_id` (Many2one `res.partner`), `donation_url` (Char) | ❌ | Fondation désignée par la famille et lien de don. Cacher le bloc si c'est vide. |
| Publication | `obituary_published` | ✅ | |
| Adresse de la page | `get_obituary_url()` | ✅ | `/avis-de-deces/<slug>-<id>` |
| Icônes (lampion, arbre, fleurs, message) | gabarit `funeral_deceased.icon` | ✅ | `t-call` avec `kind` et `size`. |

## Événements (`ofunero.service.event`, module `funeral_events`)

| Bloc | Champ | État | Note |
|---|---|---|---|
| Jour, date, mois | `date_start` | ✅ | En heure locale (`_to_local`). |
| Titre (Exposition, Cérémonie) | `event_type` | 🟡 | Libellé de la sélection. Le canevas dit « Cérémonie », la sélection dit « Funérailles » : on suit le canevas (étape 5). |
| Heures (14 h à 21 h) | `date_start`, `date_end` | ✅ | Format québécois, « Jeudi 3 décembre · 14 h à 21 h ». |
| Lieu et adresse | `location` (Char) | 🟡 | Un seul champ texte. Le modèle du lieu sera fait avec la boutique : c'est aussi le lieu de livraison (emplacement interne ou externe, à trancher). |
| Lien Itinéraire | `location` | 🟡 | Google Maps, adresse encodée. À refaire sur le lieu de livraison (boutique). |
| Bouton « Envoyer des fleurs » | — | ❌ | Reporté à la boutique en ligne. |
| Filtre | `state = confirmed` | ✅ | Défaut actuel `confirmed` : passer à `draft` (étape 5). |

## Messages de sympathie (`ofunero.condolence`, module `funeral_condolences`)

| Bloc | Champ | État | Note |
|---|---|---|---|
| Nom de l'auteur | `author_name` | ✅ | Saisi dans le formulaire. « Un proche » si `visibility = anonymous`. `author_id` : facultatif, rempli seulement par un employé. |
| Courriel | `author_email` | ✅ | Obligatoire, normalisé, jamais affiché. |
| Lien (Voisins, Ancienne élève…) | `relation` | ❌ | Selection (friend, colleague, student, family, neighbor, other). Select du formulaire dans le canevas. |
| Date | `date` | ✅ | « 25 novembre 2026 », en heure locale. |
| Texte | `message` | ✅ | Affiché entre « ». |
| Puce de geste (lampion, arbre, fleurs) | — | ❌ | `plant_tree` retiré le 28 novembre 2026, sans migration. Les gestes (arbre, don) seront repensés avec la boutique en ligne et l'achat commémoratif (étape 8). |
| Case « Message privé » | `visibility = family` | ✅ | Coché → `family`. |
| Modération | `state` | ✅ | Créé en `draft`, affiché si `published`. |

## Calculés (aucun champ stocké)

| Bloc | Calcul | État |
|---|---|---|
| Compteurs (3 lampions, 2 arbres, 2 bouquets) | À définir avec l'achat commémoratif (étape 8) | ❌ |
| Mur commémoratif | À définir avec l'achat commémoratif (étape 8) | ❌ |

## Formulaire (canevas)

| Élément | État | Note |
|---|---|---|
| Nom, courriel, message, message privé | ✅ | Validation serveur, champ piège, CSRF. |
| Lien avec le défunt | ❌ | Avec `relation`. |
| Boutons d'inspiration (Classique, Souvenir chaleureux, Sobre & court) | ❌ | JS (étape 7). |
| Choix du geste, résumé, zone de paiement | ❌ | Module de vente en ligne (étape 8, à part). |
| reCAPTCHA | ❌ | `google_recaptcha` est installé ; demande le jeton côté client (étape 7). |

## Gestes payants (paiement)

| Élément | Source proposée |
|---|---|
| Cartes « Arbre 35 $ », « Lampion 10 $ » | `product.product` (prix et description gérés dans Odoo, pas codés en dur) |
| Paiement | Module `payment` d'Odoo : transaction liée au message, fournisseur Stripe ou Moneris. Le message passe en attente de modération seulement après la confirmation du paiement. |
| Certificat pour la famille | Rapport QWeb PDF (étape ultérieure) |
