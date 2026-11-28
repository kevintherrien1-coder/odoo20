# Plan : panier lié au rassemblement et bon de commande au fournisseur

État : **codé** le 28 novembre 2026 (`funeral_shop`). Frais de livraison gardés par nous,
livraison demandée 2 h avant, alerte si le fleuriste n'a pas confirmé après 4 h.

## Flux visé

1. Avis de décès, bouton « Envoyer des fleurs » (fait).
2. Page des fleurs, « Ajouter au panier » pour ce rassemblement et ce fournisseur.
3. Message de la carte et nom de l'expéditeur.
4. Paiement par le module `payment`.
5. Paiement confirmé : la commande de vente est confirmée.
6. Odoo crée un bon de commande (PO) au fournisseur, en livraison directe.
7. Le PO est confirmé et envoyé par courriel au fournisseur.
8. Le fournisseur accuse réception ; sinon, un employé est alerté.

## Recommandation : « Dropship », pas « Acheter »

| Route | Effet | Verdict |
|---|---|---|
| Acheter | Le fournisseur livre chez nous, nous livrons ensuite. Crée des réceptions et du stock. | Seulement si le salon manipule les fleurs. |
| Dropship (`stock_dropshipping`) | Le fournisseur livre directement à l'adresse de la commande de vente, donc au lieu. | Recommandé. |

Constaté dans le code d'Odoo 20 :

- En dropship, le regroupement des PO se fait par référence de commande : à confirmer par un
  test qu'on obtient bien un PO par commande de vente et par fournisseur.
- Un PO créé par une règle d'achat reste en brouillon : la confirmation automatique est à coder.
- `button_confirm` n'envoie pas lui-même le courriel au fournisseur : envoi à coder avec le
  gabarit de PO d'Odoo.
- Avec la double approbation, un PO peut rester « à approuver ».
- Sans précision, Odoo choisit le fournisseur selon la liste de prix du produit. Il pourrait
  prendre un fleuriste qui ne dessert pas le lieu : il faut forcer `supplierinfo_id`.

## Étapes

### A. Panier
- Champs sur `sale.order` : rassemblement, fournisseur, message de la carte, expéditeur.
- Un panier = un rassemblement et un fournisseur. Sinon, proposer de vider le panier.
- Produits des fleuristes : achat possible seulement depuis un rassemblement (contrôle serveur
  à l'ajout, au changement de quantité et au paiement).
- Revérifier desserte, délai, état et publication avant la transaction.

### B. Livraison et frais
- Adresse de livraison = lieu ; la salle, l'heure et le nom du défunt vont dans les consignes.
- Frais de la desserte ajoutés comme ligne de commande ; pas de choix de transporteur.
- L'adresse de facturation reste celle de l'acheteur.

### C. Paiement
- Formulaires du module `payment` seulement.
- Essais avec le fournisseur de démonstration, puis Stripe en mode test.
- Un paiement en attente (virement) ne confirme pas la commande, donc aucun PO.

### D. Bon de commande
- Installer `stock_dropshipping` ; route Dropship sur les produits des fleuristes.
- Date de livraison demandée avant le rassemblement (marge à choisir).
- PO avec lieu, salle, date, heure, défunt, message de la carte et consignes. Aucun prix de
  vente ni coordonnée inutile de l'acheteur.
- Confirmation automatique, courriel, puis suivi de l'accusé de réception (`acknowledged`).
- Un échec (courriel, approbation, fournisseur introuvable) crée une activité pour un employé ;
  il ne doit pas annuler un paiement déjà reçu.

### E. Changements
- Rassemblement déplacé ou annulé avec des commandes : alerter un employé, qui contacte le
  fleuriste. Pas d'annulation ni de remboursement automatiques au départ.

### F. Tests
- Délai dépassé entre le panier et le paiement, produit d'un autre fournisseur, deux fleuristes
  pour un même produit, un seul PO par commande, aucun PO sans paiement, échec du courriel.

## Prérequis
- Serveur de courriel sortant (non vérifié) et courriel sur chaque fournisseur.
- Taxes, devise et pays de la société (encore « États-Unis »).
- Coût de chaque produit dans la liste de prix du fournisseur.

## Décisions du 28 novembre (remplacent ce qui précède en cas de contradiction)
- Route **Dropship**. La réception de livraison directe, validée par un employé, confirme que
  la commande a été livrée.
- **Un seul fournisseur par produit** (contrainte pour les produits des fleuristes). Plus
  besoin de choisir le fournisseur sur la ligne.
- PO confirmé automatiquement, envoyé par courriel avec un bouton **Confirmer la commande**
  (accusé de réception `acknowledged`). Le bouton ouvre une page avec un second clic : le lien
  natif confirme dès l'ouverture, ce qu'un antivirus de courriel pourrait déclencher.
- PO et courriel : lieu, salle, date, heure, nom du défunt, message de la carte.
- Alertes à un employé : PO non confirmé après un délai, livraison non validée à l'heure
  prévue, échec d'envoi, rassemblement modifié ou annulé.
- Paiement en ligne immédiat seulement (pas de virement ni d'autorisation sans capture).
- Un rassemblement et un fournisseur par panier.

## Décidé
1. Frais de livraison gardés par nous (pas sur le PO).
2. Livraison demandée 2 heures avant le rassemblement.
