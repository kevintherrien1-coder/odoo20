# Plan : portail famille

État : plan validé le 28 novembre 2026. P0 à P6 faits, prochaine étape P7.

## But

Un espace privé par défunt, sur le portail d'Odoo (`/my/defunt/<id>`), pour les contacts liés
au défunt que le salon invite par un message de bienvenue (texte par défaut en français,
modifiable). Une personne liée à plusieurs défunts les voit dans une liste. Le canevas de
design ne couvre pas ce portail.

## Blocs

| Bloc | Contenu |
|---|---|
| Accueil | Photo, nom, années, lien vers l'avis, partage et code QR, message du salon |
| Prochains événements | Date, heure, lieu, salle, itinéraire, ajout au calendrier, envoi de fleurs |
| Album photo | Téléversement multiple, ordre, légendes, retouche, choix de la photo principale |
| Messages de sympathie | Messages publics et privés, marque « remercié » |
| Le défunt | Prénom, nom, nom à la naissance, dates et lieux |
| La famille | Parents, conjoint, enfants, frères et sœurs, et leurs accès |
| Fleurs reçues | Expéditeur et mot de la carte, sans les prix |
| Démarches | Liste à cocher gérée dans Odoo : Retraite Québec, RAMQ, Service Canada, SAAQ, institutions financières, recherche testamentaire |
| Nous joindre | Conseiller attitré, téléphone, adresse, demande de correction |

## Décisions du 28 novembre

1. **Invitations** : par le salon et par le responsable de la famille (changé à la demande
   de Kevin). Détails dans « Accès gérés par le responsable ».
2. **Modifications** : noms et dates du défunt modifiables directement tant que l'avis n'est
   pas publié, puis sur demande de correction. Le reste demeure modifiable.
3. **Messages privés** : visibles à la famille après modération par un employé, sans le
   courriel de l'auteur.
4. **Photos publiques** : masquées par défaut. Le responsable choisit lesquelles publier.

## Architecture

| Module | Rôle |
|---|---|
| `funeral_family` | Prénom, nom et nom à la naissance sur `res.partner` ; modèle `ofunero.family.member` (défunt, contact, lien, rôle, date d'invitation) ; onglet « Famille » |
| `funeral_portal` | Accès, invitations, tableau de bord et blocs, avec points d'extension |
| `funeral_album` | Photos, bloc du portail et bloc public sur l'avis |
| `funeral_portal_shop` | Fleurs reçues |

Aucun module de base ne lit les modèles d'un module qui dépend de lui (voir `CLAUDE.md`).

### Rôles

| Rôle | Droits |
|---|---|
| Responsable | Modifie les infos, la famille et tout l'album ; choisit les photos publiques |
| Contributeur | Ajoute des photos et gère les siennes |
| Lecteur | Consulte |
| Aucun accès | Simple lien familial (par exemple un parent décédé) |

### Accès gérés par le responsable

Choix faits au codage, à confirmer par Kevin :

- Il invite un nouveau proche (prénom, nom, courriel, lien) comme Contributeur ou Lecteur,
  et change ou retire ces rôles. Le rôle Responsable reste au salon.
- Il ne modifie ni lui-même ni un autre responsable, ni le courriel d'un contact.
- Un courriel qui a déjà un compte n'est pas rattaché automatiquement : une activité demande
  au salon de faire le suivi.
- Limites : 50 proches par défunt, une invitation par proche aux 10 minutes, message de
  bienvenue par défaut seulement. Chaque changement laisse une note sur la fiche du défunt.
- Retirer un accès met le rôle à « Aucun accès » ; le compte n'est pas archivé.

Le salon voit et invite depuis la fiche du défunt (bouton « Inviter la famille », droit
« Création de contacts »), avec un message de bienvenue modifiable.

### Édition par le responsable (P6)

Code : `funeral_portal/models/ofunero_family_edit.py`.

- Défunt : prénom, nom, nom à la naissance et dates tant que l'avis n'est pas publié, puis
  demande de correction (activité pour le salon, 5 en attente au maximum). Les lieux restent
  modifiables.
- Ajouter un proche : identité, dates, lien, et accès facultatif (« Aucun accès » par
  défaut ; courriel obligatoire avec un accès).
- Modifier la fiche d'un proche : identité, dates et lien. Jamais le courriel. Une date de
  décès retire le rôle.
- Fiche protégée si le contact a un compte, est responsable, défunt du salon, contact enfant,
  entreprise ou proche de plusieurs défunts, ou si le salon décoche « Fiche modifiable par la
  famille » (cochée par défaut pour un contact sans compte). À décocher pour un client
  existant.
- Le retrait d'un proche reste au salon.
- Chaque changement laisse une note « ancien -> nouveau » sur la fiche du défunt.

### Ce que la famille voit

- Rassemblements à venir, confirmés et affichés sur l'avis.
- Messages publiés, privés compris, pour tous les rôles ; jamais le courriel de l'auteur.
- Tous les proches par leur nom et leur lien ; courriels et rôles pour le responsable.

### Contacts de la famille

- Les parents, le conjoint, etc. sont des contacts liés par `ofunero.family.member`, jamais
  par `parent_id` (hiérarchie des entreprises et des adresses).
- Ils ne sont pas cochés « Défunt » (réservé aux dossiers du salon) ; la date de décès suffit.
- `name` est composé quand le prénom et le nom sont saisis tous les deux (ou à la création
  sans nom). Un seul des deux ne remplace jamais un nom existant.
- Ajouter un parent depuis le portail ne donne aucun accès.

### Sécurité

- Aucun droit `ir.access` du groupe portail sur les modèles funéraires.
- Contrôleurs `auth='user'`, une seule méthode de vérification d'appartenance et de rôle,
  404 sinon.
- CSRF, liste blanche des champs, chaque `sudo()` commenté.
- Un rôle ne suffit pas : la vérification d'accès (P2) refuse aussi un proche décédé. La
  contrainte de `ofunero.family.member` ne s'applique qu'à la saisie du rôle, pas à une date
  de décès ajoutée ensuite.
- Le portail ne cherche ni ne rattache jamais un contact existant par nom ou courriel. Il
  vérifie seulement si un compte utilise déjà un courriel.
- Le courriel d'invitation est créé par le superutilisateur : Odoo laisse chacun lire les
  messages qu'il a créés, et celui-ci contient le lien d'activation d'un autre.

## Étapes

Chaque étape : `-u` du module, tests, vérification, commit.

| Étape | Travail | Terminé quand | État |
|---|---|---|---|
| P0 | Corriger les documents et ajouter le portail au plan | Documents à jour | ✅ |
| P1 | `funeral_family` : champs, liens, onglet « Famille » | On saisit une famille dans Odoo | ✅ |
| P2 | Assistant « Inviter la famille » : contacts, rôle, bienvenue, renvoi, retrait | Un invité active son compte ; un autre défunt lui est inaccessible | ✅ |
| P3 | Carte « Espace famille » sur `/my`, liste, tableau de bord, mobile d'abord | Le portail s'ouvre selon le rôle | ✅ |
| P4 | Événements, fichier calendrier, coordonnées du salon | Seuls les rassemblements permis apparaissent | ✅ |
| P5 | Messages de sympathie | La famille voit les messages approuvés | ✅ |
| P6 | Édition du défunt et de la famille, historique des changements | Les modifications sont validées et tracées | ✅ |
| P7 | Album : modèle, téléversement, légendes, suppression, limites | Les photos s'ajoutent depuis un téléphone | |
| P8 | Ordre (glisser et flèches), retouche, « rétablir l'original » | Prototype de l'éditeur de `partner_image_editor` validé d'abord | |
| P9 | Album sur l'avis et diaporama plein écran | Seules les photos choisies sont publiques | |
| P10 | Fleurs reçues, démarches, courriel récapitulatif | Blocs testés | |
| P11 | Revue de sécurité, tests mobiles, mise en ligne | Aucun point bloquant | |

## Prérequis et limites

- Serveur de courriel sortant et adresse publique du site (`web.base.url`) pour les
  invitations.
- Le lien d'activation expire après 144 heures par défaut
  (`auth_signup.signup.validity.hours`) : prévoir « Renvoyer l'invitation ».
- Un courriel égale un compte : deux proches qui partagent une adresse n'ont qu'un accès. Un
  employé (utilisateur interne) ne peut pas être invité comme contact du portail.
- Photos (proposition, à confirmer en P7) : 15 Mo chacune, 200 par défunt, retrait des
  données GPS, gestion du format HEIC des iPhone.

## À trancher en cours de route

- Montrer à la famille les rassemblements non affichés sur l'avis.
- P10 : quels rôles voient les fleurs reçues.
- Marque « remercié » sur les messages, « Envoyer des fleurs » et code QR depuis le portail
  (pas faits en P3 à P5).

## Suggestions pas encore planifiées

- Approbation de l'avis par la famille avant publication, avec date et nom.
- Liste de remerciements exportable (messages et fleurs).
- Téléchargement de tout l'album en ZIP.
- Fin d'accès et conservation (lecture seule après 12 mois, puis archivage) et consentement
  pour les photos (Loi 25).
- Documents partagés (contrats, attestations) et rappel à l'anniversaire du décès.
