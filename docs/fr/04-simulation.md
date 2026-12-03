# Choix du matériel : la simulation

[English](../04-day-simulation.md) · **Français**

Avant d'acheter le matériel, la question clé est : **quelle configuration permet aux clients qui paient en espèces de payer sans être refusés, et quel travail cela demande au personnel ?** `cashlane/daysim.py` y répond en faisant passer des journées entières de clients simulés dans le vrai code de la caisse.

## Fonctionnement

Pour chaque profil matériel et chaque journée simulée :

1. Une caisse neuve démarre avec le fonds standard du profil.
2. 300 clients passent, l'un après l'autre.
3. Chacun reçoit un panier aléatoire. 40 % commencent à payer en espèces, les autres par carte.
4. Un client qui paie en espèces reçoit un porte-monnaie aléatoire et insère son argent pièce par pièce **en passant par le même code que l'écran de la caisse**, règle d'acceptation et blocages des lecteurs compris.
5. Si la caisse refuse une pièce ou un billet, le client essaie le reste de son argent, du plus petit au plus grand. Si rien n'est accepté, il paie le reste par carte.
6. En option, le personnel passe tous les N clients et remet toute trémie sous son seuil bas au niveau du fonds standard.
7. Tout est compté : refus, clients obligés de finir par carte, bons, arrondis offerts, pièces rendues et reçues par valeur, moment où la première trémie se vide, recharges.

20 jours par profil, chacun avec sa propre graine aléatoire : les résultats sont reproductibles.

## Le modèle, et pourquoi

Chaque chiffre vient de ce modèle, pas d'un vrai magasin. Chaque hypothèse est un réglage que l'on peut changer pour relancer l'étude.

| Hypothèse | Valeur | Raison |
| --- | --- | --- |
| Clients par jour | 300 | Une caisse chargée sur environ 12 heures d'ouverture. |
| Part qui paie en espèces | 40 % | Une valeur moyenne pour la France ; changez avec `--cash-share` pour tester 20 % ou 60 %. |
| Articles par panier | loi géométrique, moyenne 6 | Les paniers en caisse automatique sont petits. |
| Prix d'un article | loi lognormale, médiane 2,50 € | Prix alimentaires courants. |
| Fins de prix | 45 % en 9, 20 % en 5, 15 % en 0, le reste quelconque | Les prix en rayon se regroupent sur ces fins. |
| Billets du porte-monnaie | nombres de Poisson : 5 € (0,6), 10 € (0,7), 20 € (0,9), 50 € (0,3) ; complétés par des billets jusqu'à couvrir le panier | Qui paie en espèces apporte assez. |
| Pièces du porte-monnaie | environ 7 pièces, surtout des petites | Les porte-monnaie se remplissent de 1, 2 et 5 centimes. |
| Habitude de paiement | 40 % règlent d'abord les centimes en pièces, puis un billet ; 60 % donnent le plus petit billet qui couvre le total | Deux habitudes courantes. |
| Personnel | aucun, ou un passage tous les 25 clients (environ toutes les heures) | Les deux extrêmes à comparer. |

## Résultats

Deux séries de 20 jours sont enregistrées dans `results/` : `daysim_no_refill.json` et `daysim_hourly_refill.json`. Chaque fichier contient les hypothèses, un résumé par profil et chaque journée en détail.

### Avec un passage du personnel environ toutes les heures

| Configuration | Clients espèces refusés au moins une fois | Recharges par jour | Arrondi offert par jour | Pièces de 2 € sorties par jour |
| --- | --- | --- | --- | --- |
| Recycleur de billets + 8 trémies | 0 % | 5,5 | 0 € | 79 |
| Lecteur de billets + 8 trémies | 0 % | 2,3 | 0 € | 493 |
| Lecteur + 6 trémies (sans 1 et 2 centimes), monnaie exacte seulement | **74,5 %** | 0,3 | 0 € | 135 |
| Lecteur + 6 trémies, monnaie arrondie aux 5 centimes | 0 % | 2,3 | 2,41 € | 496 |
| Lecteur + 4 trémies, monnaie arrondie aux 10 centimes | 0 % | 2,2 | 5,54 € | 501 |

### Sans aucune aide du personnel de la journée

| Configuration | Clients espèces refusés au moins une fois | Obligés de finir par carte | Premier client à trouver une trémie vide |
| --- | --- | --- | --- |
| Recycleur de billets + 8 trémies | 17,1 % | 11,5 % | 99e |
| Lecteur de billets + 8 trémies | 17,4 % | 13,4 % | 71e |
| Lecteur + 6 trémies, monnaie exacte seulement | 74,5 % | 67,1 % | jamais (personne n'a de monnaie) |
| 6 trémies, arrondi aux 5 centimes | 18,4 % | 14,4 % | 71e |
| 4 trémies, arrondi aux 10 centimes | 12,5 % | 10,1 % | 91e |

## Ce que cela veut dire pour l'achat

1. **La monnaie exacte demande des trémies de 1 et 2 centimes, ou une politique d'arrondi.** Sans l'une ou l'autre, les trois quarts des clients espèces se voient refuser un billet, parce que presque chaque montant de monnaie se termine par un centime impair. Arrondir la monnaie en faveur du client coûte environ 2,40 € par jour (aux 5 centimes) ou 5,50 € par jour (aux 10 centimes) dans ce modèle.
2. **Les pièces vont dans un seul sens.** Les billets vont au coffre mais la monnaie sort en pièces. Sans recycleur de billets, la trémie de 2 € perd environ 490 pièces (environ 990 €) par jour : elle doit être grande et rechargée environ deux fois par jour.
3. **Un recycleur de billets divise ce débit par environ six** (79 pièces de 2 € par jour), parce que les petits billets ressortent en monnaie. C'est la pièce chère : la simulation permet au magasin de mettre son prix en balance avec le temps du personnel.
4. **Quelqu'un doit surveiller la caisse.** Avec un passage par heure, aucune configuration capable de rendre la monnaie exacte n'a refusé personne. Sans personne, toutes commencent à refuser des billets au cours de la journée.

Pour un premier prototype, les résultats désignent **un lecteur de billets (sans rendu) avec 8 trémies**, ou 6 trémies avec la politique d'arrondi si les trémies de 1 et 2 centimes sont difficiles à trouver, avec de grandes trémies de 2 € et de 1 €.

## Études complémentaires

`cashlane/studies.py` traite quatre questions de plus avec le même modèle, 10 jours par scénario. Résultats dans `results/studies.json`.

### 1. La réponse change-t-elle avec la part de clients espèces ?

Passage du personnel tous les 25 clients.

| Configuration | Part espèces | Refusés | Recharges par jour | Pièces de 2 € sorties par jour | Arrondi par jour | Clients par heure au maximum |
| --- | --- | --- | --- | --- | --- | --- |
| Recycleur de billets + 8 trémies | 20 % | 0 % | 1,6 | 37 | 0 € | 84 |
| | 40 % | 0 % | 5,6 | 79 | 0 € | 84 |
| | 60 % | 0 % | 7,8 | 117 | 0 € | 85 |
| Lecteur de billets + 8 trémies | 20 % | 0 % | 1,0 | 250 | 0 € | 84 |
| | 40 % | 0 % | 2,4 | 489 | 0 € | 84 |
| | 60 % | 0 % | 3,6 | 746 | 0 € | 85 |
| 6 trémies, arrondi aux 5 centimes | 20 % | 0 % | 1,0 | 251 | 1,28 € | 84 |
| | 40 % | 0 % | 2,4 | 491 | 2,35 € | 84 |
| | 60 % | 0 % | 3,7 | 754 | 3,66 € | 85 |

**Le choix tient.** De 20 % à 60 % d'espèces, chaque configuration capable de rendre la monnaie exacte ne refuse personne avec un passage par heure. Ce qui augmente avec la part d'espèces, c'est le travail : la sortie de pièces de 2 € est à peu près proportionnelle au nombre de clients espèces.

### 2. Quelle taille de trémies pour une journée sans recharge ?

Lecteur de billets + 8 trémies, personne ne touche à la caisse de la journée, fonds de 2 € et de 1 € augmentés ensemble.

| Fonds | Pièces de 2 € | Pièces de 1 € | Refusés | Fini par carte | Premier client à trouver une trémie vide | Jours avec une trémie vide (sur 10) |
| --- | --- | --- | --- | --- | --- | --- |
| standard | 200 | 200 | 16,3 % | 12,6 % | 71e | 10 |
| double | 400 | 400 | 0 % | 0 % | 191e | 9 |
| triple | 600 | 600 | 0 % | 0 % | 284e | 1 |
| quadruple | 800 | 800 | 0 % | 0 % | jamais | 0 |

**Doubler les fonds de 2 € et de 1 € supprime les refus** sur une journée de 300 clients sans recharge : quand une trémie plus petite se vide plus tard, d'autres pièces prennent le relais. Avec 800 de chaque, aucune trémie ne s'est vidée. Donc : choisir **des trémies de 2 € et de 1 € d'au moins 400 pièces**, idéalement 800, et la caisse peut tenir une journée seule.

### 3. Que coûtent les bourrages du rendu ?

Lecteur de billets + 8 trémies, le personnel débloque au passage suivant (tous les 25 clients). La probabilité de bourrage est par vente en espèces.

| Probabilité de bourrage | Bourrages par jour | Bons par jour | Valeur des bons par jour | Clients espèces tombés sur un rendu en panne | Refusés |
| --- | --- | --- | --- | --- | --- |
| jamais | 0 | 0 | 0 € | 0 | 0 % |
| 1 sur 500 | 0,1 | 0,1 | 0,03 € | 0,9 | 0,7 % |
| 1 sur 100 | 0,9 | 0,9 | 1,29 € | 3,7 | 3,1 % |
| 1 sur 20 | 4,7 | 4,7 | 9,76 € | 22,6 | 18,9 % |

Chaque bourrage devient exactement un bon : **aucun client ne repart lésé**, et la somme due reste faible. Le vrai coût est le temps jusqu'au déblocage : tant que le rendu est en panne, la caisse n'accepte que jusqu'au montant dû, et les clients qui n'ont que de gros billets sont refusés. La fiabilité des trémies compte donc plus que le coût des bons : il faut demander le taux de bourrage au fournisseur.

### 4. Combien de temps prend un client ?

Modèle de temps (secondes, chiffres approximatifs à remplacer par de vraies mesures) : 8 pour arriver, 3 par article, 12 pour un paiement par carte, 4 par billet, 1,8 par pièce, 4 par refus, 0,15 par pièce rendue plus 4 pour prendre la monnaie, 5 pour repartir.

| Client espèces | Client carte | Moyenne | Clients par heure au maximum pour une caisse |
| --- | --- | --- | --- |
| 42,3 s | 43,5 s | 43,0 s | 84 |

**Dans ce modèle, les espèces ne sont pas plus lentes que la carte** : la plupart des clients espèces insèrent un billet et prennent leur monnaie, ce qui va à peu près aussi vite qu'une carte avec code. De vraies personnes qui cherchent leurs pièces seront plus lentes : le modèle est l'endroit où mettre de vraies mesures dès qu'une caisse pourra être observée.

### Ce que les études ajoutent à la décision d'achat

* La configuration recommandée tient pour toute part réaliste d'espèces.
* Demander **des trémies de 2 € et de 1 € d'au moins 400 pièces** (800 si possible) pour qu'une caisse tienne une journée seule.
* Demander aux fournisseurs **le taux de bourrage des trémies** ; un bourrage coûte peu d'argent mais fait refuser des clients jusqu'au déblocage.
* Le débit de clients ne joue pas contre les espèces.

## Le relancer vous aussi

```powershell
.venv\Scripts\python -m cashlane.daysim --days 20 --refill-every 25 --out results\mon_essai.json
```

| Option | Par défaut | Signification |
| --- | --- | --- |
| `--days` | 20 | Jours par profil. |
| `--customers` | 300 | Clients par jour. |
| `--cash-share` | 0,40 (écrire `0.40`) | Part des clients qui commencent à payer en espèces. |
| `--refill-every` | 0 | Passage du personnel tous les N clients ; 0 signifie jamais. |
| `--jam-rate` | 0 | Probabilité qu'un rendu en espèces se bloque ; le personnel débloque au passage suivant. |
| `--profiles` | tous | Profils à lancer, par nom. |
| `--out` | aucun | Où écrire les résultats JSON complets. |

Une journée de 300 clients prend environ une seconde : une comparaison complète prend environ deux minutes.

Les études complémentaires :

```powershell
.venv\Scripts\python -m cashlane.studies --days 10 --out results\mes_etudes.json
```

## Limites du modèle

* Les clients, paniers et porte-monnaie sont inventés pour être plausibles ; de vraies données de caisse d'un magasin les remplaceraient.
* Les appareils ne tombent jamais en panne dans la comparaison principale ; les bourrages sont étudiés à part, à des taux choisis, pas mesurés.
* Le modèle de temps est une estimation tant que de vraies personnes n'ont pas été chronométrées.
* Une seule caisse et pas de file d'attente : la simulation mesure la machine, pas l'attente.
