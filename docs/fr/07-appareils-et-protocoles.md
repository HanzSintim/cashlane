# Appareils et protocoles

[English](../07-devices-and-protocols.md) · **Français**

CashLane parle à quatre sortes d'appareils. Pour chacun, cette page donne le protocole, ce que fait le pilote, comment il a été vérifié et ce qui reste à confirmer.

| Appareil | Exemple de catégorie | Protocole | Pilote | Émulateur |
| --- | --- | --- | --- | --- |
| Lecteur de billets | ITL NV9 (sans rendu) | SSP sur série USB, 9600 bauds | `drivers/ssp.py` | `emulators/nv9.py` |
| Monnayeur | monnayeur ccTalk | ccTalk, 9600 bauds 8N1 | `drivers/cctalk.py` | `emulators/cctalk_devices.py` |
| Trémies de rendu (une par pièce) | trémie de paiement ccTalk | ccTalk, même bus | `drivers/cctalk.py` | `emulators/cctalk_devices.py` |
| Imprimante de tickets | catégorie Epson TM-T20, 80 mm | ESC/POS | `printer.py` | `emulators/escpos.py` |
| Terminal de carte | terminal du prestataire de paiement | SDK du prestataire | simulé seulement | `devices/simulated.py` |

## Sources

Les détails des protocoles ont été vérifiés en décembre 2026 avec :

* le **guide d'implémentation SSP GA973 v2.2** d'ITL (trames, CRC avec un exemple complet, commandes, événements d'interrogation, séquestre, Hold, la règle des 5 secondes, 9600 bauds, règles de chiffrement), et la bibliothèque Rust `ssp` pour les codes d'événements ;
* la spécification générique ccTalk telle que codée dans la bibliothèque `cc_talk_core` (numéros d'en-tête, format des crédits mémorisés, codes d'erreur, état des trémies, code d'activation, blocage général), et Wikipédia (exemples de trames, 8N1, 9600 bauds) ;
* la référence des commandes Epson ESC/POS (telle qu'elle est largement mise en œuvre) pour l'imprimante.

Ce qui n'a pas pu être confirmé par ces sources est signalé dans le code et listé en fin de page.

## Liaisons

Un pilote ne fait que lire et écrire des octets à travers un `Link` (`cashlane/link.py`) :

* `PipeLink.pair()` : deux extrémités reliées en mémoire. Le pilote tient l'une, l'émulateur l'autre.
* `SerialLink("COM5")` : un vrai port série USB via `pyserial` (8 bits de données, sans parité, 1 bit d'arrêt).

Passer au matériel revient à remplacer l'extrémité de l'émulateur par un `SerialLink`. Rien ne change dans le pilote.

## SSP : le lecteur de billets

### Trames

```
7F  SEQ/ID  LEN  DONNÉES...  CRC_FAIBLE  CRC_FORT
```

* `7F` commence un paquet. Tout `7F` dans le reste est envoyé deux fois (bourrage d'octets).
* `SEQ/ID` : le bit 7 est l'indicateur de séquence, les bits 0 à 6 l'adresse de l'appareil (0 pour un lecteur de billets).
* `LEN` : nombre d'octets de données.
* CRC 16, polynôme 0x8005, valeur initiale 0xFFFF, calculé de SEQ/ID au dernier octet de données, octet faible en premier.
* L'exemple donné par le guide, une synchronisation vers l'adresse 0, donne `7F 80 01 11 65 82`. Les tests vérifient que CashLane produit exactement ces octets.

L'indicateur de séquence alterne à chaque nouvelle commande. Si l'appareil voit deux fois le même indicateur, il en déduit que l'ordinateur a manqué la réponse et **la renvoie sans agir une seconde fois**. La synchronisation (envoyée avec l'indicateur à 1) le remet à zéro : la commande suivante utilise 0.

### Commandes utilisées

| Commande | Code | Usage |
| --- | --- | --- |
| Sync | 0x11 | Première commande ; remet l'indicateur de séquence à zéro. |
| Host protocol version | 0x06 | Demande la version 7, sinon la 6. |
| Channel value data | 0x0E | Nombre de canaux et valeur de chacun. |
| Get serial number | 0x0C | Enregistré au démarrage. |
| Set inhibits | 0x02 + 2 octets | Bit à 1 = canal autorisé. L'octet faible couvre les canaux 1 à 8. |
| Enable / Disable | 0x0A / 0x09 | Ouvre ou ferme la fente. |
| Poll | 0x07 | Lit les événements ; **accepte** aussi un billet en séquestre. |
| Reject | 0x08 | Rend un billet en séquestre. |
| Hold | 0x18 | Garde un billet en séquestre 5 secondes de plus (géré par l'émulateur ; le pilote décide tout de suite et n'en a pas besoin). |

### Événements traités

| Événement | Code | Action du pilote |
| --- | --- | --- |
| Slave reset | 0xF1 | Refaire tout le démarrage (brève coupure). |
| Read, canal 0 | 0xEF 00 | Billet en cours de lecture ; rien pour l'instant. |
| Read, canal n | 0xEF n | Billet en séquestre : demander à la caisse ; accepter avec le Poll suivant ou envoyer Reject. |
| Credit | 0xEE n | Billet bien rentré : créditer la caisse. |
| Rejected | 0xEC | Prévenir la caisse, avec la raison si c'est elle qui l'a refusé. |
| Fraud attempt | 0xE6 n | Le noter ; dire au client que le billet a été rendu. |
| Safe jam / Unsafe jam | 0xEA / 0xE9 | Panne pour le personnel. Pas de crédit. |
| Stacker full | 0xE7 | Panne pour le personnel. |
| Disabled, Stacking, Stacked, Rejecting | 0xE8, 0xCC, 0xEB, 0xED | État seulement. |

### Le séquestre, étape par étape

D'après le guide : pendant la lecture d'un billet, l'appareil répond `Read 0` ; quand le billet est valable, il répond `Read n` une fois et attend. **La commande suivante décide** : Poll l'accepte, Reject le rend, Hold le garde. Sans commande pendant 5 secondes, l'appareil rend le billet et se bloque. Le pilote CashLane interroge toutes les 200 ms et décide dès qu'il voit `Read n`, avec la même règle d'acceptation que tout le reste.

### Chiffrement

Le guide d'ITL indique que le chiffrement (eSSP) est **obligatoire pour les appareils qui rendent de l'argent et facultatif pour ceux qui en reçoivent seulement**. Un simple lecteur de billets fonctionne donc sans chiffrement, ce que fait ce pilote. Un recycleur de billets (configuration `full_recycler`) demanderait eSSP : échange de clés et AES, pas encore écrits.

## ccTalk : monnayeur et trémies

### Trames

```
DEST  LEN  SRC  EN-TÊTE  DONNÉES...  SOMME
```

Tous les octets, somme de contrôle comprise, font 0 modulo 256. Exemple de la spécification : demander la catégorie d'équipement à l'adresse 2 donne `02 00 01 F5 08`. L'ordinateur est à l'adresse 1, le monnayeur à 2, les trémies à partir de 3 (la convention habituelle ; vérifiez l'étiquette de chaque appareil). Les réponses utilisent l'en-tête 0 ; l'en-tête 5 est un NAK.

ccTalk passe sur un seul fil de données partagé : **l'ordinateur entend ses propres octets** (écho). Le pilote ignore toute trame qui ne lui est pas adressée par l'appareil interrogé.

### Monnayeur

| Étape | En-tête |
| --- | --- |
| Lire quelle pièce occupe chacune des 16 positions (`EU200A` signifie 2,00 €) | 184 Request coin id |
| Autoriser ou refuser chaque pièce | 231 Modify inhibit status (masque de 2 octets, bit à 1 = autorisée) |
| Ouvrir ou fermer tout le monnayeur | 228 Modify master inhibit (bit 0 : 1 = accepte) |
| Lire les événements | 229 Read buffered credit or error codes |

La réponse contient un **compteur d'événements** puis les 5 derniers résultats, le plus récent en premier. Le résultat A est la position de la pièce pour un crédit, ou 0 pour une erreur, le résultat B donnant alors le code d'erreur. Le pilote interroge toutes les 100 ms et :

* calcule combien d'événements sont nouveaux grâce au compteur, **y compris le passage de 255 à 1** ;
* les traite du plus ancien au plus récent ;
* si plus de 5 sont arrivés entre deux interrogations, compte ceux qui sont perdus et le signale ;
* si le compteur revient à 0, comprend que l'appareil a redémarré et le reconfigure ;
* traduit les codes d'erreur en raisons pour le client : 1 (pièce refusée) et 25 (fausse pièce) donnent « non reconnue » ; 128 à 159 (type de pièce n bloqué) donnent « pas assez de monnaie » ou « n'accepte pas d'espèces ».

### Trémies

| Étape | En-tête |
| --- | --- |
| Vérifier quelle pièce contient la trémie | 171 Request hopper coin |
| Activer le rendu | 164 Enable hopper, donnée 165 |
| Rendre n pièces (jusqu'à 255 par commande) | 167 Dispense hopper coins |
| Suivre l'avancement | 166 Request hopper status : compteur, restant, rendu, non rendu |
| Arrêter une trémie bloquée | 172 Emergency stop |
| Capteur de niveau bas | 217 Request payout high/low status |

Pour chaque pièce de la monnaie prévue, le groupe de trémies active la trémie, demande les pièces, interroge l'état jusqu'à ce qu'il ne reste rien, et **indique ce qui a vraiment été rendu**. Si le nombre rendu ne bouge plus pendant 1,5 s, il arrête la trémie et lit les chiffres finaux. La trémie est ensuite désactivée, quoi qu'il arrive.

## ESC/POS : l'imprimante de tickets

Les tickets font 42 caractères de large (police A sur papier de 80 mm). Commandes utilisées : `ESC @` (réinitialisation), `ESC t 19` (page de codes 858, qui contient le signe euro et les accents), `ESC a` (alignement), `ESC E` (gras), `GS !` (taille), `GS ( k` (QR code : modèle 2, module de taille 6, correction M), `GS V` (avance et coupe partielle). Avant d'imprimer, `DLE EOT 4` demande l'état du papier ; les bits 5 et 6 signalent la fin du papier.

Le ticket indique le nom du magasin, la caisse, la date, le numéro de vente, les articles, le total, chaque paiement (bon, espèces avec les pièces insérées, carte avec sa référence), la monnaie, l'éventuel arrondi, et pour un bon un code en grand et un QR code. Il est imprimé dans la langue du client : français par défaut.

## Les émulateurs

Ils existent pour que les pilotes puissent être construits et testés avec de vrais octets avant l'arrivée du moindre appareil.

* **Lecteur de billets** (`nv9.py`) : canaux de 5 € à 100 €, démarrage désactivé avec tous les canaux bloqués, temps de lecture, séquestre avec la règle des 5 s, Hold, Reject, empilage puis crédit, renvoi sur indicateur de séquence répété, redémarrage, et une commande de bourrage sûr.
* **Bus ccTalk** (`cctalk_devices.py`) : un bus partagé avec écho, un monnayeur (positions, blocages, blocage général, mémoire de 5 événements et compteur, codes d'erreur) et des trémies (stock, vitesse de rendu, bourrage après n pièces, trémie vide, niveau bas, arrêt d'urgence).
* **Imprimante** (`escpos.py`) : décode les octets en lignes de texte, note le contenu des QR codes, répond à la demande d'état du papier et ne garde aucun ticket quand il n'y a plus de papier.

`emulated.py` les assemble en une machine complète et envoie chaque pièce acceptée dans sa trémie, comme le ferait le trieur. Le serveur tourne dessus avec `CASHLANE_DEVICES=emulated`.

## Passer au vrai matériel

1. Acheter la configuration choisie grâce à [la simulation](04-simulation.md).
2. Brancher chaque appareil sur un adaptateur série USB (le bus ccTalk demande une interface ccTalk : ligne de données à collecteur ouvert tirée à 5 V).
3. Dans `emulated.py` (ou une copie), remplacer `self.nv9.host_end` et `self.bus.host_end` par `SerialLink("COMx")` pour chaque port.
4. Mettre les adresses ccTalk de chaque appareil, et la liste des trémies selon les pièces réellement montées.
5. Rejouer à la main les scénarios des tests de pilotes sur les vrais appareils et comparer.

## Pas encore confirmé

Ces points sont écrits comme des réglages, pas comme des faits, jusqu'à vérification sur les vrais appareils :

* Les adresses ccTalk par défaut (1, 2, puis 3 et plus, par convention).
* Si un appareil répond à un en-tête inconnu par un NAK ou par le silence (l'émulateur répond NAK).
* Le **code de sécurité** que certaines trémies exigent avec Dispense hopper coins. Le pilote n'envoie que le nombre ; les trémies chiffrées demandent un échange supplémentaire.
* Les valeurs des canaux sont lues en euros entiers ; à vérifier avec les données de configuration de l'appareil.
* Le numéro de la page de codes CP858 sur le modèle exact d'imprimante.
* Le chiffrement eSSP, nécessaire seulement pour un recycleur de billets.
