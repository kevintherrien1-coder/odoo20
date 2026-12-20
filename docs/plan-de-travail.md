# Plan de travail : page d'avis de décès Odoo 20

## État au 20 décembre 2026 (à lire en premier)

On commite après chaque étape. Tests :
`--test-tags /funeral_deceased,/funeral_family,/funeral_room,/funeral_condolences,/funeral_shop,/funeral_portal,/funeral_album,/funeral_portal_shop,/funeral_screen,/funeral_prearrangement,/funeral_trust,/funeral_meeting,/funeral_contract_sign,/funeral_online_request,/funeral_forms,/funeral_project,/funeral_staffing,/funeral_timeline,/funeral_map,/funeral_website_demo,/ofunero_roles`.

### Fait

- **Types d'écran** (20 décembre, plan validé par Kevin) : dans la salle, accueil avec images
  promotionnelles, prochains décès, devant la salle, borne de messages de sympathie avec un clavier
  branché (aucun clavier à l'écran). Les trois derniers montrent tous les événements, même non
  publiés ; transferts et préparations sur demande (case de l'écran). Guide :
  `docs/ecran-de-salle.md`. Branche `feat/screen-types` poussée, pas fusionnée
  dans `main` ; en ligne sur demo.ofunero.com depuis le 20 décembre. À faire :
  essayer sur un vrai Pi avec un clavier, bloquer les raccourcis du clavier de la borne. À relire
  par Kevin.

- **Plan comptable numéroté et droits de la Direction** (19 décembre, « oui et oui » de Kevin) :
  nouveau module `ofunero_l10n_ca`, qui donne un numéro de 4 chiffres aux 149 comptes du plan
  canadien de chaque nouvelle base de salon ; une société qui a déjà des écritures ne change pas. Le
  rôle Direction a la comptabilité complète ; rien ne change pour Conseiller et Employé. Essayé dans une
  base neuve et dans `ofunero_compta_test` : clôture 2026 recalculée par un utilisateur Direction. À
  relire par Kevin, numéros à faire valider par un comptable.

- **Comptabilité, phase B : modules OCA** (15 décembre, choix de Kevin « Phase A puis B ») :
  relevé bancaire importé (OFX, CSV, Excel) et lettré à l'écran, rapports (balance, grand livre, âge
  des comptes, postes ouverts, journaux, taxes) en PDF et Excel, relevés clients, rapports MIS et
  budgets, verrouillage, immobilisations, clôture d'exercice. Liste, usage et limites :
  `docs/modules.md`, « Comptabilité (modules OCA) » ; sources et modifications : `oca/README.md`.
  Commits 0c267c2, 3cb7902, 1088f41, 73264fa. Installés **seulement** dans `ofunero_compta_test`
  (port 8072) ; la base `odoo` n'a pas bougé. Essayé avec de vraies écritures : frais de banque de
  12,50 $ lettrés à l'écran ; corbillard de 85 000 $ acheté le 1er juillet, dégressif 30 %,
  amortissement 2026 de 12 854,79 $ comptabilisé ; clôture 2026 calculée et laissée en brouillon (perte
  de 8 347,29 $ virée aux bénéfices non répartis). Quelques tests OCA échouent ici sur des libellés
  anglais, des délais d'écran ou la société canadienne (détail dans `oca/README.md`).
  Plusieurs de ces modules viennent de demandes de fusion OCA pas
  encore fusionnées : les resynchroniser quand elles le seront. À relire par Kevin et par un
  comptable avant un vrai salon.

- **Comptabilité, phase A : plan canadien et TPS/TVQ** (15 décembre, choix de Kevin « Phase A
  puis B ») : `funeral_website_demo` dépend de `l10n_ca` ; sur une base sans écriture, il charge
  le plan `ca_2023` (province QC), met « 14.975% TPS+TVQ » (vente et achat) sur les items, rien
  sur les débours, et ajoute un journal « Petite caisse » (Odoo 20 n'en crée plus). Les taxes
  faites à la main (sans compte : la taxe tombait dans le revenu) sont archivées si le plan
  canadien est chargé. La base `odoo` a déjà des écritures en plan générique : **rien n'y change**
  (avertissement dans le journal), il faut une base neuve. Contrôlé dans la base
  `ofunero_compta_test` (Canada, fr_CA, port 8072, mot de passe dans
  `dev/ofunero_compta_test.local.env`) : facture « Crémation directe » TPS 184,75 $ en « TPS
  perçue » et TVQ 368,58 $ en « TVQ perçue », facture fournisseur TPS/TVQ en « TPS payée » /
  « TVQ payée ». Marche à suivre : `docs/mise-en-ligne.md`, « Comptabilité d'une nouvelle base de
  salon ». À relire par Kevin.

- **Corrections de l'audit de sécurité** (15 décembre, demande de Kevin) : rôles appliqués aux droits (ofunero_roles : l'Employé lit les dossiers, proches, salles et réservations et fait avancer ses transferts ; déclarations, formulaires, signatures, contrats, condoléances, photos au Conseiller ; utilisateur interne sans rôle = aucun dossier), aperçu employé réservé au Conseiller, contrat au portail pour les responsables et le répondant seulement, pas de suppression au fidéicommis pour les conseillers, plafonds sur les condoléances et le préarrangement, écran de salle en https seulement, vending (POST + CSRF), liste `docs/deploiement-securite.md`. Pas fait (décisions produit) : modération des photos avant l'écran, énumération de comptes. À relire par Kevin.

- **Soumission et préarrangement en ligne** (14 décembre, plan validé par Kevin : dossier plutôt
  que CRM, paiement en ligne plus tard) : une demande en ligne retrouve le contact existant
  (même courriel, prénom, nom) au lieu d'en créer un ; nouveau module `funeral_online_request` :
  formulaire `/soumission` (planifier d'avance ou décès) qui crée un dossier et un appel à faire,
  compte portail et courriel de confirmation dès toute demande, page `/my/demandes` qui suit la
  demande jusqu'au contrat à signer, au délai de 30 jours et aux paiements. Liens sur le site
  démo. Pas fait : paiement en ligne après les 30 jours (module `payment`, à brancher sur la
  fiducie). À relire par Kevin.

- **Photos par code QR à l'écran de salle** (13 décembre, plan validé par Kevin, choix
  « Responsable de la famille ») : pendant une réservation, l'écran montre un code QR (case
  « Code QR pour ajouter des photos » sur la salle). Le proche qui le balaie remplit un court
  formulaire ; le responsable de la famille reçoit un courriel et accepte ou refuse dans l'Espace
  famille (« Demandes pour ajouter des photos ») ; accepté, le proche est invité avec le rôle
  « Aider » et ajoute ses photos. Le salon peut aussi répondre depuis le dossier (onglet Famille),
  et reçoit une activité s'il n'y a aucun responsable. Le code s'affiche même si l'avis n'est
  pas publié (choix de Kevin, même jour).
  Essayé dans le navigateur (écran et formulaire sur téléphone) ; **pas essayé avec un vrai
  téléphone devant un vrai écran**. À relire par Kevin.

- **Messages de sympathie dans l'espace famille** (13 décembre, demande de Kevin, choix
  « Lien mailto ») : le responsable voit le courriel de l'auteur, « Répondre par courriel » ouvre
  sa propre messagerie avec l'objet rempli (rien n'est envoyé par Odoo), et il peut masquer un
  message de l'avis de décès public (la famille le voit encore) ou le remettre ; le salon a les
  mêmes boutons sur la fiche du message. Le formulaire public dit que le courriel n'est jamais
  publié et peut servir à répondre. À relire par Kevin.

- **Carte SD de l'écran de salle** (12 décembre, choix de Kevin, qui remplace PiSignage) :
  `pi/room_screen/` installe sur Raspberry Pi OS Lite un Chromium seul en kiosque, l'adresse lue
  dans `ecran.txt`, un watchdog et une surveillance qui recharge la page muette (jamais sans
  réseau). Essayé avec Chrome sur Windows ; sur un Pi 2 B, Kevin confirme que la page s'affiche. Étape 2 faite le même jour (plan validé par Kevin) : le Pi se jumelle par un code,
  la salle se choisit dans Odoo (`ofunero.screen`), statut, « Recharger » et « Redémarrer ».
  Essayé avec le Pi simulé et l'Odoo de développement ; sur le Pi 2 B, le programme à jour affiche une page sans
  curseur ; **jumelage pas essayé sur un vrai Pi**.
  « Capture d'écran » sur la fiche de l'écran (12 déc.), essayée avec un Pi simulé seulement ;
  la capture à la main (`grim`, installé par `install.sh`) fonctionne sur le Pi de Kevin.
  19 déc. : `pi/prepare_card.ps1` prépare une carte qui s'installe seule au premier démarrage
  (remplace l'image toute prête, WSL ne s'installant pas sur son PC) ; **pas essayé sur un vrai
  Pi**.
  À relire par Kevin.

- **Modèles de l'invitation de la famille** (12 décembre, choix de Kevin « Choix + heure et lieu
  du rendez-vous ») : le dossier garde l'heure et le lieu de la rencontre (`funeral_meeting`) ;
  « Inviter la famille » offre un « Modèle de courriel » (`funeral_portal`) ; le pont
  `funeral_meeting_portal` ajoute « invitation + confirmation de la rencontre » et « invitation +
  documents à apporter ». Les boutons Inviter / Renvoyer par proche gardent l'invitation habituelle.
  Ensuite (choix de Kevin « Une boîte Message + aperçu ») : l'objet et le message du modèle
  s'affichent remplis pour le dossier, modifiables, avec un aperçu ; « Bonjour », le bouton
  d'accès et la signature restent ajoutés pour chaque proche.
  Les proches à inviter sont une liste à cocher (plus de boîte « Ajouter une ligne », qui
  n'affichait que l'ID faute de vue liste) ; un proche déjà invité peut recevoir la confirmation.
  À relire par Kevin.

- **Infolettre des avis de décès** (`funeral_obituary_newsletter`, 12 décembre) : chaque jour à
  l'heure du salon (18 h par défaut), les avis publiés depuis la dernière infolettre partent à la
  liste choisie (onglet « Infolettre des avis » de la société) ; rien sans nouvel avis. Installe
  `mass_mailing`. Inactif tant que le salon ne l'active pas ; les liens suivent le domaine du site.
- **Rôles et menus** (`ofunero_roles`, 12 décembre, lot 1 de l'audit UX
  https://claude.ai/artifact/Tgkp48VUNCUQWUfXev8Dhh) : rôles Employé, Conseiller, Direction ;
  apps Ma journée (première, donc accueil sur Mon tableau), Familles, Fidéicommis, Réglages du
  salon ; apps Odoo standards réservées à Direction.
- **Tableau du jour fiable** (lot 2, 12 décembre) : un seul rappel « Rencontre » par dossier
  (type d'activité `funeral_meeting.mail_activity_type_meeting_followup`, migration qui retire
  les doublons) ; une opération autre qu'un transfert n'est jamais en retard et quitte le tableau
  le lendemain ; responsable d'une opération = conseiller du dossier (OdooBot remplacé) ;
  liste des transferts pour le chauffeur ; colonne « Quand » (sans heure pour un rappel).
  Lot 3 (12 décembre), partie vue : contrat lisible ouvert depuis le dossier
  (`ofunero_roles.sale_order_view_form_contract`), fiche dossier à 5 onglets, date et lieu des
  funérailles repris de la cérémonie, étape du dossier avancée par une tâche planifiée
  (Arrangements → Service → Disposition). Tâches (lot 3, même jour) : `project.task.staff_role_id` (Conseiller → conseiller du
  dossier ; autre rôle → filtre « À prendre (mes rôles) » de Ma journée) et `auto_close`
  (opération finie ou transfert complété, avis publié ; déclaration validée et formulaires
  remis via `ofunero_roles`), cron horaire ; bandeau quand un item du contrat
  (`product.template.funeral_disposition_type`) ne correspond pas à la disposition.
  Tâche assistée (même jour, module `funeral_task_assist`) : « Démarches administratives »
  en 4 étapes à bouton, cochées toutes seules ; recette à étendre à l'avis, aux formulaires
  à signer et aux copies de l'acte.
  Lot 4 à faire. Non fait : « 3 records » vient du client web d'Odoo (fr_CA).
- **Étape 1 (audit)** : faite. Les 3 corrections prioritaires sont appliquées :
  - formulaire public sécurisé : plus aucun `res.partner` créé ni cherché, nom et courriel
    saisis stockés sur le message, validation serveur (longueurs, `email_normalize`), champ
    piège, `sudo()` commentés ;
  - heures en heure locale (`_to_local`, fuseau du contact de la société du site,
    `America/Toronto` par défaut) et format « 14 h », « 14 h 05 » ;
  - page sur `website.layout`, SCSS dans `static/`, polices locales, classes `o_funeral_*`.
- **Étape 2 (bloquants)** : faite avec l'étape 1 (`depends` sans `base`, `.bak` supprimé).
- **Étape 3 (dépendances)** : faite. `_prepare_obituary_values` dans
  `funeral_deceased/controllers/obituary.py`, héritage du contrôleur et du gabarit
  (`aside#o_funeral_side`, `div#o_funeral_main`) par `funeral_events` et
  `funeral_condolences`.
- **Étape 4 (page de base)** : faite. Bandeau (`heading_label`, nom, années), photo,
  Imprimer/Partager (interaction JS), texte de l'avis.
- **Adoption des noms du canevas** : `ofunero.service.event`, `ofunero.condolence`,
  `image_1920` (photo du défunt = avatar du contact), `obituary_html` (Html). Migration
  `funeral_deceased` 20.0.1.2.0. Les modules gardent leur nom `funeral_*`.
  `ofunero.service.event` a ensuite été remplacé par `ofunero.room.booking`.
- **Étape 5 (événements), réduite** : libellé « Cérémonie ». Remplacée ensuite par la
  réservation des salles (états « Réservée » et « Annulée », fin après le début).
- **Étape 6 (messages)** : champ `relation` (sélection facultative, validée côté serveur),
  affiché sous le nom de l'auteur sauf « Autre ».
- **Étape 7 (formulaire)** : select « Lien avec le défunt », boutons d'inspiration
  (interaction `funeral_condolences.condolence_presets`), reCAPTCHA v3 par `google_recaptcha`
  (`data-captcha="funeral_condolence"` + `_verify_request_recaptcha_token` dans le
  contrôleur ; inactif tant qu'aucune clé n'est configurée).
- **Restes de l'audit** : `application: False`, compteurs en `_read_group`, contrainte
  `death_date >= birth_date`, redirection 301 vers l'adresse canonique. La modération reste
  ouverte à tous les employés, y compris la lecture des messages « famille » (choix de Kevin).
- **Retraits et reports du 28 novembre** :
  - bloc « Sa vie » et champ `biography` ; ancienne maquette `docs/maquette/` (seul le
    canevas épinglé fait foi) ; bloc « Faire un don en son nom » retiré pour l'instant ;
  - `plant_tree` retiré sans migration : gestes (arbre, don), compteurs, mur commémoratif et
    puces de geste attendent l'achat commémoratif (étape 8) ;
  - le modèle du lieu, le lien Itinéraire et le bouton « Envoyer des fleurs », d'abord
    reportés, ont été faits le même jour : le lieu est un contact (`location_id`, case
    « Établissement interne »).

- **Réservation des salles** (`funeral_room`, 28 novembre) : la réservation remplace les
  événements (module `funeral_events` désinstallé et retiré). Salle ou lieu externe,
  calendrier, conflit refusé, bouton « Salles » sur le défunt, case « Afficher sur l'avis
  de décès » (cochée par défaut pour les cérémonies). Synchro Outlook non faite. Les étapes
  plus bas qui nomment `funeral_events` sont historiques.

- **Lieux et fournisseurs** (`funeral_room` 20.0.3.0.0, 28 novembre) : lieu (contact) >
  salles, réservation sur un lieu, dessertes par fournisseur. Migration des données
  existantes vers le contact de la société.
- **Bouton des fleurs** (`funeral_shop`, 28 novembre) : bouton seulement si un fournisseur
  dessert le lieu, que son délai est respecté et qu'il a des produits publiés
  (`product.supplierinfo`) ; la page n'affiche que ces produits.
- **Commandes de fleurs** (`funeral_shop` 20.0.2.0.0, 28 novembre) : plan dans
  `docs/plan-boutique.md`, codé et testé. Avant la mise en ligne : moteur PDF
  (wkhtmltopdf, sans lui une vente payée n'est pas confirmée), serveur de courriel sortant,
  adresse publique du site (`web.base.url`), vrai fournisseur de paiement, taxes et pays de
  la société. La boutique générale (`/shop`) montre encore les fleurs.
- **Étape 9 (tests)** : écrits au fil des étapes dans les 4 modules `funeral_*` (page non
  publiée en 404, message créé en brouillon, message privé absent de la page). Les
  compteurs de gestes attendent l'étape 8.

- **Dossier funéraire** (1er décembre, spec `docs/SPEC_dossier_funeraire.md`, plan
  `docs/plan-dossier-funeraire.md`) : le défunt n'est plus un contact à onglets mais un dossier
  `ofunero.funeral.case` (étapes Fin de vie → Clôturé, conseiller, répondant, contrat
  `sale.order` et achats `purchase.order` liés par `case_id`). Identité sur le contact
  (`first_name`, `last_name`, `usual_name`, dates, `is_deceased` calculé, liste d'exclusion
  courriel au décès) ; la fiche contact redevient standard (bouton « Dossier funéraire »
  seulement). Une seule liste de proches (contact créé seulement à l'invitation au portail),
  réservations = opérations (onglet « Services », lieu facultatif). Tous les `deceased_id`
  sont devenus `case_id` ; les URL gardent leur forme avec l'ID du dossier. Les 2 défunts de
  test ont été supprimés ; vues obsolètes du contact et 3 gabarits de courriel `noupdate`
  recréés à la main dans la base de développement (rien à faire sur une base neuve).

- **Forfaits et préarrangements** (5 décembre, `funeral_prearrangement` 20.0.1.0.0 et
  `funeral_website_demo` 20.0.1.1.0) : forfaits = modèles de devis, items typés service / bien /
  débours, dossier « Préarrangement » converti au décès dans le même dossier (contrat signé joint
  en PDF), fidéicommis (90 % des biens et services, taxes incluses) et droit d'annulation (30 jours
  hors établissement) au contrat, demande publique `/prearrangement` en devis brouillon. Base de
  développement : société passée en CAD et au Canada (Québec) après suppression des 4 paiements de
  test des fleurs (accord de Kevin). Pas fait : registre de l'OPC, versements, dépôt réel en
  fiducie (comptabilité), mentions vérifiées par un juriste.
- **Espace famille simplifié pour les aînés** (5 décembre, `funeral_portal` 20.0.1.6.0,
  `funeral_album` 20.0.1.4.0, `funeral_portal_shop` 20.0.1.1.0 ; maquette validée par Kevin :
  https://claude.ai/artifact/2bTZAvWPEbhcmPDL58ZUKq) : accueil = la seule chose urgente et 4 gros
  boutons ; un écran par tâche (`/messages` un à la fois, `/quand`, `/photos`, `/inviter` en
  3 questions, `/avis` relire puis confirmer, `/declaration` en 6 pages, `/demarches` une à la
  fois, `/autres`, `/aide`, `/merci`). Le responsable garde l'édition des proches de l'avis
  (`/avis/proches`) et des renseignements (`/renseignements`), en écrans guidés (Kevin y tient). Retouche et ordre des
  photos restent dans l'album (`/album`). Rôles affichés : « Tout faire (responsable) »,
  « Aider : voir et ajouter des photos », « Regarder seulement ». Police Inter (locale) plutôt
  qu'Atkinson Hyperlegible, faute de version locale.

- **Fidéicommis des préarrangements** (6 décembre, `funeral_trust` 20.0.1.0.0, plan validé par
  Kevin : [plan-fiducie.md](plan-fiducie.md)) : registre par contrat, perceptions (paiement Odoo
  ou saisie), part à déposer et échéance de 45 jours, versements et défaut, bordereaux de dépôt
  et de retrait (art. 24), délai de 30 jours sans paiement hors établissement, résolution,
  modification, bien fourni avant le décès, exécution au décès, jugement, revenus IPC
  (art. 27-30), changement de dépositaire, registre des fonds, activités des délais légaux.
  `funeral_prearrangement` 20.0.1.1.0 : débours en fidéicommis (décision de Kevin du
  6 décembre, art. 21), mentions obligatoires du règlement mot pour mot, formule de résolution.
  Pas fait : présentation matérielle du contrat (r. 1, art. 1-3 : Times 12 points, papier blanc,
  « VOIR VERSO »), inscription au registre de l'OPC (manuelle, aucune API connue), contrats de
  sépulture, validation par un juriste (défaut de paiement, solde au décès, transfert).
- **Rencontre avec la famille** (6 décembre, `funeral_meeting` 20.0.1.0.0, plan validé par Kevin
  à partir du doc « Rencontres famille : scénarios et questions » et de sa maquette) : bouton
  « Rencontre avec la famille » sur le dossier, deux écrans guidés (au décès en 8 sections,
  préarrangement en 8), obligatoire manquant affiché en haut, liste « à ne pas oublier »
  configurable, « Terminer la rencontre » (étape Arrangements, une activité avec ce qui reste).
  Pas fait : règles des cendres et délais de la Loi sur les activités funéraires (A-5.02, non lue).

- **Tâches des items du contrat** (`funeral_project`, 6 décembre, plan validé par Kevin) : app Projet
  installée (avec `sale_project`, `project_account`), un projet par dossier, une tâche avec sa liste à
  cocher par item de service, rien avant « Convertir au décès » pour un préarrangement, « Planifier la
  réservation » depuis la tâche. Démo : 20 modèles de tâche. Contrat de test S00496 confirmé sur
  DF-2026-0086 pour montrer le résultat. Pas fait : tâches pour les biens, échéances automatiques.
- **Planning du personnel et des véhicules** (`funeral_staffing`, 6 décembre, plan validé par Kevin
  après comparaison avec Planning d'Enterprise, refait sans code Enterprise) : Employés et Parc
  automobile installés, rôles, postes requis par item, postes créés à « Planifier la réservation »,
  conflit refusé, menu Horaire. Exemple : exposition de DF-2026-0086 le 9 décembre, conseillère
  assignée, 2 postes d'accueil à combler. Pas fait : congés, avis aux employés, tableau de la
  semaine.
- **Échéances automatiques des tâches** (`funeral_project` 20.0.1.1.0, 6 décembre, plan validé par
  Kevin) : délai avant/après la création de la tâche, le décès, la cérémonie ou l'opération de la
  tâche, recalculé quand la référence change, gardé si changé à la main ; délais sur les modèles
  de démo, appliqués aussi aux tâches de DF-2026-0086 (cérémonie de test le 11 décembre). Pas fait :
  rappels par courriel, tableau de la semaine, bon de transfert signé.
- **Ligne du temps (Gantt)** (6 décembre, choix de Kevin : OCA en AGPL, isolé pour le SaaS) :
  `oca/web_timeline` (OCA 20.0 tel quel) et `oca/project_timeline` (porté de 19.0), `oca` ajouté à
  `addons_path` ; pont `funeral_timeline` (tâches du dossier, réservations par salle = tableau de la
  semaine, postes par employé). Vérifié à l'écran avec le compte [TEST] (réservations et horaire).
  Pas fait : bon de transfert signé, rappels par courriel.
- **Accès Projet** (6 décembre) : les nouveaux utilisateurs internes ont Projet / Utilisateur par
  défaut (`base.default_user_group`, migration `funeral_project` 20.0.1.2.1).
- **Carte des transports** (6 décembre, plan validé par Kevin) : `oca/web_leaflet_lib` (porté de
  19.0) et `oca/web_view_leaflet_map` (PR OCA 19.0 #485, refait en Owl 3), `base_geolocalize` ;
  `funeral_staffing` : types de lieu Hôpital, Résidence / CHSLD, Domicile, position GPS des lieux en
  arrière-plan, bouton « Itinéraire » ; pont AGPL `funeral_map` (Opérations > Transports > Carte du jour, carte
  des transferts du jour). Vérifié à l'écran (Chrome sans tête, compte [TEST]). En production :
  fournisseur de fonds de carte dans `leaflet.tile_url`.
- **Signature du contrat dans l'espace famille** (`funeral_contract_sign`, 6 décembre, plan validé par
  Kevin : `docs/plan-signature.md`) : le salon signe d'abord, l'acheteur (préarrangement) ou le
  répondant (au décès) lit tout le contrat, accepte le format électronique ou demande le papier, désigne
  la personne qui reçoit une copie (ou renonce en signant à part), puis signe ; double PDF envoyé tout de
  suite, 30 jours à partir de là, avis de résolution en ligne (art. 11, 14, 15). PDF en Times 12 pt.
  Essayé de bout en bout sur la commande [TEST] S00536. Pas fait : avis d'un juriste (contrat
  électronique vs « papier blanc » du règlement, signature dessinée), conditions de la société écrites
  au long (pas de lien `/terms`). Ajouté ensuite : « Faire signer sur place » (tablette pendant la
  rencontre, mêmes étapes), essayé sur S00612.

- **Formulaires et rapports** (`funeral_forms`, 6 décembre, plan validé par Kevin : modèles simples,
  formulaires du gouvernement pré-remplis) : liste du salon `ofunero.form.type` (13 formulaires
  québécois en données `noupdate`), onglet « Formulaires » du dossier (`ofunero.form` : qui signe, état
  calculé, PDF, remis ou transmis). Documents du salon (crémation, cendres, effets personnels,
  thanatopraxie) signés sur place ou par le répondant dans l'espace famille, PDF gardé avec empreinte.
  Formulaires du gouvernement jamais recopiés : fiche pré-remplie + lien officiel + copie numérisée.
  Pas fait : avis d'un juriste sur le texte des modèles du salon.

- **Transferts complétés** (8 décembre, choix de Kevin « Complété + retards ») : état « Complété »
  des réservations (`funeral_staffing` 20.0.1.3.0), bouton « Transfert complété » (date et auteur
  gardés) et « Rouvrir », filtres « À faire » et « En retard ». La Carte du jour (`funeral_map`
  20.0.1.1.0) montre les transferts à faire : ceux du jour et ceux des jours passés pas encore
  complétés, en point rouge avec « EN RETARD » ; bouton « Transfert complété » dans la bulle. Une
  opération complétée ne bloque plus l'employé ni le véhicule et compte encore pour la tâche et ses
  échéances (`funeral_project` : « non annulée » au lieu de « réservée »).

- **Inventaire du préarrangement** (8 décembre, plan validé par Kevin, point 1) : nouveau module
  facultatif `funeral_stock`. Un préarrangement signé ne crée plus de bon de sortie ni d'achat ;
  tout se crée à « Convertir au décès » (les tâches attendaient déjà, `funeral_project`). Contrat au
  décès inchangé. `dev/odoo.ps1` : option `-Install` (`-i` au lieu de `-u`) pour un module neuf.
  Point 2 fait aussi : un bien sur mesure (route MTO, réactivée à l'installation, + fournisseur)
  crée une demande de prix au fournisseur liée au dossier, une par dossier. Exemple dans
  `dev/seed_demo.py` (Urne en érable, Signets commémoratifs). Point 3 (stock de la salle de montre) : non fait, optionnel.

- **Menu Tâches dans Opérations** (`funeral_staffing` 20.0.1.3.1, 12 décembre) : Opérations > Tâches
  (Mes tâches, Toutes les tâches, Non assignées) sur les tâches de tous les dossiers ; kanban par
  assigné (assigner avec les avatars de la carte : Odoo ne glisse pas une carte entre colonnes
  d'un many2many), liste, calendrier des échéances ; filtres Aujourd'hui, Cette semaine,
  regroupement par dossier.
- **Tableau du jour** (`funeral_staffing` 20.0.1.3.2, 12 décembre, OK de Kevin) : Opérations >
  Tableau du jour, en premier. Modèle SQL en lecture seule `ofunero.work.item` : tâches ouvertes
  des dossiers (une ligne par assigné) et opérations réservées (une ligne par poste d'employé,
  postes à combler, transferts à part). Filtre Aujourd'hui par défaut ; un clic ouvre la tâche
  ou l'opération, où on assigne.
  Rappels (activités) des dossiers et de leurs documents ajoutés au tableau, bouton « Fait »
  (20.0.1.3.3).
  Ouverture sur « Mon tableau » (mes éléments en retard ou d'aujourd'hui), sous-menu « Tout le
  monde » groupé par responsable pour répartir (20.0.1.3.4).
- **Alertes au conseiller du dossier** (12 décembre) : les activités automatiques (fleurs, rencontre,
  fidéicommis, préarrangement en ligne, signature, espace famille) vont au conseiller du dossier,
  sinon au vendeur du contrat ; l'admin en dernier recours (`_get_alert_user` dans `funeral_deceased`).
- **Fidéicommis : responsable et bordereau** (12 décembre, OK de Kevin) : réglage « Responsable du
  fidéicommis » (Société > Fidéicommis) qui reçoit les rappels d'argent ; un seul rappel « Bordereau de
  dépôt à préparer » par dépositaire au lieu d'un par contrat (`funeral_trust` 20.0.1.1.0). Les rappels
  hors dossier vont au Tableau du jour de leur seul utilisateur (`funeral_staffing` 20.0.1.3.5).

### Reste à faire

1. **Portail famille** (plan dans `docs/plan-portail.md`, validé le 28 novembre) : P0 à P10, R1
   à R3 et l'écran de salle faits (`funeral_family`, `funeral_portal`, `funeral_album`,
   `funeral_portal_shop`, `funeral_screen`) ; revue de sécurité et essais de P11 faits le
   29 novembre. Reste : essais de l'espace simplifié avec 3 à 5 personnes de 65 ans et plus sur
   leur propre appareil, et comparaison de la déclaration de décès au formulaire DEC-100.
2. **Vérification dans le navigateur** de la page complète (boutons d'inspiration,
   select, reCAPTCHA avec une vraie clé).
3. **Mise en ligne** : suivre `docs/mise-en-ligne.md` (rien n'est fait sur un serveur de
   production) ; décider si les fleurs restent dans `/shop`. Les données et comptes « [TEST] »
   de `dev/seed_demo.py` sont encore dans la base de développement.
4. **Étape 8 (gestes payants)** : gros module que Kevin travaille à part (les fleurs sont
   déjà couvertes par `funeral_shop`). Ne pas commencer sans sa demande.

Pour chaque étape : ouvre Claude Code dans `C:\Dev\custom-addons\odoo20`, passe en **mode plan**
(Shift+Tab jusqu'à voir « plan mode ») et colle le prompt. Valide le plan, repasse en mode
normal pour l'exécution, teste, puis commite. Raccourci : `/etape <numéro>` fait la même chose
sans le mode plan, avec une pause pour ta validation.

---

## Étape 0 : mise en place (une seule fois)

Dans PowerShell, installe d'abord la configuration de Claude Code (skills Odoo, commandes,
réglages) dans `.claude\` :

```
cd C:\Dev\custom-addons\odoo20
powershell -ExecutionPolicy Bypass -File .\setup-claude\installer.ps1
git status
```

Si `funeral_deceased`, `funeral_events` ou `funeral_condolences` sont « untracked », fais
d'abord un commit de l'état actuel. C'est ton point de retour si une étape tourne mal :

```
git rm -r --cached --ignore-unmatch ':(glob)**/__pycache__/**'
git add .
git commit -m "[ADD] funeral_*: initial state before Claude Code refactor"
```

Puis lance `claude` dans ce dossier et vérifie avec `/skills` que les 5 skills `odoo-*`
apparaissent.

## Étape 1 : audit (lecture seule)

```
/audit
```

Garde le rapport. Les étapes 2 et suivantes en tiennent compte.

## Étape 2 : corrections bloquantes de l'audit

> Corrige seulement les points « bloquants » du rapport d'audit, un module à la fois. Pour
> chaque correction, montre le diff avant de passer au suivant. Points que je m'attends à voir :
> création de `res.partner` en `sudo()` depuis un formulaire public (risque de spam et
> d'usurpation par courriel), absence de limite de longueur et d'anti-spam, `depends` qui
> liste `base`, fichier `templates.xml.bak` à supprimer.

## Étape 3 : remettre les dépendances à l'endroit

> Aujourd'hui, `funeral_deceased/controllers/main.py` va chercher `condolence.message` et
> `funeral.event` avec `_model_or_none`. Refactorise pour que `funeral_deceased` fournisse
> seulement la page de base et ses points d'extension (hooks dans le gabarit et méthode
> `_prepare_obituary_values` dans le contrôleur), et que `funeral_events` et
> `funeral_condolences` ajoutent leur partie par héritage du gabarit (ancré sur des noms,
> skill odoo-guidelines « Anchor view inheritance ») et du contrôleur. Renomme `main.py`
> selon la convention. Aucun changement visuel à cette étape.

## Étape 4 : page sur `website.layout` et styles du canevas

> Reproduis la structure de le canevas épinglé dans le gabarit de
> `funeral_deceased` : bandeau (heading_label, nom, années), colonne de gauche (photo,
> Imprimer/Partager) et texte de l'avis. La page doit hériter de `website.layout` (le
> header/footer du canevas ne sont que des représentations). Déplace le CSS dans
> `static/src/scss/` (déclaré dans `assets` du manifeste, règles SCSS du skill
> odoo-web-guidelines), polices Fraunces et Inter copiées dans `static/` (pas de Google
> Fonts). Ajoute le champ `heading_label`. Passe `obituary` en Html si c'est justifié (dis-moi
> l'impact sur les données existantes avant).

## Étape 5 : bloc des événements

> Dans `funeral_events`, ajoute à la page les cartes d'événements du canevas (date en
> colonne, titre, heures au format « 14 h à 21 h », lieu, adresse, lien Itinéraire, bouton
> Envoyer des fleurs). Propose le modèle de données pour le lieu (garder `location` ou passer
> à `venue_partner_id`) et attends mon choix.

## Étape 6 : messages, mur commémoratif et compteurs

> Dans `funeral_condolences` : ajoute `relation` et affiche la grille de messages comme dans
> le canevas (voir `docs/correspondance-champs.md`). Le mur commémoratif, les compteurs et
> les puces de geste attendent l'achat commémoratif (étape 8).

## Étape 7 : formulaire et comportement JS

> Refais le formulaire du canevas (nom, courriel, lien, message, boutons d'inspiration,
> message privé, choix du geste avec le résumé). Le comportement du script du
> canevas doit être réécrit avec le pattern JS public d'Odoo 20 : trouve comment
> `addons/website` le fait aujourd'hui et montre-moi l'exemple avant de coder. Pour l'instant,
> seule l'option « Message seulement » est active (les gestes payants viennent à l'étape 8).

## Étape 8 : gestes payants (nouveau module)

> Propose un module `funeral_tribute` (dépend de `funeral_condolences`, `payment`,
> `product`) : produits Arbre et Lampion, transaction de paiement liée au message, publication
> après paiement confirmé et modération. Utilise uniquement les formulaires du module
> `payment` (aucun champ de carte dans nos gabarits). Plan détaillé d'abord : c'est l'étape
> la plus sensible.

## Étape 9 : tests

> Ajoute des tests (`BaseCommon` / `HttpCase`) : la page publique 404 si non publiée, le
> formulaire crée un message en brouillon, un message `family` n'apparaît pas sur la page, les
> compteurs. Lance-les avec `/tester-module`.
