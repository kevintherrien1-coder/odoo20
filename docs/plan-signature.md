# Plan : signature du contrat dans l'espace famille (`funeral_contract_sign`)

État : **à valider par Kevin** (6 décembre 2026). Rien n'est codé.

## Ce qui existe déjà (Community, LGPL)

- `sale` : page `/my/orders/<id>` avec bouton « Accepter et signer » (composant
  `portal.signature_form` : nom tapé + signature dessinée), route `/my/orders/<id>/accept`,
  champs `signature`, `signed_by`, `signed_on`, PDF signé posté au chatter, puis paiement en
  ligne si `prepayment_percent` > 0. Accès : contact du devis connecté, ou lien avec jeton.
- Nos modules : le contrat est le devis du dossier, au nom du répondant/acheteur
  (`case.responsible_partner_id` = `order.partner_id`) ; mentions obligatoires et formule de
  résolution dans le PDF ; `cancellation_free_until` (30 jours depuis `signed_on`) ;
  `copy_recipient_id` / `copy_waived` (art. 6) et refus de toute perception pendant le délai
  (`funeral_trust`).

Ce qui manque à la page standard : elle n'est pas faite pour des aînés, n'importe quel
contact du devis peut signer, le vendeur ne signe jamais, aucune autorisation du format
électronique, aucune « signature particulière » pour la renonciation à la copie, et elle
offre le paiement tout de suite (interdit pendant les 30 jours, art. 12).

## Règles lues (LégisQuébec, à jour au 15 octobre 2026)

A-23.001 art. 4 renvoie aux art. 24 à 28 et 30 à 33 de la Loi sur la protection du
consommateur (LPC) :

| Règle | Source | Ce que ça impose |
|---|---|---|
| Écrit sur papier, sauf autorisation expresse du support technologique | LPC 25 | Une question claire « Voulez-vous signer par voie électronique ? » ; si non, le salon prend le relais sur papier |
| Le commerçant signe **et remet** le contrat rempli avant que le consommateur signe, qui peut en prendre connaissance | LPC 27, 31 | Le conseiller signe d'abord ; le devis ne s'envoie pas sans sa signature |
| Signature après toutes les stipulations, portées entièrement à la connaissance du consommateur **sans hyperlien** | LPC 28 | Tout le contrat (lignes, totaux, mentions, formule de résolution) sur l'écran de signature, signature à la fin |
| Contrat formé quand les deux parties ont signé | LPC 30 | Confirmation du contrat à la signature de l'acheteur |
| Double remis dès la signature, électronique seulement avec autorisation, à l'adresse fournie, facile à garder et imprimer | LPC 32 | PDF signé envoyé par courriel à l'adresse confirmée + bouton « Télécharger » |
| Acheteur tenu seulement quand il a son double | LPC 33 | Date d'envoi du double enregistrée |
| Formule de résolution annexée au double si hors établissement | A-23.001 art. 5 | Déjà dans le PDF ; signer en ligne = hors établissement, coché d'office |
| Copie à un tiers désigné, ou renonciation écrite au contrat avec **signature particulière** | art. 6, 7 8° | Écran « personne de confiance » ; une 2e signature si l'acheteur ne désigne personne |
| Résolution sans frais 30 jours après que **chacun** a son double ; aucun paiement avant | art. 10, 12 | Délai calculé de l'envoi du double, pas de la signature ; aucun paiement en ligne pendant le délai |

Signature électronique : la Loi concernant le cadre juridique des technologies de
l'information admet tout procédé qui lie la personne au document. On garde la preuve : nom,
image de la signature, date et heure, adresse IP, navigateur, empreinte SHA-256 du PDF signé.

## Qui signe

Seul **l'acheteur du contrat** (préarrangement ; « répondant » au décès) : la personne dont le
contact est `order.partner_id`, connectée, ou arrivée par le lien envoyé à son courriel. Dans
l'espace famille, son rôle affiché devient « Tout faire (responsable) · signe le contrat ». Les
autres proches voient « Contrat : en attente de la signature de Jean Tremblay », sans bouton.
Si l'acheteur est le bénéficiaire lui-même (il s'achète son préarrangement), il n'a pas
d'espace famille : il signe par le lien du courriel, sur les mêmes écrans simples.

## Parcours de l'acheteur (`/my/contrat/<id>`, un écran par étape)

1. **Votre contrat** : « Vous signez comme acheteur. Lisez-le tranquillement, rien ne presse. »
2. **Lire le contrat** : tout le texte en gros caractères, à faire défiler ; « J'ai tout lu » au bas.
3. **Par courriel ?** « Voulez-vous recevoir et signer ce contrat par voie électronique ? »
   Oui (adresse affichée, à confirmer) / Non, sur papier (activité au conseiller, fin du parcours).
4. **Copie à une personne de confiance** : nom et adresse, ou « Je préfère ne désigner
   personne » suivi de sa propre signature.
5. **Signer** : nom tapé + signature au doigt ou à la souris (`portal.signature_form`).
6. **C'est fait** : « Une copie signée vous a été envoyée par courriel. Vous pouvez annuler sans
   frais jusqu'au 5 janvier 2027. Aucun paiement ne vous sera demandé avant. » + Télécharger.

Accueil de l'espace famille : « Contrat à signer » devient la chose urgente (avant l'avis).

## Conception

Nouveau module `funeral_contract_sign` (LGPL-3), dépend de `funeral_portal` et
`funeral_trust`. Aucune dépendance AGPL ni Enterprise (pas d'app Sign).

- `sale.order` : `seller_signature`, `seller_signed_by`, `seller_signed_on` ;
  `electronic_consent_date` ; `copy_waiver_signature` ; `double_sent_date` ; preuve
  (`sign_ip`, `sign_user_agent`, `signed_pdf_checksum`, `signed_attachment_id`).
- Bouton « Signer pour le salon » (assistant avec le widget `signature` du back-office).
  Toute modification des lignes après coup efface la signature du vendeur.
  « Envoyer » refusé sans elle pour un préarrangement.
- `cancellation_free_until` part de `double_sent_date` (sinon `signed_on`, comme aujourd'hui).
- Préarrangement hors établissement : pas de paiement en ligne (`_has_to_be_paid` faux) tant
  que le délai court.
- `/my/orders/<id>` d'un contrat de dossier redirige vers `/my/contrat/<id>` ; la route
  standard `/accept` refuse ces contrats (un seul chemin, celui qui respecte la loi).
  Le courriel « Envoyer pour signature » pointe vers le nouvel écran.
- PDF : signature du vendeur et de l'acheteur, renonciation signée à part, date d'envoi du
  double ; envoyé par courriel et joint au dossier.

## Phases (un commit par phase)

1. Signature du vendeur, champs de preuve, blocage du chemin standard, délai depuis le double.
2. Écrans de l'acheteur, courriel du double, accueil de l'espace famille.
3. Tests (accès : seul l'acheteur ; vendeur d'abord ; modification = nouvelle signature ;
   aucun paiement pendant le délai ; renonciation signée ; PDF envoyé et empreinte) + docs.

## Décisions à prendre

1. **Contrats au décès** : je propose le préarrangement seulement pour commencer. Un contrat
   au décès signé à distance tombe sous les contrats à distance de la LPC (art. 54.1 et
   suivants, autres règles) : à faire ensuite, après avis d'un juriste.
2. **Annuler en ligne** pendant les 30 jours (bouton « Annuler mon contrat » qui remplit la
   formule de résolution) : je propose de le faire plus tard ; la formule papier/courriel reste.
3. **Paiement en ligne après les 30 jours** : hors de ce plan (le fidéicommis gère les versements).

À faire valider par un juriste : signature dessinée + consentement comme signature valide
d'un contrat de préarrangement ; ordre vendeur puis acheteur en ligne.
