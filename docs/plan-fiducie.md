# Plan : fidéicommis des contrats de préarrangement (`funeral_trust`)

État : plan validé par Kevin le 6 décembre 2026 avec les recommandations A à E (débours inclus,
10 % gardés, sépulture hors champ, écritures facultatives, `/prearrangement` inchangé sauf le texte
des droits). Phases 1 à 3 faites dans `funeral_trust` ; un seul commit par module.

> Ce n'est pas un avis juridique. Le plan suit le texte de la loi lu sur LégisQuébec le
> 6 décembre 2026 ; les points marqués **juriste** doivent être confirmés par un avocat ou
> par l'OPC avant la mise en production.

## Sources lues

- **Loi sur les arrangements de services funéraires et de sépulture**, RLRQ c. A-23.001
  (nouveau titre depuis 2018), à jour au 15 octobre 2026 :
  https://www.legisquebec.gouv.qc.ca/fr/document/lc/A-23.001
- **Règlement d'application**, c. A-23.001, r. 1 (forme, mentions obligatoires, 5 ans de
  conservation, exemption du serment au décès).
- **Règlement sur le registre des contrats**, c. A-23.001, r. 2 (en vigueur depuis le
  18 janvier 2021).
- L'ancienne spec « fiducie contrat préarrangement » (chat claude.ai e0528dfe…) n'est pas
  lisible d'ici : si elle contient des choix, colle-la et je l'intègre.

## Ce que la loi change au module actuel

| Sujet | `funeral_prearrangement` aujourd'hui | Ce que dit la loi |
|---|---|---|
| Base du dépôt | 90 % des biens + services, débours exclus | Art. 21 : **toute somme perçue** en vertu du contrat ; le vendeur *peut* garder au plus 10 % du montant perçu pour ce qui n'est pas fourni, et ce qui paie des biens/services déjà fournis. Rien n'exclut les débours de tiers. |
| Moment | Montant pour un contrat payé en entier | Le dépôt suit **chaque perception**, dans les 45 jours (art. 21, amende art. 61). |
| Contrat en ligne / à domicile | Annulation 30 jours | Art. 12 : **aucun paiement perçu ni bien fourni** avant la fin des 30 jours qui suivent la remise du double (amende art. 61, 4°). Formule de résolution de l'annexe 1 jointe au double (art. 5). |
| Pénalité après 30 jours | « max 10 % des biens/services non fournis » | Art. 17-18 : le vendeur garde les 10 % non déposés et sa part des revenus ; il rend dans les 45 jours tout ce qui est en fidéicommis + les revenus indexés à l'IPC. |

## Scénarios couverts

Chaque scénario dit ce que le module fait et l'article qui le fonde.

1. **Avant de signer** : consultation du registre des contrats et remise de la preuve à
   l'acheteur (r. 2, art. 7). Le module exige la date de consultation et la preuve jointe
   avant de confirmer le contrat.
2. **Signature** : mentions obligatoires vérifiées (art. 7, r. 1 art. 3.1, 4, 5.1), dont la
   date de naissance du bénéficiaire, le tiers à qui envoyer la copie et la mention du
   registre. Contrat hors établissement : formule de résolution imprimée avec le double.
   Pas de clause d'indexation (art. 9).
3. **Copie au tiers désigné** dans les 10 jours, ou renonciation signée (art. 6). Échéance
   et activité.
4. **Inscription au registre** dans les 45 jours (r. 2, art. 10), frais 10 $ ou 30 $ selon
   le total (art. 11). Le registre de l'OPC n'a pas d'API connue : le module suit les dates,
   les numéros et les frais, l'inscription se fait à la main.
5. **Délai de 30 jours hors établissement** : paiement refusé dans Odoo tant que le délai
   court (art. 12). Résolution dans le délai : aucun frais, inscription des frais de registre
   à se faire rembourser si résolu dans les 45 jours (r. 2, art. 12). Décès pendant le délai :
   renonciation écrite au reste du délai (art. 10, al. 2).
6. **Paiement comptant** : une perception, un dépôt dû dans les 45 jours.
7. **Paiement par versements** : échéancier sur le contrat ; chaque versement perçu crée son
   propre dépôt dû dans 45 jours.
8. **Dépôt chez le dépositaire** : bordereau par lot (art. 24 : nom, adresse, n° de contrat,
   montant par acheteur ; langue du contrat au premier dépôt), PDF pour l'institution.
   Le dépositaire doit avoir signé l'engagement de l'annexe 2 (art. 20) ; le module le
   conserve. Suivi de l'avis du dépositaire à l'acheteur dans les 30 jours (art. 36).
9. **Retard de dépôt** : alerte à J-10 et en retard (amende art. 61, 5°, et administrateurs
   solidaires, art. 60).
10. **Revenus** : chaque mars, saisie du taux IPC (Statistique Canada) et du solde annuel
    moyen ; la part retenue est répartie au prorata de chaque contrat (art. 27-29) ; le reste
    est noté comme revenu du vendeur (art. 30). On saisit les chiffres du relevé du
    dépositaire et le module montre l'écart avec son calcul.
11. **Bien ou service fourni avant le décès** (ex. urne remise, inscription gravée) :
    accusé de réception ou avis à l'acheteur (art. 37, art. 16), puis retrait de la somme
    prévue au contrat (art. 31, 2°).
12. **Modification du contrat** : avenant (art. 7, dernier alinéa) ; si le total baisse,
    remboursement et retrait de la différence (art. 31, 5°) ; mise à jour du registre dans
    les 45 jours (r. 2, art. 13).
13. **Résolution par l'acheteur après 30 jours ou signée à l'établissement** : calcul du
    remboursement (sommes en fidéicommis + revenus retenus) et de la pénalité (10 % non
    déposés + revenus du vendeur), échéance de 45 jours, reçu signé, retrait (art. 13-18,
    31, 1°), date de résolution au registre (r. 2, art. 14). Les héritiers ou le liquidateur
    peuvent aussi résoudre (r. 1, art. 5.1).
14. **Décès, exécution du contrat** : à la conversion du dossier « Au décès » (déjà dans
    `funeral_prearrangement`), demande de retrait au dépositaire avec déclaration du vendeur
    (n° d'attestation du bulletin de décès, biens et services fournis, montant), assermentée
    ou accompagnée de l'écrit signé du liquidateur ou du proche (art. 31, 6° ; r. 1, art. 12).
    Registre : date où tout a été fourni (r. 2, art. 14).
15. **Décès avant le paiement complet** : la loi est muette. Le module calcule le solde
    impayé et le facture à la succession ; les sommes en fidéicommis sont retirées comme au
    point 14. **Juriste** : clause du contrat à prévoir.
16. **Défaut de paiement** : la loi est muette. Le module marque le contrat en défaut après
    N jours (réglable), relance, puis propose soit une modification (réduire les biens et
    services au montant payé, point 12), soit une résolution traitée comme au point 13.
    **Juriste** : le vendeur peut-il résoudre lui-même, et avec quelle pénalité ?
17. **Transfert vers une autre entreprise funéraire** (la famille déménage) : la loi ne
    prévoit aucun retrait pour transfert, et un changement de dépositaire porte sur la
    totalité des fonds (art. 35). Le module le traite comme une résolution (point 13) suivie
    d'un nouveau contrat chez l'autre entreprise. **Juriste** : cession de contrat avec le
    consentement de l'acheteur.
18. **Changement de dépositaire ou vente de l'entreprise** : transfert de la totalité, en une
    fois, avec la liste des acheteurs et la comptabilité par acheteur (art. 35 ; r. 1,
    art. 8-10).
19. **Jugement** ordonnant la libération d'une somme : retrait sur copie conforme (art. 31, 7°).
20. **Rapports** : relevé par contrat (perçu, déposé, retiré, revenus, solde) ; registre de
    tous les contrats ; échéancier des dépôts ; rapport à l'OPC sur demande (art. 84) ;
    rapprochement avec le relevé du dépositaire. La loi n'impose pas de rapport annuel au
    vendeur ; le relevé annuel par acheteur est offert, pas exigé.

Hors champ v1 : contrats d'achat préalable de **sépulture** (cimetière : écrit séparé, dépôt
de 100 % seulement si la sépulture n'est pas déterminée, art. 4, 8, 22), placements choisis
par le vendeur (art. 26), administration provisoire (art. 40-45, faite par l'OPC).

## Conception

Nouveau module `funeral_trust`, dépend de `funeral_prearrangement` et `account`.
`funeral_prearrangement` garde le contrat ; on corrige son calcul de fiducie selon la
décision A ci-dessous.

| Modèle | Rôle |
|---|---|
| `ofunero.trust.depositary` | Institution, engagement de l'annexe 2 (date, PDF), journal bancaire du compte en fidéicommis, actif |
| `ofunero.trust.account` | Registre d'un contrat : contrat, acheteur, bénéficiaire, langue, dépositaire, état (délai de 30 jours, actif, en défaut, résolu, exécuté, fermé), soldes calculés, dates du registre de l'OPC, copie au tiers, avis du dépositaire |
| `ofunero.trust.movement` | Ligne du registre : perception, dépôt, revenu retenu, retrait (motif = paragraphe de l'art. 31), remboursement ; montant, date, échéance, pièce jointe |
| `ofunero.trust.batch` | Bordereau de dépôt ou de retrait (art. 24), PDF, état brouillon / envoyé / confirmé |
| `ofunero.trust.revenue` | Calcul annuel IPC (art. 27-29) et répartition par contrat |

- Perceptions : à partir des paiements Odoo (`account.payment`) liés au contrat ; paiement
  refusé pendant le délai de 30 jours.
- Assistants : résolution, modification à la baisse, bien fourni avant décès, exécution au
  décès, défaut, changement de dépositaire.
- PDF : formule de résolution, bordereau, déclaration de retrait au décès, accusé / avis
  de l'art. 37, relevé par contrat.
- Tâche planifiée quotidienne : échéances (dépôts 45 j, copie 10 j, registre 45 j,
  remboursement 45 j, fin du délai de 30 j).
- Droits : groupe « Fidéicommis » (lecture conseillers, écriture comptabilité).
- Écritures comptables : v1 note les mouvements et lie les paiements ; les écritures du
  compte en fidéicommis (passif envers les acheteurs) viennent en phase 3.

## Phases (un commit par phase)

1. **Registre et dépôts** : modèles, perceptions, échéances de 45 jours, bordereaux, blocage
   du délai de 30 jours, correction du calcul dans `funeral_prearrangement`, tests.
2. **Événements du contrat** : registre de l'OPC, copie au tiers, formule de résolution,
   résolution, modification, bien fourni avant décès, exécution au décès, défaut, transfert.
3. **Revenus et rapports** : IPC annuel, changement de dépositaire, relevés et
   rapprochement, écritures comptables.

## Décisions à prendre

- **A. Débours de tiers** : la loi semble les mettre en fidéicommis (art. 21 : « toute
  somme qu'il perçoit »). Recommandé : les inclure (et revenir sur la décision du
  5 décembre).
- **B. Part retenue** : garder le maximum de 10 % permis (recommandé, réglable par société)
  ou tout déposer.
- **C. Sépulture** : hors champ v1 (recommandé) ou inclus.
- **D. Comptabilité** : registre seulement en v1, écritures en phase 3 (recommandé), ou
  écritures dès la phase 1.
- **E. Demande en ligne** : elle reste une demande (devis brouillon) ; si le contrat est
  ensuite signé à distance, aucun paiement avant 30 jours. Rien à changer sur `/prearrangement`.
