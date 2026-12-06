# Installer et lancer

[English](../03-install-and-run.md) · **Français**

## Prérequis

* Python 3.12 (testé avec 3.12.10 sous Windows 11).
* Un navigateur récent pour les écrans.
* Plus tard, pour le vrai matériel : des adaptateurs série USB pour les appareils (voir [appareils et protocoles](07-appareils-et-protocoles.md)).

Paquets Python, figés dans `requirements.txt` : `fastapi` et `uvicorn` (serveur web), `pytest` et `httpx` (tests), `pyserial` (vrais ports série ; le simulateur et les émulateurs n'en ont pas besoin), `qrcode` (QR codes des bons pour les tickets imprimés sur l'ordinateur).

## Installer

```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
```

Sous Linux ou macOS, utilisez `.venv/bin/pip` et `.venv/bin/python`.

## Lancer

```powershell
.venv\Scripts\python -m cashlane.server
```

| Adresse | Écran |
| --- | --- |
| http://localhost:8400/ | Écran client, avec le panneau du simulateur matériel |
| http://localhost:8400/operator | Écran du personnel |
| http://localhost:8400/demo | Démonstration 3D, qui pilote la vraie caisse |

Le serveur n'écoute que sur 127.0.0.1. Ctrl+C l'arrête.

## Modes de fonctionnement

CashLane fait tourner la même caisse sur deux sortes d'appareils. Le choix se fait avec `CASHLANE_DEVICES`.

| Mode | Réglage | Ce qui tourne derrière l'écran |
| --- | --- | --- |
| Simulé (par défaut) | `CASHLANE_DEVICES=simulated` | Des remplaçants Python simples pour les lecteurs, le rendu et le terminal de carte. Rapide, idéal pour essayer les écrans. Tous les profils matériels. |
| Émulé | `CASHLANE_DEVICES=emulated` | Les **vrais pilotes** (SSP pour les billets, ccTalk pour les pièces et les trémies) qui échangent de vrais octets de protocole avec des **émulateurs** des appareils. C'est ce mode qui prouve les pilotes. Seulement les profils sans recyclage de billets (un lecteur de la classe NV9 ne rend pas de billets) ; par défaut `nv9_8_hoppers`. |

L'imprimante de tickets est pour l'instant toujours l'émulateur ESC/POS, et le terminal de carte est toujours simulé.

## Réglages

Tous les réglages sont des variables d'environnement lues au démarrage.

| Variable | Par défaut | Signification |
| --- | --- | --- |
| `CASHLANE_DEVICES` | `simulated` | `simulated` ou `emulated` (voir plus haut). |
| `CASHLANE_PROFILE` | `full_recycler` (simulé), `nv9_8_hoppers` (émulé) | Configuration matérielle : quels billets et pièces peuvent être rendus. Les noms sont dans [gestion des espèces](05-gestion-especes.md#profils-matériels). |
| `CASHLANE_DATA` | `data/` du dépôt | Dossier du catalogue et de tous les fichiers créés pendant le fonctionnement. |
| `CASHLANE_STAFF_PIN` | aucun | Code PIN du personnel, 4 à 8 chiffres. Défini, il remplace le code enregistré au démarrage. |
| `PORT` | `8400` | Port du serveur web. |
| `CASHLANE_SIMULATOR` | `on` | `off` retire `/api/sim/*` et `/demo`. Ils sont ouverts à toute personne qui atteint le serveur : désactivez ces points d'accès sur une caisse dans un vrai magasin. |

Exemple, matériel émulé avec une configuration à 6 trémies et arrondi, sur le port 8401 :

```powershell
$env:CASHLANE_DEVICES = "emulated"; $env:CASHLANE_PROFILE = "nv9_6_hoppers_roundup"; $env:PORT = "8401"
.venv\Scripts\python -m cashlane.server
```

(Ce sont des commandes PowerShell. Dans l'ancienne invite de commandes, la même chose s'écrit `set CASHLANE_DEVICES=emulated` et ainsi de suite.)

## Fichiers de données

Tout ce dont la caisse se souvient se trouve dans le dossier de données. Seul `catalog.json` est suivi par git ; les autres sont créés pendant le fonctionnement et ignorés.

| Fichier | Écrit | Contenu |
| --- | --- | --- |
| `catalog.json` | à la main | Produits : `barcode` (ou `code` et un groupe `lookup` pour les articles sans code-barres), `name`, `name_fr`, `price` en centimes. |
| `inventory.json` | à chaque entrée ou sortie de pièce | Nom du profil, pièces par recycleur, pièces dans le coffre. Si le profil change, le stock repart du fonds du nouveau profil. |
| `transactions.jsonl` | à la fin de chaque vente | Un enregistrement JSON scellé par vente terminée et par paiement en espèces annulé (voir [sécurité et traçabilité](08-securite.md)). Vider un panier avant de payer n'écrit rien. |
| `vouchers.json` | quand un bon est émis ou utilisé | Chaque bon : code, valeur, raison, heure, utilisé ou non. |
| `session.json` | à chaque changement de la vente en cours | La vente en cours, pour la reprise après coupure. |
| `staff.json` | quand un code est créé ou défini | Sel et empreinte du code PIN du personnel. |

### Repartir de zéro

Arrêtez le serveur et supprimez `inventory.json`, `transactions.jsonl`, `vouchers.json` et `session.json`. Supprimez aussi `staff.json` pour choisir un nouveau code PIN. Ne supprimez jamais `transactions.jsonl` sur une caisse qui a fait de vraies ventes.

## Produits

Modifiez `data/catalog.json` et redémarrez. Un article avec code-barres :

```json
{"barcode": "2000000000015", "name": "Whole milk 1 L", "name_fr": "Lait entier 1 L", "price": 119}
```

Un article sans code-barres, affiché sur un bouton dans un groupe :

```json
{"lookup": "Bakery", "lookup_fr": "Boulangerie", "code": "B01", "name": "Baguette", "name_fr": "Baguette", "price": 110}
```

Les prix sont en centimes entiers. Les codes-barres de démonstration commencent par `2`, une plage réservée à l'usage interne des magasins, pour ne jamais entrer en conflit avec de vrais produits.

## Autres outils

| Commande | Effet |
| --- | --- |
| `.venv\Scripts\python -m pytest` | Lance les 82 tests (environ 15 secondes). |
| `.venv\Scripts\python -m cashlane.studies --days 10 --out results\mes_etudes.json` | Études : part d'espèces, taille du fonds, pannes de rendu et temps par client (environ 3 minutes). |
| `.venv\Scripts\python -m cashlane.daysim --days 20 --refill-every 25 --out results\mon_essai.json` | Simulation de journées entières pour chaque profil. Options : `--customers`, `--cash-share`, `--jam-rate`, `--profiles`. Voir [la simulation](04-simulation.md). |
| `.venv\Scripts\python -m cashlane.audit data\transactions.jsonl` | Vérifie le journal des ventes scellé. Code de sortie 0 s'il est intact, 1 sinon. |
