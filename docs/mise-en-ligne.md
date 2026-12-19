# Mise en ligne

Liste à suivre avant d'ouvrir le site aux familles. Rien ici n'a été fait sur un serveur de
production : le projet n'a été essayé que sur le poste de développement (Windows).

## 1. Base de données

- Le mieux : une base neuve, sans données de démonstration, avec les modules installés.
- Si la base de développement est réutilisée, retirer les essais avant tout (depuis la racine
  du dépôt) :

  ```powershell
  $env:SEED_DEMO='remove'; cmd /c "C:\Dev\Odoo20\.venv\Scripts\python.exe C:\Dev\Odoo20\odoo-bin shell -c C:\Dev\Odoo20\odoo.conf --no-http < dev\seed_demo.py"; Remove-Item Env:SEED_DEMO
  ```

  Le script archive les deux comptes de test, désactive l'écran de la salle de test, annule ses
  réservations et dépublie l'avis. Les enregistrements « [TEST] » restent : les supprimer ou les
  archiver à la main, avec les commandes de fleurs d'essai.
- Vérifier qu'aucun autre compte d'essai n'est actif et changer le mot de passe de
  l'administrateur.

### Comptabilité d'une nouvelle base de salon

L'ordre compte : Odoo ne remplace plus le plan comptable dès qu'une écriture existe (facture,
paiement). La base de développement `odoo` est restée en plan générique pour cette raison.

1. Créer la base avec le pays **Canada** et la langue **Français (Canada)** (`fr_CA`).
2. Société : adresse au **Québec** (province QC) et devise CAD, avant la comptabilité. La
   province choisit les taxes par défaut et la position fiscale du salon.
3. Plan comptable **Canada** (`l10n_ca`, code `ca_2023`) choisi **avant la première écriture**
   (Comptabilité > Configuration > Réglages). Le module `funeral_website_demo` le charge seul sur
   une base sans écriture, et l'écrit dans le journal sinon.
4. Vérifier :
   - taxes par défaut « 14.975% TPS+TVQ » en vente et en achat (TPS et TVQ ventilées dans
     « TPS perçue » / « TVQ perçue » à la vente, « TPS payée » / « TVQ payée » à l'achat, pour les
     CTI et RTI) ;
   - position fiscale « Québec (QC) » en premier ; les autres provinces et « International »
     servent aux biens livrés hors Québec ;
   - débours (acte de décès, frais de cimetière, offrande, avis dans le journal) : aucune taxe,
     ni à la vente ni à l'achat ;
   - numéros de TPS et de TVQ du salon sur la société (imprimés sur les factures).
5. Exercice : date de fin d'exercice du salon, puis une date de verrouillage une fois les
   périodes fermées.
6. Journaux :
   - **Banque** (créé par le plan) : y relier le compte bancaire réel du salon ;
   - **Petite caisse** : Odoo 20 n'en crée plus ; le module de démo en ajoute un, sur une vraie
     base le créer (type Espèces, compte « Petite caisse ») ;
   - **un journal Banque par compte en fidéicommis**, jamais le compte courant (loi A-23.001),
     choisi sur la fiche du dépositaire (« Journal du compte en fidéicommis », et « Journal
     d'origine des fonds ») pour `funeral_trust`.
7. Numéros de compte : `ofunero_l10n_ca` (installé tout seul avec `l10n_ca`) numérote le plan à son
   chargement ; le code IGRF/GIFI de l'ARC reste dans la description. Les faire valider par le
   comptable du salon **avant la mise en service** : ils se changent sur la fiche du compte. Base
   déjà en service sans numéros : `dev/odoo.ps1 shell dev/number_ca_chart.py -Database <base>`.
8. Compte bancaire du salon : vérifier le numéro, puis le marquer comme fiable (« Envoyer de
   l'argent ») sur la fiche du compte. Sinon Odoo refuse de confirmer les factures clients qui
   l'affichent. Réservé aux administrateurs, même pour la Direction (protection contre la fraude).
9. Modules comptables OCA (relevés, lettrage, rapports, immobilisations, clôture) : à installer au
   besoin, liste et limites dans `docs/modules.md`, « Comptabilité (modules OCA) ».

## 2. Serveur

- **HTTPS obligatoire** : portail famille, déclaration de décès, écran de salle et page du
  fleuriste passent des renseignements ou des clés secrètes.
- Linux recommandé : `workers` (plusieurs processus) ne fonctionne pas sous Windows.
- Fichier de configuration de production (distinct de celui du poste, jamais dans git) :

  | Option | Valeur |
  |---|---|
  | `proxy_mode` | `True` (derrière un mandataire HTTPS) |
  | `http_interface` | `127.0.0.1` |
  | `list_db` | `False` |
  | `db_name` / `dbfilter` | la seule base du salon |
  | `admin_passwd` | long et aléatoire |
  | `dev_mode` | vide |
  | `workers` | selon le serveur ; le `gevent_port` (8072) sert `/websocket` |
  | `logfile` | un fichier avec rotation, lisible par l'administrateur seulement |

- Mandataire (nginx ou autre) :
  - taille d'envoi d'au moins 20 Mo (une photo de l'album va jusqu'à 15 Mo ; nginx limite à
    1 Mo par défaut) ;
  - `/websocket` vers le port 8072 quand `workers` est activé ;
  - limite de débit sur `/web/login`, `/web/reset_password` et l'envoi des messages de
    sympathie (`/avis-de-deces/…/message`) ;
  - **ne pas journaliser** les adresses `/ecran/…` et `/fleuriste/…` : elles contiennent une clé
    secrète. Les journaux d'Odoo les contiennent aussi : en restreindre l'accès, ou régler
    `log_handler` sur `werkzeug:WARNING`.

## 3. Configuration dans Odoo

- [ ] `web.base.url` en `https://` avec le vrai domaine, et `web.base.url.freeze` à `True` : les
      courriels d'invitation et l'adresse des écrans en dépendent.
- [ ] Société : nom, adresse, téléphone, courriel (bloc « salon » du portail), pays ; fuseau
      `America/Toronto` sur le contact de la société.
- [ ] Courriel sortant (SMTP), avec SPF et DKIM sur le domaine. Envoyer une invitation à une
      adresse externe et suivre le lien d'activation au complet.
- [ ] Comptes clients « sur invitation » (pas d'inscription libre).
- [ ] reCAPTCHA ou Cloudflare Turnstile : sans clé, le formulaire de sympathie n'a que son champ
      piège contre les robots.
- [ ] Paiement : fournisseur en mode production, **capture immédiate** (exigée pour les fleurs),
      puis une vraie commande remboursée ensuite.
- [ ] TPS et TVQ sur les produits de fleurs et les frais de livraison.
- [ ] `wkhtmltopdf` installé (documents PDF).
- [ ] Contact « Responsable » (vendeur) sur les fiches : il reçoit les activités du portail ;
      sinon, elles vont à l'administrateur.
- [ ] Relire les démarches après le décès (menu des démarches) : elles viennent de Québec.ca et
      peuvent avoir changé.
- [ ] Courriel récapitulatif des familles : la tâche planifiée est **inactive**. L'activer
      seulement une fois les courriels vérifiés.
- [ ] Écrans : générer de nouvelles clés en production (voir
      [ecran-de-salle.md](ecran-de-salle.md)).

## 4. Qui voit quoi

- Tout utilisateur **interne** d'Odoo voit les fiches, les déclarations de décès, les albums et les
  clés des écrans, et peut gérer les accès des familles. L'envoi des invitations par le salon exige
  en plus le droit de gérer les contacts. Ne créer un compte interne qu'aux personnes qui en ont
  besoin. Un groupe plus restreint pour les déclarations reste possible.
- Les familles (portail) et les visiteurs n'ont aucun droit direct sur les modèles funéraires :
  tout passe par les pages prévues.
- Les pages privées (espace famille, écran de salle, diaporama, page du fleuriste) ne chargent ni
  Google Analytics, ni Plausible, ni le code personnalisé du site. Après l'ajout d'un autre module
  qui injecte un service externe (clavardage, par exemple), vérifier ces pages.

- Les photos de l'album sont réenregistrées sans métadonnées. Le portrait du défunt servi par
  nos pages l'est aussi quand c'est un JPEG ; un portrait d'un autre format (PNG, WebP) garde les
  siennes. L'original reste tel quel dans Odoo.

## 5. Sauvegardes et renseignements personnels

- [ ] Sauvegarde quotidienne de la base **et du filestore** (les photos y sont), chiffrée, hors du
      serveur. Faire une restauration d'essai.
- [ ] Vérifier les obligations du salon en vertu de la Loi 25 (responsable des renseignements,
      durée de conservation, avis de confidentialité, incidents). Ce guide ne les couvre pas.

## 6. Essais après la mise en ligne

- [ ] Avis publié : photo, rassemblements, message de sympathie (puis modération).
- [ ] Invitation d'un proche : courriel reçu, activation, espace famille sur téléphone.
- [ ] Ajout, retouche et publication d'une photo.
- [ ] Commande de fleurs payée, courriel au fleuriste, bouton de confirmation.
- [ ] Écran d'une salle pendant une réservation.
- [ ] `/web/database/manager` ne montre aucune base.
