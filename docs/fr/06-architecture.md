# Architecture

[English](../06-architecture.md) · **Français**

## Couches

```
  Écrans du navigateur     static/kiosk.*, static/operator.*
        |  HTTP + WebSocket
  Serveur web              cashlane/server.py
        |
  Caisse                   cashlane/lane.py   (+ change.py, inventory.py, profiles.py,
        |                                         audit.py, i18n.py, printer.py)
        |  interfaces des appareils (devices/base.py)
  +-----+--------------------+---------------------+
  Simulateurs                Vrais pilotes          Pilote d'imprimante
  devices/simulated.py       drivers/ssp.py         printer.py
                             drivers/cctalk.py
                                  |  octets sur un Link (link.py)
                             Émulateurs  ou plus tard  ports série USB
                             emulators/*.py            vers les vrais appareils
```

La caisse ne sait jamais ce qu'il y a derrière les interfaces. Remplacer les simulateurs par les pilotes, puis les émulateurs par les vrais appareils, ne change rien dans les couches supérieures.

## Modules

| Module | Rôle |
| --- | --- |
| `money.py` | Valeurs, mise en forme (anglaise et française), `is_note`, valeur d'un ensemble de pièces. |
| `change.py` | Calcul exact de la monnaie avec un stock limité ([détails](05-gestion-especes.md#calcul-de-la-monnaie)). |
| `inventory.py` | Recycleurs et coffre : dépôt, retrait, remise, recharge, alertes, enregistrement. |
| `profiles.py` | Configurations matérielles et politique d'arrondi. |
| `lane.py` | La caisse : vente, machine à états, règle d'acceptation, paiement, monnaie, bons, actions du personnel, journal et reprise, état envoyé aux écrans. |
| `devices/base.py` | Interfaces : `CashAcceptor`, `CashDispenser`, `CardTerminal`. |
| `devices/simulated.py` | Remplaçants rapides des trois, avec des temps réalistes et des commandes de panne. |
| `devices/combined.py` | Réunit un lecteur de billets et un monnayeur en un seul `CashAcceptor`. |
| `link.py` | Liaisons d'octets : `PipeLink` (paire en mémoire) et `SerialLink` (série USB). |
| `protocols/ssp.py`, `protocols/cctalk.py` | Trames, sommes de contrôle, constantes. |
| `drivers/ssp.py` | Pilote du lecteur de billets. |
| `drivers/cctalk.py` | Pilote du monnayeur et pilote du groupe de trémies. |
| `emulators/nv9.py`, `emulators/cctalk_devices.py`, `emulators/escpos.py` | Émulateurs d'appareils octet par octet. |
| `emulated.py` | Construit une machine complète à partir des émulateurs et des vrais pilotes. |
| `printer.py` | Construction des tickets ESC/POS (français et anglais) et pilote d'imprimante. |
| `staff.py` | Code PIN et jetons du personnel. |
| `audit.py` | Journal des ventes scellé : sceller et vérifier. |
| `i18n.py` | Français des messages client, des alertes et des lignes d'activité. |
| `daysim.py` | Simulation de journées entières, avec pannes de rendu et modèle de temps. |
| `studies.py` | Études construites dessus : part d'espèces, taille du fonds, pannes, temps par client. |
| `server.py` | Routes HTTP, WebSocket, modes de fonctionnement, démarrage. |

## La machine à états d'une vente

```
            scan, quantité, bons
   +-----------------------------+
   |                             v
 scanning --espèces--> cash --couvert--> dispensing --> done --nouveau--> scanning
   |   ^                 | ^ |                ^           ^
   |   +--retour (vide)--+ | +--annuler-------+           |
   |                       |   (remboursement)            |
   +--carte--> card -------+--acceptée--------------------+
                 |  refusée : retour au panier ou aux espèces
```

| État | Écran | Ce qui peut arriver |
| --- | --- | --- |
| `scanning` | panier | scanner, changer une quantité, appliquer un bon, vider le panier, payer en espèces, payer par carte, terminer (bon qui couvre tout) |
| `cash` | paiement en espèces | insérer de l'argent, payer le reste par carte, retour (rien inséré), annuler et rembourser |
| `card` | suivre le terminal | acceptée : terminé ; refusée : retour d'où l'on venait |
| `dispensing` | rendu en cours | le rendu se fait, puis terminé |
| `done` | merci, ticket | nouvelle vente (bouton ou minuterie de 20 s ou 45 s) |

Toute action interdite dans l'état en cours lève `LaneError`, que le serveur transforme en HTTP 409 avec un texte en anglais et en français.

## Une vente en espèces, étape par étape

1. **Scan.** `/api/scan` appelle `Lane.scan`, qui ajoute l'article. `broadcast` enregistre la vente dans le journal de reprise et envoie l'état à chaque écran.
2. **Payer en espèces.** `Lane.pay_cash` passe à l'état `cash`, calcule les pièces acceptables, les écrit dans les lecteurs sous forme de blocages, et les active.
3. **Une pièce tombe.** Le monnayeur note un crédit dans sa mémoire d'événements. La boucle d'interrogation du pilote ccTalk le lit et appelle `on_credit` ; la caisse range la pièce, met à jour les totaux, recalcule les pièces acceptables et réécrit les blocages.
4. **Un billet entre.** Le lecteur le lit et le garde en séquestre. L'interrogation du pilote SSP le voit et pose la question `can_accept` à la caisse ; oui : l'interrogation suivante l'accepte, il est empilé puis crédité ; non : le pilote envoie Reject et le client récupère son billet avec la raison.
5. **Couvert.** `_finish` désactive les lecteurs, prépare la monnaie, la retire des comptes, demande au groupe de trémies de la rendre, remet ce qui n'est pas sorti, émet un bon si besoin, marque les bons utilisés, écrit l'enregistrement de vente scellé, note l'événement et imprime le ticket.

## Concurrence

Le serveur tourne sur une seule boucle d'événements asyncio.

* `Lane._lock` sérialise chaque changement d'une vente : les rappels des appareils, les boutons et les actions du personnel ne peuvent jamais s'entremêler en cours de route.
* Chaque pilote a son propre verrou pour qu'une seule requête à la fois passe sur son bus, et une tâche d'interrogation par lecteur.
* Un paiement par carte relâche le verrou de la caisse pendant que le terminal travaille, puis le reprend pour le résultat : les écrans restent vivants.

## Mises à jour en direct

Chaque changement se termine par `broadcast()` : il enregistre la vente dans `session.json`, puis, si un écran est connecté, construit un **état** complet (vente, pièces acceptables, message, stock, alertes, événements, état des appareils, totaux du jour, état du journal). Les flux du personnel reçoivent tout ; les flux client reçoivent une **vue client** réduite à la vente en cours. Les deux écrans se redessinent simplement à partir du dernier message.

## Les écrans

HTML, CSS et modules JavaScript simples, sans étape de construction, servis par le même serveur avec `Cache-Control: no-cache` pour qu'une caisse ouverte pendant des jours reçoive les mises à jour.

* `common.js` : appels à l'API (avec le jeton du personnel), WebSocket avec reconnexion automatique, dessin de l'argent.
* `i18n.js` : chaque texte de l'écran client et du simulateur, en français et en anglais.
* `kiosk.js` : construit chaque écran une fois par état, puis ne met à jour que ce qui change (la case de scan garde ainsi le curseur), plus le panneau du simulateur.
* `operator.js` : l'écran du personnel, sa connexion et ses textes en deux langues.
* `app.css` : blanc, noir et gris partout ; les billets et les pièces sont la seule couleur. Les barres de défilement sont masquées ; les zones défilent quand même.
