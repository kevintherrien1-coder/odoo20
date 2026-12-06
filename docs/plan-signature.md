# Plan : signature du contrat dans l'espace famille (`funeral_contract_sign`)

État : **validé par Kevin le 6 décembre 2026** : « met en place comme c'est prévu par la loi, fait les préarrangement et le contrat funéraire ». Décisions plus bas.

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

## Décisions (6 décembre 2026)

1. **Préarrangements et contrats au décès.** Le contrat conclu après le décès suit le chapitre
   II.1 de la loi : art. 18.2 (mêmes règles LPC 24 à 28 et 30 à 33), art. 18.3 (mentions) et
   r. 1 art. 5.2 (mention de la liste de prix), absentes du PDF actuel : à ajouter. Signé en
   ligne, c'est aussi un contrat à distance (LPC 54.1 et suivants) : renseignements avant la
   conclusion (54.4, couverts par le contrat affiché en entier), possibilité expresse
   d'accepter, de refuser ou de faire corriger (54.5 : boutons « Refuser » et « Demander une
   correction »), exemplaire dans les 15 jours (54.7 : envoyé tout de suite). Pas de délai de
   30 jours au décès (art. 10 vise les préarrangements).
2. **Annulation en ligne : oui.** Kevin croyait que c'était en personne seulement ; la loi dit
   le contraire : art. 11 (formule « ou un autre avis écrit »), art. 14 (avis écrit après le
   délai) et art. 15 (résolu de plein droit dès l'envoi). Le salon ne peut pas exiger la
   présence. Écran « Mettre fin à mon contrat » pour un préarrangement : l'acheteur confirme,
   l'avis écrit est enregistré (date d'envoi, texte, PDF au chatter, courriel au salon et copie
   à l'acheteur) et le contrat est résolu par `funeral_trust` (`_resolve`, remboursement en
   45 jours). Côté salon, bouton « Avis de résolution reçu » pour un avis papier ou courriel.
3. **Paiement en ligne.** Préarrangement : aucun paiement en ligne (avant 30 jours, art. 12 ;
   après, le salon perçoit comme aujourd'hui par le fidéicommis). Au décès : paiement par carte
   d'Odoo gardé (LPC 54.3 permet un paiement pouvant être rétrofacturé).
4. **Présentation du PDF** (r. 1 art. 1 à 3) : police à empattement équivalente au Times
   (pile « Times New Roman », Liberation Serif, serif), 12 points, interligne 13 points, chiffres
   en gras, encre noire.

À faire valider par un juriste : contrat sur support technologique avec consentement
(LPC 25 modifié en 2024) face au « papier blanc » du r. 1 art. 1 (1988) ; signature dessinée
comme signature valide ; ordre vendeur puis acheteur en ligne. Hors plan : le conseiller qui
fait signer à domicile (commerçant itinérant, LPC 55 et suivants).
