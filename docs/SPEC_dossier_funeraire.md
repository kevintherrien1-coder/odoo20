# SPEC — Refonte « Défunt » → « Dossier funéraire »

> Spécification à utiliser avec Claude Code pour mettre à jour les modules Odoo d'Ofunero.
> Décisions prises le 2026-12-01. **Principe directeur : toujours la solution la plus simple.**
> Version Odoo cible : 20 (instance locale).

---

## 0. Consignes pour l'agent (à lire en premier)

1. **Ne rien coder avant l'inventaire.** Commencer par lister ce qui, dans les modules actuels, hérite de `res.partner` ou s'y rattache : onglets ajoutés (Informations funéraires, Accès famille, Démarches, Proches pour l'avis, Notes), smart buttons (Avis de décès, Déclaration de décès, Photos, Diaporama, Messages, Salles), modèles liés (avis, salles/réservations, photos, messages, démarches, portail famille), rapports/formulaires PDF qui utilisent `name`.
2. Produire un **plan d'implémentation** (fichiers touchés, modèles et relations à déplacer du partner vers le dossier) et le faire valider avant d'implémenter.
3. **Aucune migration de données** : la base ne contient que 2 défunts de test, qui seront supprimés. On repart à neuf.
4. Préférer les mécanismes natifs d'Odoo. Pas de sur-ingénierie : rien de ce qui est marqué « Hors v1 ».
5. Le préfixe technique des modèles et le nom du module sont à adapter au code existant (`<prefix>` ci-dessous).

---

## 1. Problème de départ

- Le défunt est un `res.partner` affiché dans le **formulaire contact standard**.
- Les onglets funéraires ajoutés par héritage de la vue contact apparaissent aussi sur **tous les contacts, y compris les fournisseurs**.
- Le formulaire montre des champs commerciaux sans sens pour un défunt : Employeur, E-mail, Téléphone, Poste, Site Web, TIN, Étiquettes (B2B/VIP).
- Smart buttons confus : Ventes, Facturé, **Achats** (achats où le contact est fournisseur), icône brisée sur « Avis de décès », éléments importants cachés dans « Plus ».
- Onglets qui se chevauchent : Contacts / Proches pour l'avis / Accès famille ; « Ventes & Achats » = jargon comptable.

---

## 2. Architecture retenue

### 2.1 Nouveau modèle `<prefix>.dossier.funeraire`
- Libellé : **« Dossier funéraire »**, menu principal **« Dossier funéraire »** (remplace « Défunts »).
- `partner_id` : `Many2one('res.partner')`, requis, `ondelete='restrict'`.
- **Un dossier par personne** : contrainte d'unicité SQL sur `partner_id`.
  - ⚠️ Ne PAS utiliser `_inherits` (couplage trop fort, expose tous les champs du partner).
  - Si un jour on a besoin de plusieurs dossiers par personne, on retire simplement la contrainte.
- Les champs d'identité de la personne sont affichés/modifiables dans le dossier via des champs **`related` avec `readonly=False`** (les données restent sur le partner).
- Un dossier peut être ouvert **avant le décès** (fin de vie imminente).
- Hérite de `mail.thread` et `mail.activity.mixin` (chatter, activités).

### 2.2 Préarrangements — **Hors v1**
- Plus tard : ajout d'un type « Préarrangement ».
- À ce moment, le préarrangement se **convertit dans le même dossier** au décès (mêmes infos, mêmes proches). Le contrat d'origine est conservé (pièce jointe / version figée).
- Encadrement légal québécois à valider avec les coops avant d'implémenter.

### 2.3 Services ultérieurs
- Exhumation, transfert de cendres, inhumation des cendres plus tard, achat de niche : ajoutés **dans le même dossier** (nouvelles opérations / nouvelles ventes), dossier réouvrable.

---

## 3. Répartition des données

### 3.1 Sur la personne — `res.partner` (héritage modèle, **sans** modifier la vue contact standard)

| Champ technique (suggestion) | Libellé | Type | Notes |
|---|---|---|---|
| `firstname` | Prénom(s) | Char | Prénoms officiels |
| `lastname` | Nom de famille | Char | |
| `usual_name` | Nom usuel / surnom | Char | Pour l'avis : « Paul (Ti-Paul) Tremblay » |
| `birth_name` | Nom à la naissance | Char | Optionnel |
| `birthdate` | Date de naissance | Date | |
| `death_date` | Date du décès | Date (ou Datetime) | |
| `death_place` | Lieu du décès | Char | |
| `is_deceased` | Décédé(e) | Boolean, compute stocké | `= bool(death_date)` |

**Prénom / nom :**
- S'applique aux personnes seulement (`is_company = False`).
- `name` est calculé : `prénom + nom` (compute + inverse pour découper une saisie dans `name` si nécessaire).
- Vérifier d'abord si le module OCA **`partner_firstname`** existe pour Odoo 20. Si oui, l'utiliser pour `firstname`/`lastname` et ajouter seulement `usual_name` et `birth_name`. Sinon, implémenter nous-mêmes (quelques champs + compute).
- Tous les formulaires/rapports (déclaration de décès, avis, etc.) doivent utiliser `firstname` / `lastname` / `usual_name`, plus `name`.

**Statut décédé :**
- Un partner `is_deceased = True` doit être exclu des envois marketing (listes de diffusion / campagnes courriel) et des relances de facturation. Implémentation la plus simple possible (ex. `opt_out` / blacklist automatique au moment où `death_date` est inscrite).

### 3.2 Sur le dossier — `<prefix>.dossier.funeraire`

| Champ (suggestion) | Libellé | Type |
|---|---|---|
| `name` | N° de dossier | Char, séquence (`ir.sequence`) |
| `partner_id` | Personne concernée / Défunt(e) | Many2one res.partner (unique) |
| `stage` | Étape | Selection (voir §4) |
| `user_id` | Conseiller responsable | Many2one res.users |
| `age` | Âge | Integer, compute (naissance → décès, ou → aujourd'hui) |
| `last_address` | Dernière adresse | related sur les champs adresse du partner (readonly=False) |
| `disposition_type` | Type de disposition | Selection : inhumation, crémation, don au corps, autre |
| `funeral_date` | Date des funérailles | Datetime |
| `funeral_place` | Lieu des funérailles | Char ou Many2one |
| `responsible_partner_id` | Répondant (payeur) | Many2one res.partner |
| `family_line_ids` | Famille et proches | One2many (voir §5) |
| `operation_ids` | Opérations / services | One2many (voir §6) |
| `sale_order_ids` | Contrat | One2many sale.order (via `dossier_id`) |
| `purchase_order_ids` | Achats | One2many purchase.order (via `dossier_id`) |
| avis, photos, messages, démarches | | Relations existantes à rattacher au dossier au lieu du partner (dans le code) |

> La facture va au **répondant**, pas au défunt.

---

## 4. Barre d'étapes (statusbar)

`Fin de vie → Premier appel → Arrangements → Service → Disposition → Clôturé`

- Selection simple (pas de modèle d'étapes configurable en v1).
- Vue kanban et filtres par étape.
- Libellé dynamique : « **Personne concernée** » tant que `death_date` est vide, « **Défunt(e)** » ensuite.

---

## 5. Famille et répondant (un seul onglet)

Remplace les onglets « Contacts », « Proches pour l'avis » et « Accès famille ».

Modèle de ligne `<prefix>.dossier.famille` :
- `dossier_id`, `partner_id` (le proche, un `res.partner` normal)
- `relation` (lien : conjoint(e), enfant, frère/sœur, petit-enfant, ami(e), autre…)
- `portal_access` (Boolean) — accès portail famille
- `in_obituary` (Boolean) — nommé dans l'avis
- `sequence` (ordre d'apparition dans l'avis)

Le répondant est un champ distinct sur le dossier (`responsible_partner_id`). Une même personne peut être répondant sur plusieurs dossiers.

---

## 6. Contrat, opérations et achats

### 6.1 Contrat (ce qui est vendu)
- `sale.order` avec un champ `dossier_id` (Many2one vers le dossier).
- Smart button **Contrat** : montant total + statut (devis / signé / payé). Format monétaire québécois « 0,00 $ ».
- Commercial et légal : ne bouge plus une fois signé.

### 6.2 Opérations (qui fait quoi, quand, où) — onglet **Services**
Modèle `<prefix>.dossier.operation` :
- `dossier_id`, `type` (transfert, préparation, exposition, cérémonie, mise en terre / disposition, autre)
- `date_start`, `date_end`
- `location` / `room_id` (salle — les réservations de salles existantes sont intégrées ici)
- `user_id` (responsable)
- `note`
- Hors v1 : génération automatique des opérations à partir des lignes du contrat (produit coché « opération à planifier »).

### 6.3 Achats liés au dossier
- `purchase.order` avec un champ `dossier_id`.
- Smart button **Achats (n)** sur le dossier : bons de commande liés (cercueil/urne, fleurs, célébrant, avis au journal, frais de cimetière…).
- Le bouton « Achats » du partner (achats où le contact est fournisseur) **n'apparaît pas** sur le dossier.
- Hors v1 : compte analytique par dossier pour la marge.

---

## 7. Vue formulaire du dossier

**En-tête (statusbar + boutons)**
- Statusbar §4.
- Smart buttons visibles (pas dans « Plus ») : **Contrat**, **Avis** (Brouillon/Publié — corriger l'icône), **Salles**, **Messages**, **Photos/Diaporama**, **Achats**.

**Haut de fiche**
- Photo, Prénom(s), Nom de famille, Nom usuel.
- Date de naissance, date et lieu du décès, âge calculé.
- Dernière adresse.
- Type de disposition, date et lieu des funérailles, conseiller responsable, répondant.

**Onglets**
1. **Famille et répondant** (§5)
2. **Services** (§6.2)
3. **Avis et hommage** — texte de l'avis, photos, diaporama, messages
4. **Démarches** — checklist (DEC, RRQ, SAAQ, Service Canada, assureurs…) avec date et responsable par item ; la Déclaration de décès y est rattachée
5. **Notes internes**

**Champs retirés** : Employeur, E-mail, Téléphone, Poste, Site Web, TIN, Étiquettes. Pas d'onglet Facturation (passe par le bouton Contrat).

---

## 8. Formulaire Contact standard

- Redevient **100 % standard** : retirer tous les onglets et boutons funéraires de l'héritage de la vue `res.partner`.
- Seul ajout : un smart button **« Dossier funéraire »**, visible uniquement si la personne a un dossier.
- Les fournisseurs et clients ne voient plus rien de funéraire.

---

## 9. Ordre d'implémentation (pas de migration de données)

1. Supprimer les 2 défunts de test de la base.
2. Inventaire du code (§0).
3. Créer le modèle dossier + champs partner (prénom/nom, naissance, décès).
4. Rattacher dans le code avis / salles / photos / messages / démarches / proches au dossier au lieu du partner. Pas de script de migration, pas de compatibilité à préserver avec l'ancienne structure.
5. Ajouter `dossier_id` sur `sale.order` et `purchase.order`.
6. Nettoyer l'héritage de la vue contact.
7. Mettre à jour rapports/PDF pour utiliser prénom/nom séparés.
8. Mettre à jour le module (`-u`). Si la mise à jour bloque à cause des anciennes structures, réinstaller le module sur une base propre est acceptable.
9. Tester : création d'un dossier en « Fin de vie » (personne vivante), passage au décès, contact fournisseur sans aucun élément funéraire.

---

## 10. Hors v1 (ne pas développer maintenant)

- Préarrangements (type de dossier + conversion).
- Génération automatique des opérations depuis le contrat.
- Compte analytique / marge par dossier.
- Étapes configurables.
