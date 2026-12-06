# Guide du personnel

[English](../02-staff-guide.md) · **Français**

L'écran du personnel est à l'adresse `/operator` (par exemple http://localhost:8400/operator). Il montre une caisse et se met à jour en direct. Il démarre en français ; le bouton de langue passe en anglais et le choix est mémorisé sur l'appareil. Tout ce qui s'y trouve, alertes et journal d'activité compris, existe dans les deux langues.

## Connexion

Tout l'écran du personnel demande le code PIN : les actions, et les données en direct elles aussi (stock, recettes, alertes, activité), qui ne commencent à arriver qu'après la connexion.

* **Quel code :** la première ligne de la console du serveur l'indique à chaque démarrage. Si `CASHLANE_STAFF_PIN` est défini (4 à 8 chiffres), c'est le code, et il remplace celui qui était enregistré. S'il n'est pas défini et qu'aucun code n'existe encore, un code aléatoire à 6 chiffres est créé et affiché : `[cashlane] new staff PIN: ......`. Notez ce code. Sinon, le code enregistré est conservé.
* Le code est enregistré uniquement sous forme d'empreinte salée dans `data/staff.json`. Personne ne peut le relire depuis le fichier. Pour définir un nouveau code (ou en cas d'oubli), arrêtez le serveur et redémarrez avec `CASHLANE_STAFF_PIN` défini.
* **Cinq mauvais essais** bloquent la connexion pendant une minute.
* Une connexion dure une journée de travail (8 heures) et s'oublie à la fermeture de l'onglet. **Déconnexion** la termine tout de suite.

## Ce que montre l'écran

**Rangée du haut**

| Chiffre | Signification |
| --- | --- |
| Ventes du jour | Montant et nombre de ventes terminées depuis minuit. Les ventes annulées ne comptent pas. |
| Dont espèces (monnaie déduite) | Espèces insérées moins la monnaie rendue. Peut dépasser la part espèces des ventes quand des bons ont été émis : cette différence est de l'argent dû aux clients. |
| Dont carte | Paiements par carte du jour. |
| Fonds de caisse rendable | Valeur de tout ce que la machine peut rendre en monnaie. |
| Dans le coffre fermé | Valeur de l'argent qui ne peut pas être rendu (gros billets, et trop plein des trémies pleines). |

**Monnayeurs de rendu.** Une ligne par trémie (et par tambour à billets sur les configurations qui recyclent les billets) : la pièce, le nombre par rapport à la capacité, et une barre de niveau. Une barre **hachurée** indique un niveau sous le seuil bas. Une barre avec un **épais contour noir** indique une trémie vide.

**À traiter.** Les alertes, les plus urgentes en premier. Les cadres noirs sont des erreurs, les gris des avertissements. « Tout va bien. » quand il n'y a rien.

**Coffre.** Ce qui se trouve dans le coffre fermé, pièce par pièce, et son taux de remplissage.

**Activité.** Les derniers événements de la caisse avec l'heure : paiements commencés, pièces acceptées et où elles sont rangées, pièces rendues et pourquoi, monnaie rendue, bons émis, pannes, actions du personnel. En haut, **Journal des ventes intact : N enregistrements scellés** (voir plus bas).

En haut à droite : ce que fait le client en ce moment (scan, paiement en espèces, carte, rendu, vente terminée) et un point plein blanc quand l'écran est connecté, vide quand il ne l'est pas.

## Tâches courantes

### Recharger la monnaie

* **+10** ajoute dix pièces à une trémie.
* **Remplir** remplit cette trémie à sa capacité.
* **Remettre le fonds standard** remonte chaque trémie au fonds d'ouverture standard, sans rien retirer à ce qui dépasse.

Mettez d'abord les pièces physiquement, puis appuyez sur le bouton : le bouton enregistre ce que vous avez ajouté. Si un client est en train de payer en espèces, la liste des billets acceptés se met à jour aussitôt.

### Vider le coffre

Retirez le contenu du coffre, puis appuyez sur **Vider le coffre** et confirmez. Le montant retiré est écrit dans le journal d'activité.

### Routine conseillée par la simulation

Sans aide du personnel, une caisse sans recycleur de billets manque de pièces de 2 € après environ 70 à 150 clients. Avec un passage environ tous les 25 clients (à peu près toutes les heures), aucun client n'a été refusé dans la simulation. Les chiffres sont dans [la simulation](04-simulation.md).

## Alertes et que faire

| Alerte | Ce qui s'est passé | Que faire |
| --- | --- | --- |
| `€2 est vide` | Cette trémie n'a plus de pièces. La caisse refuse les billets qui demanderaient ces pièces en monnaie. | La recharger. |
| `€2 est presque vide` | Sous le seuil bas de cette trémie. | Recharger bientôt. |
| `Le monnayeur €20 est plein` | Les suivantes vont au coffre. | Rien d'urgent ; vider ou rééquilibrer quand c'est pratique. |
| `Le coffre est presque plein` | 80 % de ses 1000 pièces. | Vider le coffre. |
| `Rendu de monnaie : Le monnayeur €2 s'est arrêté avec 3 pièces non rendues` (ou `Rendu bloqué à ...`) | Une trémie s'est bloquée ou vidée en rendant la monnaie. Le client a reçu un bon pour le reste. Tant que cette alerte est affichée, la caisse n'accepte que jusqu'au montant dû, pour n'avoir jamais à rendre de monnaie. | Débloquer, recharger si besoin, puis appuyer sur **Marquer les pannes comme traitées**. |
| `Billet coincé : intervention nécessaire` | Un billet est bloqué dans le lecteur. « Hors de portée du client » signifie qu'il a dépassé l'endroit où le client peut le reprendre. | Ouvrir le lecteur, le dégager, redémarrer la caisse. |
| `Coffre à billets plein` | Le magasin du lecteur de billets est plein. | Le vider. |
| `Le monnayeur d'entrée ne répond pas` / `Le lecteur de billets ne répond pas` | La caisse ne peut pas parler à cet appareil. | Vérifier son câble et son alimentation. L'alerte disparaît seule dès qu'il répond. |
| `Imprimante de tickets sans papier` / `ne répond pas` | Le dernier ticket n'a pas été imprimé. S'il portait un bon, le code a été affiché au client à l'écran. | Mettre du papier ou vérifier l'imprimante. |
| `Coupure pendant un paiement par carte (vente ...)` | La caisse a redémarré pendant un paiement par carte. Elle ne sait pas si la carte a été débitée. | Vérifier la dernière transaction du terminal **avant** que le client ne paie à nouveau. Puis **Marquer les pannes comme traitées**. |
| `Coupure pendant le rendu de monnaie (vente ...)` | La caisse a redémarré pendant le rendu. Elle a donné au client un bon pour la monnaie non confirmée, et ses comptes de trémies peuvent être faux. | Compter les trémies, corriger avec les boutons de recharge, puis **Marquer les pannes comme traitées**. |
| `Journal des ventes modifié ou abîmé à la ligne N` | Le journal scellé ne se vérifie plus à partir de la ligne N (un enregistrement a été modifié, supprimé ou déplacé). Les ventes continuent. | Ne pas modifier le journal. En garder une copie et le signaler. Voir [sécurité et traçabilité](08-securite.md). |

## Les bons

La caisse crée un bon quand elle doit à un client de l'argent qu'elle n'a pas pu rendre en espèces : monnaie non sortie, remboursement impossible, ou bon supérieur au panier. Chaque bon a un code comme `CL-1A2B3C4D`, est enregistré dans `data/vouchers.json` avec sa valeur, sa raison et l'heure, et peut servir une fois à n'importe quelle caisse. Chaque bon émis figure aussi dans le journal d'activité.
