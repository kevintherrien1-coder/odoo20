# Plan de travail : page d'avis de décès Odoo 20

## État au 27 novembre 2026 (à lire en premier)

Rien n'est encore commité : les trois modules sont toujours « untracked » dans git (Kevin a
demandé de ne pas commiter pour l'instant). 22 tests passent
(`--test-tags /funeral_deceased,/funeral_events,/funeral_condolences`).

### Fait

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
  Imprimer/Partager (interaction JS), texte de l'avis, « Sa vie ».
- **Adoption des noms du canevas** : `ofunero.service.event`, `ofunero.condolence`,
  `image_1920` (photo du défunt = avatar du contact), `obituary_html` (Html). Migration
  `funeral_deceased` 20.0.1.2.0 ; `funeral_events` et `funeral_condolences` réinstallés
  (données de test supprimées). Les modules gardent leur nom `funeral_*`.
- Gabarit d'icône `funeral_deceased.icon` prêt pour les étapes 6 et 7.

### Reste à faire, dans l'ordre

1. **Étape 5 (événements)** : en attente des choix de Kevin :
   - lieu : `venue_partner_id` (Many2one `res.partner`, nom + adresse du contact,
     recommandé) ou garder `location` + champ `address` ;
   - bouton « Envoyer des fleurs » : `flower_url` facultatif par événement (recommandé),
     adresse unique dans les paramètres du site, ou pas de bouton pour l'instant ;
   - libellé de `funeral` : « Cérémonie » (canevas) ou « Funérailles » (actuel).
   Inclure aussi : `state` par défaut `draft` et contrainte `date_end >= date_start`.
2. **Étape 6 (messages)** : `relation`, `tribute_type` (remplace `plant_tree`), compteurs,
   mur commémoratif, puces de geste (voir `docs/correspondance-champs.md`).
3. **Étape 7 (formulaire JS)** : champ « Lien avec le défunt », boutons d'inspiration,
   reCAPTCHA (`google_recaptcha` installé, jeton côté client). Seule l'option « Message
   seulement » active.
4. **Bloc « Faire un don en son nom »** : `donation_partner_id`, `donation_url` sur le défunt.
5. **Restes de l'audit** :
   - modération réservée à un groupe `funeral_condolences.group_condolence_moderator`
     (aujourd'hui tout employé peut publier, et lit les messages « famille ») ;
   - `application: True` sur `funeral_events` et `funeral_condolences` → `False` ;
   - compteurs `event_count` / `condolence_count` en `_read_group` au lieu de `len()` ;
   - contrainte `death_date >= birth_date` ;
   - redirection 301 vers l'adresse canonique si le slug ne correspond pas au nom.
6. **Premier commit** quand Kevin le demandera (étape 0 : retirer les `__pycache__`, puis
   `[ADD] funeral_*: ...`, skill `odoo-git`).
7. **Étape 8 (vente en ligne liée aux événements et gestes payants)** : gros module que
   Kevin travaille à part. Ne pas commencer sans sa demande.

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

## Étape 4 : page sur `website.layout` et styles de la maquette

> Reproduis la structure de `docs/maquette/avis-deces.html` dans le gabarit de
> `funeral_deceased` : bandeau (heading_label, nom, années), colonne de gauche (photo,
> Imprimer/Partager) et texte de l'avis. La page doit hériter de `website.layout` (le
> header/footer de la maquette ne sont que des représentations). Déplace le CSS dans
> `static/src/scss/` (déclaré dans `assets` du manifeste, règles SCSS du skill
> odoo-web-guidelines), polices Fraunces et Inter copiées dans `static/` (pas de Google
> Fonts). Ajoute le champ `heading_label`. Passe `obituary` en Html si c'est justifié (dis-moi
> l'impact sur les données existantes avant).

## Étape 5 : bloc des événements

> Dans `funeral_events`, ajoute à la page les cartes d'événements de la maquette (date en
> colonne, titre, heures au format « 14 h à 21 h », lieu, adresse, lien Itinéraire, bouton
> Envoyer des fleurs). Propose le modèle de données pour le lieu (garder `location` ou passer
> à `venue_partner_id`) et attends mon choix.

## Étape 6 : messages, mur commémoratif et compteurs

> Dans `funeral_condolences` : ajoute `relation` et `tribute_type` (remplace `plant_tree`,
> avec une migration des données existantes), affiche la grille de messages, le mur
> commémoratif et les compteurs comme dans la maquette (voir
> `docs/correspondance-champs.md`). Un seul gabarit d'icône réutilisé avec `t-call`.

## Étape 7 : formulaire et comportement JS

> Refais le formulaire de la maquette (nom, courriel, lien, message, boutons d'inspiration,
> message privé, choix du geste avec le résumé). Le comportement de la balise `<script>` de la
> maquette doit être réécrit avec le pattern JS public d'Odoo 20 : trouve comment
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
