# Plan : refonte « Défunt » → « Dossier funéraire »

Suit `docs/SPEC_dossier_funeraire.md`. Rédigé le 2026-12-01, **à valider avant le code**.

## 1. Inventaire (§0 de la spec)

### Champs et méthodes ajoutés à `res.partner`

| Module | Champs / méthodes | Sort |
|---|---|---|
| `funeral_deceased` | `is_deceased` (case manuelle), `birth_date`, `death_date`, `birth_place`, `death_place`, `heading_label`, `obituary_html`, `has_obituary`, `obituary_published`, `get_obituary_url`, `action_open_obituary`, contrainte décès ≥ naissance | Identité reste sur le partner ; tout l'avis va au dossier ; `is_deceased` devient calculé stocké |
| `funeral_family` | `first_name`, `last_name`, `birth_name`, `_compose_name` (+ create/write/onchange), `family_member_ids`, `obituary_relative_ids`, `death_declaration_ids`, `family_step_done_ids`, `action_open_death_declaration` | Noms restent ; les One2many et l'action vont au dossier |
| `funeral_portal` | `action_open_family_invite` | → dossier |
| `funeral_room` | `room_booking_ids`, `room_booking_count`, `action_view_room_calendar` ; (lieux : `is_funeral_location`, `funeral_location_type`, `is_internal_location`, `room_ids`, `delivery_service_ids`) | Réservations → dossier ; champs des lieux restent |
| `funeral_condolences` | `condolence_ids`, `condolence_count` | → dossier |
| `funeral_album` | `album_photo_ids`, `album_photo_count`, `action_open_album`, `action_open_slideshow` | → dossier |

### Héritages de la vue contact (`base.view_partner_form`)

- `funeral_deceased` : bouton « Avis de décès » (icône `fa-file-text`), onglet « Informations funéraires », filtre « Défunts », liste/action/menu « Défunts ».
- `funeral_family` : bouton « Déclaration de décès », champs de nom, onglets « Accès famille », « Démarches », « Proches pour l'avis ».
- `funeral_portal` : bouton « Inviter la famille », colonne `digest_enabled`.
- `funeral_room` : bouton « Salles » ; onglet « Lieu de rassemblement » (visible sur **tous** les contacts non défunts, fournisseurs compris).
- `funeral_condolences` : bouton « Messages ».
- `funeral_album` : boutons « Photos » et « Diaporama ».
- `partner_image_editor` : widget photo (pas funéraire, on garde).

### Modèles qui pointent vers le défunt (`deceased_id` → `res.partner`)

`ofunero.family.member`, `ofunero.obituary.relative`, `ofunero.family.step.done`, `ofunero.death.declaration`,
`ofunero.room.booking`, `ofunero.condolence`, `ofunero.album.photo`, assistant `ofunero.family.invite`,
`purchase.order.funeral_deceased_id` (related, `funeral_shop`). Environ 300 occurrences de `deceased_id`
(dont la moitié dans les tests), surtout `funeral_portal/controllers/portal.py` et `funeral_album/controllers/portal.py`.

### Routes qui prennent l'ID du partner

`/avis-de-deces/<slug>-<id>` (+ `/photo`, `/album/...`, `/message`, `/fleurs/...`), `/my/defunt/<id>/...`
(une trentaine), `/my/defunts`, `/ofunero/album/<id>/diaporama`, `/ecran/<clé>/portrait/<partner_id>`.

### Rapports PDF

Aucun `ir.actions.report` dans les modules. La déclaration de décès est un formulaire (vue + portail)
qui utilise déjà `first_name` / `last_name` / `birth_name`. Rien d'autre n'imprime `name`.

### `partner_firstname` (OCA)

Absent de l'instance (pas dans `addons_path`). Nos champs `first_name` / `last_name` / `birth_name` et
`_compose_name` existent déjà et sont utilisés partout (portail, déclaration) : **on les garde**, on
ajoute seulement `usual_name`. Pas de dépendance tierce.

## 2. Décisions à valider

1. **Noms techniques.** CLAUDE.md impose l'anglais, la spec propose du français. Proposition :
   `ofunero.funeral.case` (« Dossier funéraire »), champ `case_id` partout à la place de `deceased_id`.
   Libellés affichés en français. *(Validé le 2026-12-01.)* Champs partner : on garde les noms existants (`first_name`,
   `last_name`, `birth_name`, `birth_date`) plutôt que `firstname`/`birthdate` de la spec.
2. **Famille : une seule liste** (§5). On fusionne `ofunero.obituary.relative` dans
   `ofunero.family.member` (rebranché sur `case_id`) : `first_name`, `last_name`, `partner_id`
   **facultatif**, `relation` (liste de l'avis, plus longue), `portal_role` (on garde Responsable /
   Contributeur / Lecteur / Aucun accès : le portail en a besoin, un booléen `portal_access` ne suffit
   pas), `in_obituary`, `sequence`, `relation_other`, `companion_name`, `is_predeceased`.
   Un contact n'est créé que pour un proche qui a accès au portail (rôle ≠ « Aucun accès ») : à
   l'invitation, le contact est créé à partir du prénom, du nom et du courriel. Les neveux, nièces et
   défunts nommés dans l'avis restent de simples lignes sans contact.
   *(Décidé le 2026-12-01.)*
3. **Opérations = réservations.** Plutôt qu'un nouveau modèle `operation` doublé des réservations,
   `ofunero.room.booking` devient l'opération (libellé « Opération / service ») : ajout de `case_id`,
   types élargis (transfert, préparation, exposition, cérémonie, réception, disposition, autre), lieu
   facultatif quand il n'y a pas de salle. Écran de salle, fleurs, `.ics` et avis continuent de marcher
   sans changement de modèle. L'onglet « Services » est ajouté au dossier par `funeral_room`.
4. **Ventes et achats.** `funeral_deceased` dépend en plus de `sale` et `purchase` (déjà installés).
   `case_id` sur `sale.order` et `purchase.order`, boutons « Contrat » et « Achats » sur le dossier.
   Le dossier (et le défunt) est visible sur chaque bon de commande et sur chaque réservation de salle
   (formulaire, liste, calendrier, recherche). Les bons de commande de fleurs le reçoivent aussi,
   calculé à partir du rassemblement : ils comptent dans « Achats ». Les **ventes** de fleurs au public
   ne reçoivent pas `case_id`, pour ne pas fausser le montant du contrat.
   *(Précisé le 2026-12-01.)*
5. **Avis.** `heading_label`, `obituary_html`, `obituary_published`, `has_obituary` passent sur le
   dossier. Les URL gardent leur forme, mais l'ID devient celui du dossier
   (`/avis-de-deces/<slug>-<id dossier>`, `/my/defunt/<id dossier>`). Photo du défunt = `image_1920` du
   partner (related sur le dossier, avec l'éditeur de photo).
6. **Décédé exclu du marketing** : à l'inscription de `death_date`, l'adresse courriel va dans
   `mail.blacklist` (natif). Relances de facturation : rien à faire en Community (pas de module de
   relance), la facture va au répondant.
7. **Onglet « Lieu de rassemblement »** du contact : affiché seulement si `is_funeral_location`
   (cochée d'office par le menu Lieux). Les autres contacts ne voient plus rien de funéraire.

## 3. Étapes

Les modules dépendants ne chargent plus tant que leur `deceased_id` pointe vers des champs retirés :
on code tout, module par module, puis `-u` de l'ensemble (ou réinstallation, permis par la spec §9)
et suite de tests complète. Un commit par module une fois la suite verte.

0. **Base** : supprimer les 2 défunts de test, « Léonard Cohen » (id 6) et « [TEST] Jeanne Démo »
   (id 841), avec leurs proches, réservations, messages, photos et déclarations. Les lieux, salles,
   fleuriste et comptes « [TEST] » restent (le script de démo les réutilise).
1. **`funeral_deceased`** : champs partner (`usual_name`, `is_deceased` calculé, blacklist) ; modèle
   `ofunero.funeral.case` (séquence, `stage` en Selection, `user_id`, `age`, adresse related,
   `disposition_type`, `funeral_date`, `funeral_place`, `responsible_partner_id`, champs d'avis,
   `mail.thread` / `mail.activity.mixin`, unicité `partner_id`) ; vues formulaire / liste / kanban /
   recherche, libellé « Personne concernée » / « Défunt(e) » ; menu « Dossier funéraire » ; `case_id`
   sur ventes/achats, boutons Contrat (montant « 0,00 $ » + statut) et Achats ; bouton « Dossier
   funéraire » sur le contact ; retrait onglet / filtre / menu « Défunts » ; contrôleur de l'avis sur
   le dossier ; droits `ir.access`.
2. **`funeral_family`** : liste famille fusionnée (onglet « Famille et répondant »), démarches et
   déclaration sur le dossier (onglet « Démarches »), retrait de l'héritage contact et de
   `ofunero.obituary.relative`.
3. **`funeral_room`** : réservation = opération, onglet « Services », bouton « Salles ».
4. **`funeral_condolences`**, **`funeral_album`** : `case_id`, boutons Messages / Photos / Diaporama,
   blocs dans l'onglet « Avis et hommage ».
5. **`funeral_portal`**, **`funeral_portal_shop`**, **`funeral_screen`**, **`funeral_shop`** : routes et
   contrôleurs sur le dossier, assistant d'invitation, courriel récapitulatif.
6. **Tests** de chaque module adaptés + nouveaux tests : dossier « Fin de vie » d'une personne
   vivante, passage au décès (libellé, `is_deceased`, blacklist), unicité, contact fournisseur sans
   bouton ni onglet funéraire.
7. **`dev/seed_demo.py`** et docs (`modules.md`, tableau de CLAUDE.md, État de `plan-de-travail.md`).
8. **Vérification navigateur** des 3 scénarios du §9 de la spec.

Hors v1 (non fait) : préarrangements, opérations générées depuis le contrat, analytique, étapes
configurables.
