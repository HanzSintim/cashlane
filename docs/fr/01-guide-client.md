# Guide du client

[English](../01-customer-guide.md) · **Français**

Voici comment un client utilise une caisse automatique CashLane. Chaque étape correspond à ce que fait l'écran client aujourd'hui.

## Langue

L'écran démarre en **français**. Le bouton en haut à droite (`English` / `Français`) change la langue pour le client en cours. À la fin de la vente, le client suivant recommence en français. Les prix suivent la langue (`7,99 €` en français, `€7.99` en anglais), tout comme le ticket imprimé, noms des produits compris.

## 1. Scanner les articles

* Scannez chaque code-barres avec le scanner. Le scanner écrit dans la case **Scanner un article** ; inutile de cliquer avant.
* Les articles sans code-barres (pain, fruits et légumes) sont sur des boutons sous **Articles sans code-barres**. Touchez un bouton pour l'ajouter.
* Changez une quantité avec `−` et `+` à côté de l'article. À zéro, il est retiré.
* Un code-barres inconnu affiche un message qui demande d'appeler un employé. Rien n'est ajouté.
* **Vider le panier** vide le panier pour recommencer.

Le total se met à jour au fur et à mesure.

### Utiliser un bon

Si vous avez un bon CashLane (code qui commence par `CL-`, imprimé aussi en QR code), scannez ce code comme un article avant de payer. Sa valeur est déduite du total et apparaît comme une ligne du panier. Un bon ne sert qu'une fois. S'il couvre tout le panier, les boutons de paiement sont remplacés par **Terminer (payé par bon)**. Si un bon vaut plus que le panier, la différence revient sous forme d'un nouveau bon, jamais en espèces.

## 2. Choisir le moyen de paiement

* **Payer en espèces** ouvre l'écran de paiement en espèces.
* **Payer par carte** envoie le montant au terminal. Suivez le terminal. Si la carte est refusée, vous revenez où vous étiez avec un message, et rien n'est débité.

## 3. Payer en espèces

L'écran de paiement affiche :

* **Reste à payer**, en grands chiffres ;
* le **Total** et les **Espèces insérées** jusqu'ici ;
* **La caisse accepte en ce moment** : chaque billet et chaque pièce acceptés, dans leurs vraies couleurs. Ceux qui sont **grisés** ne peuvent pas être acceptés pour le moment, parce que la machine n'aurait pas la monnaie à rendre. Une ligne dessous explique pourquoi et les énumère.

Insérez billets et pièces un par un. Chaque pièce acceptée apparaît sous les chiffres, et la liste de ce qui est accepté se met à jour après chaque insertion.

Si une pièce ou un billet ressort, un message dit pourquoi :

| Message | Signification |
| --- | --- |
| Pas assez de monnaie dans la caisse pour celui-ci | La machine ne pourrait pas rendre la monnaie sur ce billet ou cette pièce. Utilisez plus petit, ou payez le reste par carte. |
| Non reconnu. Merci de le reprendre. | Le lecteur ne l'a pas reconnu (abîmé, étranger ou faux). |
| Cette caisse n'accepte pas ce billet | Les billets de 200 € et de 500 € ne sont pas acceptés. |
| La caisse n'accepte pas d'espèces pour le moment | Vous n'êtes pas sur l'écran de paiement en espèces. |

Autres boutons de l'écran de paiement :

* **Payer plutôt par carte** (avant d'insérer de l'argent) ou **Payer le reste par carte** (après). La carte ne paie que ce qui reste.
* **Retour au panier**, avant d'insérer de l'argent.
* **Annuler et rembourser**, après avoir inséré de l'argent. Votre argent ressort sous forme de monnaie.

Quand le montant est couvert, la machine rend la monnaie aussitôt.

## 4. Monnaie, ticket et bon

Le dernier écran affiche **Merci !**, la monnaie à prendre (dessinée avec les vrais billets et pièces qui sortent) et un résumé du ticket. Le ticket imprimé liste les articles, le moyen de paiement et la monnaie rendue.

**Si la machine ne peut pas rendre toute la monnaie** (pièces bloquées, ou trémie vide), vous n'attendez pas un employé. La partie non rendue s'affiche dans un cadre en pointillés sous forme de **code de bon**, imprimé aussi sur le ticket avec un QR code. Scannez ce code à n'importe quelle caisse CashLane comme moyen de paiement, ou présentez ce bon à l'accueil.

S'il n'y a plus de papier dans l'imprimante, l'écran vous demande de noter le code du bon affiché.

L'écran revient au début tout seul après 20 secondes (45 secondes si un bon a été émis), ou tout de suite avec **Nouvelle course**.

## Si le courant coupe pendant votre paiement

Votre paiement est enregistré au fil de l'eau. Quand la caisse redémarre :

* si vous scanniez ou insériez des espèces, votre panier et l'argent déjà inséré sont toujours là : continuez ;
* si le courant a coupé pendant le rendu de la monnaie, la caisse ne peut pas savoir combien est sorti : elle vous donne un bon pour la monnaie qu'elle ne peut pas confirmer, et le personnel est prévenu ;
* si cela s'est produit pendant un paiement par carte, le personnel vérifie le terminal avant qu'on vous demande de payer à nouveau.
