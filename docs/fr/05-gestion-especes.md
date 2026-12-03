# Gestion des espèces

[English](../05-cash-handling.md) · **Français**

C'est le cœur de CashLane : décider quel argent accepter, calculer la monnaie, et suivre chaque pièce.

## L'argent est en centimes entiers

Chaque montant dans le code est un nombre entier de centimes (`cashlane/money.py`). Aucun nombre à virgule flottante n'approche l'argent : les erreurs du type `0.1 + 0.2` sont impossibles. Les billets vont de 500 à 50000, les pièces de 1 à 200. Tout ce qui vaut 500 ou plus est un billet.

## Où va l'argent

`cashlane/inventory.py` tient les comptes de la machine à deux endroits, comme un vrai recycleur d'espèces.

* **Recycleurs :** une trémie par valeur de pièce et, sur les configurations qui en ont un, un recycleur pour les petits billets. L'argent qui s'y trouve **peut être rendu en monnaie**. Chacun a une capacité.
* **Coffre :** une boîte fermée à clé. Les gros billets, toute pièce que la configuration ne peut pas recycler, et tout ce qui arrive quand son recycleur est plein y vont. Il ne sert **jamais** pour la monnaie ; seul le personnel le vide.

Quand une pièce est acceptée, `deposit` la range dans son recycleur s'il y a de la place, sinon dans le coffre, et note où. Les comptes sont enregistrés dans `inventory.json` après chaque mouvement.

## La règle d'acceptation

Avant chaque insertion, et une seconde fois pour un billet tenu en séquestre par le lecteur, la caisse pose la question `can_accept(pièce)` :

1. Pas sur l'écran de paiement en espèces : **non**.
2. Plus rien à payer : **non**.
3. La pièce ne dépasse pas ce qui reste à payer : **oui** (aucune monnaie à rendre).
4. Le rendu de monnaie est en panne : **non** (il ne pourrait de toute façon pas rendre).
5. Sinon : **oui seulement si** la monnaie (pièce moins montant dû) peut être rendue **exactement** avec ce qui est dans les recycleurs à cet instant, en tenant compte de la politique d'arrondi décrite plus bas.

Après chaque pièce acceptée, la caisse recalcule cette réponse pour chaque valeur et l'envoie à deux endroits :

* aux **lecteurs**, sous forme de masques de blocage, pour que le matériel refuse lui aussi ce qu'il ne doit pas prendre ;
* à **l'écran**, qui grise ces billets et pièces.

Les billets subissent un second contrôle en séquestre (le lecteur garde un billet avant de l'empiler et demande à l'ordinateur) : même si l'écriture d'un blocage se perdait, un billet que la caisse ne peut pas rendre ressortirait. Un test casse volontairement les blocages pour le prouver.

## Calcul de la monnaie

`cashlane/change.py`, `make_change(montant, stock)`, renvoie le **moins de pièces possible** qui paient un montant **exactement** avec un stock **limité**, ou `None` si c'est impossible.

### Pourquoi pas la méthode simple

La méthode habituelle « prendre la plus grosse pièce qui rentre » marche avec un nombre illimité de pièces, mais pas avec de vraies trémies qui se vident. Pour rendre 60 centimes avec une pièce de 50, trois pièces de 20 et aucune de 10 : la méthode simple prend la pièce de 50 et reste bloquée avec 10 centimes impossibles à rendre ; la bonne réponse est trois pièces de 20. CashLane la trouve.

### Fonctionnement

1. **Ce qui peut encore être payé.** Pour chaque suite de valeurs (de la plus petite vers la plus grande), on construit l'ensemble de tous les montants que ces pièces peuvent payer ensemble, sous forme d'un ensemble de bits dans un entier Python. Ajouter un stock de `n` pièces de valeur `d` revient à décaler l'ensemble de `d` une fois par pièce. Pour aller vite, `n` est découpé en puissances de deux (1, 2, 4, ...) : 500 pièces coûtent 9 décalages au lieu de 500.
2. **Non rapide.** Si l'ensemble complet ne contient pas le montant, on renvoie `None` tout de suite.
3. **Recherche.** On part de la plus grosse pièce. Pour chacune, on essaie d'abord d'en utiliser le plus possible, puis moins. On écarte tout choix dont le reste ne peut pas être payé par les plus petites pièces (un seul test de bit sur les ensembles précalculés) : la recherche ne s'engage jamais dans une impasse.
4. **Coupe.** On garde la meilleure réponse trouvée. À chaque niveau, on arrête d'essayer moins de la pièce en cours dès que même le meilleur usage possible des plus petites ne pourrait pas faire mieux. C'est sûr, car utiliser une pièce de moins demande toujours au moins une pièce plus petite de plus.

Il existe aussi un mode « faisabilité seulement » qui s'arrête à la première réponse exacte. La règle d'acceptation l'utilise, puisqu'elle n'a besoin que d'un oui ou d'un non.

Une journée simulée complète de 300 clients est passée de 66 secondes à moins d'une seconde quand cette méthode a remplacé la première version. Les tests la comparent à une recherche exhaustive sur 300 stocks aléatoires et chronomètrent les pires cas.

## Rendre la monnaie

Quand le montant dû est couvert :

1. On prépare la monnaie avec `make_change` (mode optimal).
2. **On retire les pièces prévues des comptes avant de payer.** Si la machine s'arrête en cours de route, rien n'est compté deux fois.
3. On demande au distributeur de les rendre. Il indique **ce qui est vraiment sorti**.
4. Les pièces qui n'ont jamais quitté une trémie sont remises dans les comptes.
5. Ce qui n'a pas été rendu (bourrage, trémie vide) devient un **bon** de ce montant, et la panne est signalée au personnel.

## Profils matériels

`cashlane/profiles.py` décrit chaque configuration possible : les pièces qu'elle peut recycler, les capacités, le fonds d'ouverture standard, les seuils bas et la politique d'arrondi. Les capacités sont typiques de la catégorie d'appareil, pas un devis pour un modèle précis.

| Nom | Configuration | Recycle | Arrondi |
| --- | --- | --- | --- |
| `full_recycler` | Recycleur de billets + 8 trémies | billets de 20, 10 et 5 € et les 8 pièces | aucun |
| `nv9_8_hoppers` | Lecteur de billets sans rendu + 8 trémies | les 8 pièces | aucun |
| `nv9_6_hoppers` | Lecteur de billets + 6 trémies | 2 €, 1 €, 50c, 20c, 10c, 5c | aucun |
| `nv9_6_hoppers_roundup` | même configuration | mêmes pièces | jusqu'à 4 centimes |
| `nv9_4_hoppers_roundup` | Lecteur de billets + 4 trémies | 2 €, 1 €, 50c, 10c | jusqu'à 9 centimes |

Choisissez avec `CASHLANE_PROFILE`. [La simulation](04-simulation.md) les compare.

## Politique d'arrondi

Sur les configurations sans trémies de petites pièces, beaucoup de montants de monnaie ne peuvent pas être rendus exactement. Avec `round_up_max` défini, si la monnaie exacte est impossible, la caisse essaie le montant exact plus 1 centime, plus 2, et ainsi de suite jusqu'à la limite, et rend le premier qui fonctionne. **La différence est toujours en faveur du client.** Elle figure sur le ticket (« dont arrondi en votre faveur ») et est comptée par vente (`rounding_gift`). La règle d'acceptation utilise la même politique : une pièce est acceptée exactement quand sa monnaie peut être rendue de cette façon.

## Les bons

Un bon est émis quand la caisse doit à un client de l'argent qu'elle ne peut pas rendre en espèces :

| Raison | Quand |
| --- | --- |
| monnaie non rendue | bourrage ou trémie vide pendant le rendu |
| remboursement non rendu | annulation d'un paiement en espèces quand le remboursement ne peut pas sortir |
| bon supérieur au panier | un bon valait plus que le panier ; le reste n'est jamais rendu en espèces |
| coupure pendant le rendu | voir [la reprise](08-securite.md#reprise-après-une-coupure-de-courant) |
| espèces reçues hors paiement | une pièce créditée alors qu'aucun paiement en espèces n'était ouvert (ne devrait pas arriver ; gardée et rendue) |

Les codes ressemblent à `CL-1A2B3C4D` (8 caractères hexadécimaux aléatoires). Ils sont enregistrés dans `vouchers.json`, imprimés avec un QR code, acceptés à n'importe quelle caisse en les scannant, et ne servent qu'une fois. Les bons sont déduits avant les espèces ou la carte.

## Annuler et rembourser

Avant toute insertion, **Retour au panier** quitte simplement l'écran de paiement. Après une insertion, **Annuler et rembourser** rend le même total sous forme de monnaie (avec les mêmes étapes : préparer, rendre, vérifier), émet un bon pour ce qui n'a pas pu sortir, enregistre l'annulation dans le journal des ventes et imprime un ticket marqué « PAIEMENT ANNULÉ ».
