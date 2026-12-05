# Plan : portail famille

État : plan validé le 28 novembre 2026. P0 à P10, R1 à R3 et l'écran de salle faits.
P11 : revue de sécurité et essais faits le 29 novembre ; reste la mise en ligne
([mise-en-ligne.md](mise-en-ligne.md)). L'éditeur de photo a été validé par Kevin le 29 novembre.
Les champs de la déclaration restent à comparer au formulaire DEC-100.

> Depuis le 1er décembre 2026, tout est rattaché au **dossier funéraire** (`ofunero.funeral.case`,
> voir [plan-dossier-funeraire.md](plan-dossier-funeraire.md)) : « fiche du défunt » se lit
> « dossier », `<id>` est l'ID du dossier, et les proches de l'avis sont dans
> `ofunero.family.member` (sans contact sauf accès au portail).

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
| Proches pour l'avis | Prénom, nom, lien, conjoint, « décédé avant », ordre |
| Déclaration de décès | Défunt, parents, mariage, conjoint, déclarant |
| Accès | Qui se connecte et avec quel rôle |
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
| `funeral_family` | Prénom, nom et nom à la naissance sur `res.partner` ; accès (`ofunero.family.member`), proches de l'avis (`ofunero.obituary.relative`) et déclaration de décès (`ofunero.death.declaration`) |
| `funeral_portal` | Accès, invitations, tableau de bord et blocs, avec points d'extension |
| `funeral_album` | Photos, bloc du portail et bloc public sur l'avis |
| `funeral_portal_shop` | Fleurs reçues (installé avec le portail et la boutique) |

Aucun module de base ne lit les modèles d'un module qui dépend de lui (voir `CLAUDE.md`).

### Rôles

| Rôle | Droits |
|---|---|
| Responsable | Modifie les infos, les listes, les accès et tout l'album ; choisit les photos publiques |
| Contributeur | Ajoute des photos et gère les siennes |
| Lecteur | Consulte |
| Aucun accès | Accès retiré |

### Trois listes distinctes (décision de Kevin)

| | Accès au portail | Déclaration de décès | Proches pour l'avis |
|---|---|---|---|
| But | Se connecter | Formulaire officiel | Rédiger l'avis |
| Données | Prénom, nom, courriel, lien, rôle | Renseignements détaillés | Prénom, nom, lien |
| Contact Odoo | Oui | Non (simples champs) | Non |
| Remplie par | Salon ou responsable | Responsable, validée par le salon | Responsable ou salon |
| Visible par | Responsable et salon | Responsable et salon | Toute la famille invitée |

Une même personne peut figurer dans les trois. La déclaration reprend de la liste de l'avis
les noms du père, de la mère (prénom) et du conjoint (prénom).

### Accès au portail

- Le responsable invite un nouveau proche comme Contributeur ou Lecteur, change ou retire
  ces rôles et renvoie l'invitation. Le rôle Responsable reste au salon.
- Il ne modifie ni lui-même ni un autre responsable, ni le courriel d'un contact.
- Un courriel qui a déjà un compte n'est pas rattaché automatiquement : une activité demande
  au salon de faire le suivi.
- Limites : 50 accès par défunt, une invitation par proche aux 10 minutes, message de
  bienvenue par défaut seulement.
- Retirer un accès met le rôle à « Aucun accès » ; le compte n'est pas archivé.
- Le salon invite depuis la fiche du défunt (bouton « Inviter la famille », droit
  « Création de contacts »), avec un message de bienvenue modifiable.

### Proches pour l'avis

- Aucun contact ni compte créé. Liens, dans l'ordre d'affichage : `OBITUARY_RELATIONS`
  (`funeral_family`), de conjoint à « Autre » (avec précision).
- Ordre modifiable à l'intérieur d'un même lien. 200 proches au maximum.
- Le responsable ajoute, modifie et retire ; modifications et retraits sont notés sur la
  fiche du défunt.
- La liste ne modifie pas le texte de l'avis (brouillon généré : voir les suggestions).

### Déclaration de décès

Un formulaire par défunt, sur `/my/defunt/<id>/declaration` et sur la fiche du défunt
(bouton « Déclaration de décès »).

- Contenu tiré des aide-mémoire du Directeur de l'état civil (art. 126 CCQ), **à confirmer
  avec le formulaire DEC-100** : identité, sexe à l'acte de naissance (Masculin, Féminin, X),
  naissance, dernier domicile, décès (date, heure, lieu), état matrimonial, dernier mariage
  ou union, conjoint ou ex-conjoint, parents, déclarant. Disposition du corps (art. 125) :
  salon seulement. Ni NAS ni numéro d'assurance maladie.
- Préremplie à partir du contact du défunt, de la liste de l'avis et, sur le portail, du
  contact du responsable. Elle ne modifie pas la fiche du défunt.
- Prénom et nom : ceux du contact, sinon son nom coupé au premier espace, à vérifier. Un
  brouillon propose toujours ce que la fiche connaît dans les champs vides.
- Brouillon : le responsable remplit et enregistre. Soumise : activité pour le salon,
  lecture seule pour la famille. Validée : par le salon, avec la disposition du corps ;
  verrouillée jusqu'au retour en brouillon.
- Obligatoires pour soumettre : `FAMILY_REQUIRED_FIELDS`. Parents, conjoint et mariage sont
  facultatifs, car ils peuvent être inconnus.
- Droits : tout employé peut la lire et la modifier, sans la supprimer. La note sur la fiche
  du défunt ne reprend aucun renseignement. La page du portail n'est pas mise en cache.

### Album photo (`funeral_album`)

- Modèle `ofunero.album.photo` : photo (`image_1920` et dérivées), original, légende, ordre,
  ajoutée par. Page `/my/defunt/<id>/album`, bouton « Photos » sur la fiche du défunt.
- Tous les rôles voient l'album. Le responsable le gère en entier ; un contributeur ajoute
  des photos et modifie ou retire les siennes.
- JPEG, PNG et WebP, 15 Mo par photo, 50 millions de pixels, 200 photos par défunt. HEIC
  refusé avec un message (un iPhone convertit d'ordinaire en JPEG à l'envoi).
- Chaque photo est réenregistrée : redressée, sans GPS ni autres métadonnées, profil de
  couleur conservé. L'original en pleine résolution est gardé pour P8 et l'impression.
- Le script envoie les photos une à une ; sans lui, le formulaire les envoie ensemble
  (128 Mo au maximum par envoi).
- Ordre : réservé au responsable, par glisser la poignée ou boutons « Avant » et « Après ».
  Les nouvelles photos vont à la fin. Le salon glisse les cartes dans Odoo.
- Retouche (responsable, ou contributeur pour ses photos) : l'éditeur de
  `partner_image_editor` (recadrage, rotation, retournement, zoom), sans les fonctions de
  fond, chargé au premier usage (`funeral_album.assets_editor`). La version retouchée
  remplace la photo affichée ; « Rétablir l'original » revient à la copie d'origine.
- L'éditeur est traduit par son `fr.po` : il paraît en anglais si le site est en anglais.

### Photos publiques et diaporama

- `show_on_obituary` : décoché par défaut. Le responsable le change sur le portail (noté sur
  la fiche du défunt), le salon dans Odoo.
- L'avis publié montre les photos choisies (« Album souvenir », avant les messages), servies
  par `/avis-de-deces/<id>/album/<photo>/<taille>`. L'original n'est jamais public. Le
  canevas de design ne couvre pas ce bloc.
- Une photo publiée ne se modifie plus que par le responsable ou le salon ; le contributeur
  peut encore la retirer.
- Diaporama (`funeral_album.slideshow`, 6 secondes) : sur l'avis, sur le portail
  (`/my/defunt/<id>/album/diaporama`, tout l'album) et pour l'écran d'une salle, réservé aux
  employés (`/ofunero/album/<id>/diaporama`, tout l'album, bouton « Diaporama » du défunt).

### Fleurs reçues (`funeral_portal_shop`)

Responsable seulement (décision de Kevin, 29 novembre). Commandes payées des rassemblements
du défunt : expéditeur saisi, mot de la carte, fleurs, rassemblement. Ni prix, ni nom ou
courriel de l'acheteur.

### Démarches (responsable)

- Liste `ofunero.family.step`, tenue par le salon (menu « Démarches familiales »), cochée sur
  `/my/defunt/<id>/demarches` et visible sur la fiche du défunt.
- Liste de départ tirée de la page « Aide-mémoire : proches » de Québec.ca (mise à jour du
  4 novembre 2026). **Le salon doit la relire** ; les données ne sont pas réécrites aux mises
  à jour du module (`noupdate`).

### Courriel récapitulatif

- Tâche planifiée « Portail famille : courriel récapitulatif », quotidienne et **inactive** :
  le salon l'active dans Odoo quand le courriel sortant est prêt.
- Envoyé aux proches ayant un compte, seulement s'il y a du nouveau depuis le dernier envoi
  (ou l'invitation) : nombre de messages publiés, de rassemblements, de photos ajoutées par
  les autres et, pour le responsable, de commandes de fleurs. Aucun contenu.
- Chaque proche l'active ou l'arrête dans l'espace famille (activé par défaut).

### Écran de salle (`funeral_screen`)

Demandé et décidé par Kevin le 29 novembre : tout l'album, de 30 minutes avant la
réservation à 15 minutes après (réglable par salle). Adresse secrète par salle
(`/ecran/<clé>`), sans connexion, remplaçable. Hors de la plage, rien du défunt n'est servi.
Une photo ajoutée par la famille paraît à l'écran sans approbation. Guide :
`docs/ecran-de-salle.md`.

### Renseignements du défunt (responsable)

Prénom, nom, nom à la naissance et dates tant que l'avis n'est pas publié, puis demande de
correction (activité pour le salon, 5 en attente au maximum). Les lieux restent modifiables.

### Ce que toute la famille invitée voit

- Rassemblements à venir, confirmés et affichés sur l'avis.
- Messages publiés, privés compris ; jamais le courriel de l'auteur.
- La liste des proches pour l'avis.

### Contacts

- Les accès sont des contacts liés par `ofunero.family.member`, jamais par `parent_id`
  (hiérarchie des entreprises et des adresses), ni cochés « Défunt ».
- `name` est composé quand le prénom et le nom sont saisis tous les deux (ou à la création
  sans nom). Un seul des deux ne remplace jamais un nom existant.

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
| R1 | Le bloc des accès ne gère que les accès | La saisie détaillée des proches est retirée | ✅ |
| R2 | Liste des proches pour l'avis, côté salon et portail | La famille voit la liste, le responsable la tient | ✅ |
| R3 | Déclaration de décès, côté salon et portail | Le salon reçoit une déclaration complète | ✅ |
| P7 | Album : modèle, téléversement, légendes, suppression, limites | Les photos s'ajoutent depuis un téléphone | ✅ (à essayer sur un vrai téléphone) |
| P8 | Ordre (glisser et flèches), retouche, « rétablir l'original » | Prototype de l'éditeur de `partner_image_editor` validé d'abord | ✅ |
| P9 | Album sur l'avis et diaporama plein écran | Seules les photos choisies sont publiques | ✅ |
| P10 | Fleurs reçues, démarches, courriel récapitulatif | Blocs testés | ✅ |
| É1 | Écran de salle | L'album suit la réservation de la salle | ✅ (à essayer sur un appareil) |
| P11 | Revue de sécurité, tests mobiles, mise en ligne | Aucun point bloquant | Revue et essais ✅ ; mise en ligne à faire |

## Revue de sécurité (P11, 29 novembre)

Périmètre : modules `funeral_*` (et le correctif de `partner_image_editor`) ; `vending` exclu.

- Vérifié : aucun droit portail ou public sur les modèles funéraires, ni écriture d'un compte
  portail sur son contact par l'ORM ; le formulaire d'adresse du portail n'accepte aucun de nos
  champs ; routes d'écriture en POST avec CSRF ; la seule requête SQL est paramétrée ; aucun
  `Markup`, `eval` ni `innerHTML`.
- Corrigé : les pages privées ne chargent plus les traceurs ni le code personnalisé du site
  (l'adresse secrète d'un écran ou d'un fleuriste leur aurait été transmise) ; le portrait du
  défunt en JPEG est servi sans ses métadonnées.
- Accepté : tout employé voit les déclarations de décès et gère les accès des familles ; les clés
  secrètes figurent dans les journaux du serveur (voir le guide de mise en ligne).
- Essais : clé d'écran réelle, vues du salon et blocs du portail à 375 px dans le navigateur.
  Pas d'essai sur un vrai téléphone, une tablette ou un Raspberry Pi.

## Prérequis et limites

- Serveur de courriel sortant et adresse publique du site (`web.base.url`) pour les
  invitations.
- Le lien d'activation expire après 144 heures par défaut
  (`auth_signup.signup.validity.hours`) : prévoir « Renvoyer l'invitation ».
- Un courriel égale un compte : deux proches qui partagent une adresse n'ont qu'un accès. Un
  employé relié comme proche ouvre l'espace avec son compte, sans lien d'activation.
- Choix de la photo principale du défunt à partir de l'album : pas encore planifié dans une
  étape.

## À trancher en cours de route

- Montrer à la famille les rassemblements non affichés sur l'avis.
- Marque « remercié » sur les messages, « Envoyer des fleurs » et code QR depuis le portail
  (pas faits en P3 à P5).

## Suggestions pas encore planifiées

- Brouillon de l'avis généré à partir de la liste des proches (« Il laisse dans le deuil »).
- Approbation de l'avis par la famille avant publication, avec date et nom.
- Liste de remerciements exportable (messages et fleurs).
- Téléchargement de tout l'album en ZIP.
- Fin d'accès et conservation (lecture seule après 12 mois, puis archivage) et consentement
  pour les photos (Loi 25).
- Documents partagés (contrats, attestations) et rappel à l'anniversaire du décès.
