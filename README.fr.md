# CashLane

[English](README.md) · **Français**

[![tests](https://github.com/cLLeB/cashlane/actions/workflows/tests.yml/badge.svg)](https://github.com/cLLeB/cashlane/actions/workflows/tests.yml)

Une caisse automatique qui accepte les espèces en plus de la carte.

La plupart des caisses automatiques des supermarchés n'acceptent que la carte. Pour payer en billets et en pièces, il faut faire la queue à une caisse tenue par un employé. CashLane intègre la gestion des espèces directement dans la caisse automatique, avec trois règles que les machines actuelles n'ont pas :

1. **Elle n'accepte que l'argent sur lequel elle peut rendre la monnaie.** Avant chaque insertion, elle calcule, à partir de ce qu'elle contient réellement, quels billets et quelles pièces elle peut encore accepter. L'écran affiche cette liste et les lecteurs refusent le reste : personne n'insère un billet de 50 € que la machine devrait rendre.
2. **Espèces et carte se combinent.** Mettez les pièces que vous avez et payez le reste par carte.
3. **Une panne ne bloque jamais le client.** Si un bourrage ou une trémie vide empêche le rendu, la partie non rendue est imprimée sous forme de bon avec un QR code, accepté à n'importe quelle caisse.

Ce dépôt est la **preuve de concept logicielle**. Tout le logiciel fonctionne aujourd'hui, avec des appareils simulés et avec des émulateurs octet par octet des vrais appareils, pour que le matériel puisse être choisi et acheté sur des preuves.

## Aperçu

| | |
| --- | --- |
| ![La démonstration 3D : une caisse automatique qui pilote la vraie caisse](docs/img/demo-3d.jpg) | ![Vue intérieure : les trémies de rendu se remplissent et se vident en direct](docs/img/demo-inside.jpg) |
| **Démonstration 3D** (`/demo`) : la machine pilotée par la vraie caisse, avec visite guidée | **Vue intérieure** : chaque trémie suit le vrai nombre de pièces |
| ![Écran client pendant un paiement en espèces](docs/img/customer-screen.jpg) | ![Ticket avec un bon de monnaie et son QR code](docs/img/voucher-receipt.jpg) |
| **Écran client** : ce que la machine accepte en ce moment, en couleur ; le reste grisé | **Après un bourrage** : la monnaie manquante devient un bon avec un vrai QR code |
| ![Écran du personnel](docs/img/staff-screen.jpg) | |
| **Écran du personnel** (code PIN) : niveaux de monnaie, coffre, alertes, journal scellé, activité | |

## État

| Partie | État |
| --- | --- |
| Logique de caisse (panier, espèces, carte, monnaie, bons, remboursements) | Terminé, testé |
| Calcul de la monnaie avec un stock limité | Terminé, exact, rapide |
| Écran client et écran du personnel, en français par défaut avec l'anglais | Terminé |
| Pilotes pour un lecteur de billets (SSP) et un monnayeur avec trémies (ccTalk) | Terminé, testé avec des émulateurs ; pas encore avec de vrais appareils |
| Imprimante de tickets (ESC/POS) avec QR code sur les bons, dans la langue du client | Terminé, testé avec un émulateur |
| Code PIN du personnel (actions et données en direct), journal des ventes scellé, reprise après coupure de courant | Terminé, testé |
| Simulation de journées entières et études (part d'espèces, taille du fonds, pannes, temps par client) | Terminé, résultats dans `results/` |
| Démonstration 3D avec visite guidée, et tickets imprimés sur l'ordinateur avec de vrais QR codes | Terminé, à l'adresse `/demo` |
| Terminal de carte | Simulé seulement ; il faut le SDK du prestataire de paiement |
| Électronique (LTspice, KiCad) | En pause volontairement jusqu'à la revue du logiciel |

82 tests automatiques, tous réussis.

## L'essayer en deux minutes

Il faut Python 3.12 sous Windows (voici les commandes ; sous Linux et macOS, utilisez `.venv/bin/python`).

```
git clone https://github.com/cLLeB/cashlane.git
cd cashlane
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python -m cashlane.server
```

Ouvrez http://localhost:8400 pour l'écran client. Le panneau sombre à droite est le **simulateur matériel** : cliquez sur des billets et des pièces pour les « insérer », bloquez le rendu, videz le papier de l'imprimante, faites refuser la carte suivante.

Ouvrez http://localhost:8400/demo pour la **démonstration 3D** : une caisse automatique en 3D qui pilote la vraie caisse, avec une visite guidée de chaque fonction.

Ouvrez http://localhost:8400/operator pour l'écran du personnel. La console indique quel code PIN du personnel est en vigueur : un nouveau code s'affiche la première fois, ou choisissez le vôtre à tout moment avec `CASHLANE_STAFF_PIN`.

Pour faire tourner les mêmes écrans sur les vrais pilotes reliés à du matériel émulé :

```powershell
$env:CASHLANE_DEVICES = "emulated"; .venv\Scripts\python -m cashlane.server
```

Lancez les tests avec `.venv\Scripts\python -m pytest`.

**Nouveau ? Lisez [Pour commencer](docs/fr/00-pour-commencer.md)** : le lancement sur cet ordinateur, la visite de chaque partie des deux écrans et une liste de choses à essayer (un bourrage transformé en bon, une coupure pendant un paiement, un journal falsifié, et plus).

## Documentation

À lire dans cet ordre, de l'utilisation au fonctionnement interne.

| Document | Pour |
| --- | --- |
| [Pour commencer](docs/fr/00-pour-commencer.md) | Lancer, visiter chaque partie, essayer chaque fonction |
| [Guide du client](docs/fr/01-guide-client.md) | Comment un client utilise la caisse, écran par écran |
| [Guide du personnel](docs/fr/02-guide-personnel.md) | Connexion, recharge de la monnaie, vidage du coffre, chaque alerte |
| [Installer et lancer](docs/fr/03-installer-et-lancer.md) | Installation, modes, réglages, fichiers de données, remise à zéro |
| [Choix du matériel : la simulation](docs/fr/04-simulation.md) | Ce que la simulation dit du matériel à acheter |
| [Gestion des espèces](docs/fr/05-gestion-especes.md) | La règle d'acceptation, le calcul de la monnaie, le stock, les profils, l'arrondi, les bons |
| [Architecture](docs/fr/06-architecture.md) | Chaque module, le parcours d'une vente, la machine à états |
| [Appareils et protocoles](docs/fr/07-appareils-et-protocoles.md) | SSP, ccTalk, ESC/POS, émulateurs, et le passage au vrai matériel |
| [Sécurité et traçabilité](docs/fr/08-securite.md) | Code PIN, journal des ventes scellé, reprise après coupure |
| [API HTTP et WebSocket](docs/fr/09-api.md) | Chaque point d'accès et le message d'état en direct |
| [Tests](docs/fr/10-tests.md) | Ce que prouve chaque fichier de tests |
| [Limites et suite](docs/fr/11-limites-et-suite.md) | Ce qui n'est pas fait, pas confirmé, et la suite |

## Plan du dépôt

```
cashlane/            paquet Python (serveur, logique de caisse, pilotes)
  lane.py            la caisse : panier, paiement, monnaie, bons, reprise
  change.py          calcul exact de la monnaie avec un stock limité
  inventory.py       recycleurs (monnaie) et coffre fermé
  profiles.py        configurations matérielles et politique d'arrondi
  devices/           interfaces des appareils, simulateurs, accepteur combiné
  protocols/         trames et constantes SSP et ccTalk
  drivers/           vrais pilotes : lecteur de billets SSP, pièces et trémies ccTalk
  emulators/         émulateurs octet par octet de ces appareils et de l'imprimante
  emulated.py        une machine complète faite d'émulateurs et de vrais pilotes
  printer.py         tickets ESC/POS
  staff.py           code PIN du personnel
  audit.py           journal des ventes scellé
  i18n.py            versions françaises des messages client et personnel
  daysim.py          simulation de journées entières
  studies.py         études : part d'espèces, taille du fonds, pannes, temps
  server.py          serveur HTTP et WebSocket
static/              écrans client, personnel et démo 3D (HTML, CSS, JavaScript)
data/catalog.json    produits de démonstration (le seul fichier de données suivi)
results/             résultats des simulations
tests/               82 tests
docs/                documentation en anglais ; docs/fr/ en français
```
