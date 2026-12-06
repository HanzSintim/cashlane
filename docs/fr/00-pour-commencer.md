# Pour commencer : lancer et tout essayer

[English](../00-start-here.md) · **Français**

Ce guide vous emmène de zéro jusqu'à avoir essayé chaque partie de CashLane sur cet ordinateur. Les commandes sont pour **PowerShell** sous Windows.

## 1. Installation, une seule fois

Ouvrez PowerShell dans le dossier du projet :

```powershell
cd C:\Users\kyere\Documents\codes\cashlane
```

Créez l'environnement Python et installez ce dont CashLane a besoin (seulement la première fois) :

```powershell
python -m venv .venv
```

```powershell
.venv\Scripts\pip install -r requirements.txt
```

Vérifiez que tout fonctionne en lançant les tests (environ 15 secondes, tous doivent réussir) :

```powershell
.venv\Scripts\python -m pytest
```

## 2. Le lancer

Il y a deux façons de lancer CashLane. Les deux affichent les mêmes écrans.

### Option A : appareils simulés (le plus simple)

```powershell
.venv\Scripts\python -m cashlane.server
```

Ouvrez ensuite http://localhost:8400 dans votre navigateur. Laissez la fenêtre PowerShell ouverte : la fermer ou appuyer sur Ctrl+C arrête CashLane.

### Option B : vrais pilotes sur matériel émulé

C'est le mode qui prouve les pilotes : le pilote du lecteur de billets (SSP) et ceux du monnayeur et des trémies (ccTalk) échangent de vrais octets de protocole avec des émulateurs des appareils.

```powershell
$env:CASHLANE_DEVICES = "emulated"; .venv\Scripts\python -m cashlane.server
```

Même adresse, http://localhost:8400. Pour revenir à l'option A dans la même fenêtre, lancez d'abord `$env:CASHLANE_DEVICES = "simulated"`, ou ouvrez une nouvelle fenêtre PowerShell.

### Depuis l'application Claude

Cet espace de travail a deux entrées de lancement dans `codes\.claude\launch.json` : vous pouvez demander à Claude de « lancer cashlane » et il s'ouvre dans le navigateur intégré de l'application.

| Entrée | Mode | Adresse |
| --- | --- | --- |
| `cashlane` | simulé (option A) | http://localhost:8400 |
| `cashlane-emulated` | émulé (option B), avec un code PIN de test défini dans ce fichier | http://localhost:8401 |

### Le code PIN du personnel

À chaque démarrage, la première ligne du serveur indique quel code PIN du personnel est en vigueur. La toute première fois, il en crée un :

```
[cashlane] new staff PIN: 482913  (write it down; set CASHLANE_STAFF_PIN to choose your own)
```

Notez ce code. Aux démarrages suivants, la console affiche `staff PIN: unchanged`. Pour choisir votre propre code, à tout moment, démarrez le serveur ainsi ; il remplace le code enregistré :

```powershell
$env:CASHLANE_STAFF_PIN = "246810"; .venv\Scripts\python -m cashlane.server
```

La console affiche alors `staff PIN: the one you set in CASHLANE_STAFF_PIN`. Code oublié ? Faites de même avec un nouveau code.

## 3. Visite de l'écran client

Ouvrez http://localhost:8400.

**Barre du haut, de gauche à droite**

| Élément | Ce que c'est |
| --- | --- |
| CashLane, Caisse 1 | Nom et numéro de caisse. |
| Point | Plein (blanc) quand l'écran est relié à la caisse, vide quand il ne l'est pas. |
| `English` / `Français` | Change la langue du client. Chaque nouveau client commence en français. |
| Écran du personnel | Ouvre l'écran du personnel dans un nouvel onglet. |
| Simulateur matériel | Affiche ou masque le panneau sombre à droite. |

**Zone principale.** Elle change à chaque étape d'une vente : panier, paiement en espèces, paiement par carte, rendu de la monnaie, remerciement. Voir le [guide du client](01-guide-client.md).

**Panneau du simulateur matériel** (il remplace ce qu'un vrai client ferait avec ses mains, et ce qui peut tomber en panne) :

| Section | Effet |
| --- | --- |
| Insérer un billet | Cliquez sur un billet pour l'insérer dans le lecteur. Le billet de 200 € est là pour montrer qu'il est refusé. |
| Insérer une pièce | Cliquez sur une pièce pour la glisser dans la fente. |
| Fausse monnaie | Insère un faux billet de 20 €. |
| Pannes | **Bloquer le prochain rendu** : la prochaine fois que la monnaie est rendue, les pièces s'arrêtent en cours de route. |
| Terminal de carte | Choisit si la carte suivante est acceptée ou refusée. |
| Imprimante de tickets | Papier chargé ou vide. Le dernier ticket imprimé s'affiche dessous, exactement comme il serait imprimé. |
| Scanner | Boutons qui scannent un code-barres produit, comme si vous le scanniez. Vous pouvez aussi taper un code-barres dans la case de scan et appuyer sur Entrée. |

## 4. Visite de l'écran du personnel

Ouvrez http://localhost:8400/operator et entrez le code PIN.

| Élément | Ce que c'est |
| --- | --- |
| Barre du haut | Caisse, ce que fait le client en ce moment, point de connexion, langue (mémorisée sur cet appareil), déconnexion. |
| Cinq chiffres | Ventes du jour, espèces (monnaie déduite), carte, monnaie rendable, argent enfermé dans le coffre. |
| Monnayeurs de rendu | Une ligne par trémie : nombre, barre de niveau (hachurée quand c'est bas, contour noir quand c'est vide), **+10** et **Remplir**. Dessous : **Remettre le fonds standard**, **Vider le coffre**, **Marquer les pannes comme traitées**. |
| À traiter | Les alertes, erreurs en noir, avertissements en gris. |
| Coffre | Ce qui est enfermé dedans. |
| Activité | Tout ce que la caisse a fait, le plus récent en haut, avec la vérification du journal des ventes en haut. |

Chaque alerte et ce qu'il faut faire est dans le [guide du personnel](02-guide-personnel.md).

## La démonstration 3D

Ouvrez http://localhost:8400/demo (ou le bouton **Démo 3D** en haut de l'écran client). Elle montre une caisse automatique en 3D reliée à la vraie caisse : tout ce que vous y faites est une vraie vente, et tout ce que fait la caisse est montré sur la machine et expliqué dans le panneau de côté.

| Élément | Effet |
| --- | --- |
| La machine | Écran (la vente en direct), vitre du scanner, terminal de carte, fente à ticket, fente à billets, fente à pièces et gobelet de monnaie. Faites glisser pour tourner autour, molette pour zoomer. **Vue 3/4**, **Face**, **Côté** déplacent la caméra. |
| Voir l'intérieur | Rend le carter transparent : un tube par trémie de rendu, dont la hauteur suit le vrai nombre de pièces (hachuré quand c'est bas, épais contour en cas de bourrage), le lecteur de billets, le monnayeur et le coffre avec sa valeur. |
| Visite guidée | Joue chaque fonction toute seule, en 12 étapes, avec l'explication de ce qui se passe à l'intérieur à chaque fois : scan, règle d'acceptation, une pièce et un billet qui entrent, monnaie, ticket et journal scellé, bourrage transformé en bon, refus pendant que le rendu est en panne, déblocage par le personnel, bon utilisé, espèces puis carte, carte refusée. **Pause**, **Étape suivante**, **Arrêter**, et vitesse 1×, 1,5× ou 2×. |
| Panier | Boutons de produits : l'article passe sur le scanner et s'ajoute. **Payer en espèces**, **Payer par carte**, **Annuler**, **Client suivant**. |
| Porte-monnaie | Cliquez sur un billet ou une pièce : il vole jusqu'à sa fente. Ce qui est accepté disparaît dedans ; ce qui est refusé ressort, avec la raison à l'écran. |
| Pannes et cas particuliers | Faux billet de 20 €, utiliser le dernier bon, bloquer le prochain rendu, refuser la carte suivante, plus de papier, et déblocage par le personnel. |
| Dans la machine | Le journal d'activité en direct, dans la langue de la page. |
| Le ticket | Sort de la fente après chaque vente. Cliquez dessus pour le lire en grand, avec le QR code du bon, et **Imprimer sur cet ordinateur**. |

La page a son propre bouton français et anglais, et le ticket imprimé suit la même langue.

## 5. Choses à essayer

Mettez l'écran client et l'écran du personnel côte à côte. Chaque étape marche avec les deux options de lancement.

### Une vente normale en espèces

1. Cliquez sur deux ou trois produits dans la section **Scanner** du simulateur, ou sur un bouton boulangerie.
2. **Payer en espèces**.
3. Cliquez sur un billet de **20 €**. Il est lu, puis la monnaie sort, dessinée avec les vraies pièces.
4. Regardez le ticket imprimé dans le panneau du simulateur, et l'écran du personnel : la vente, le billet de 20 € rangé dans le coffre (ou un recycleur), les pièces qui quittent les trémies.

### Voir la machine refuser l'argent qu'elle ne peut pas rendre

1. Scannez un article bon marché (une banane).
2. Payez en espèces. Regardez **La caisse accepte en ce moment** : tout est affiché.
3. Dans le simulateur, cliquez sur **Bloquer le prochain rendu**, puis insérez une pièce de **2 €**. Le rendu se bloque, une partie sort, et vous recevez un **bon**.
4. Commencez une nouvelle course avec n'importe quel article et payez en espèces : les billets plus grands que le montant dû sont maintenant **grisés**, et en insérer un le fait rendre avec la raison. La caisse n'accepte pas d'argent qu'elle ne pourrait pas rendre tant que le rendu est en panne.
5. Sur l'écran du personnel, appuyez sur **Marquer les pannes comme traitées**. De retour sur l'écran de paiement, les billets sont de nouveau acceptés.

### Utiliser le bon

Sur l'écran de remerciement, notez le code du bon (`CL-...`). À la course suivante, tapez ce code dans la case de scan et appuyez sur Entrée. Il est déduit du total. Essayez une deuxième fois : il est refusé.

### Espèces puis carte

Scannez des articles pour plus de 5 €, payez en espèces, insérez une pièce de 2 €, puis **Payer le reste par carte**. Le ticket montre les deux.

### Une carte refusée

Dans le simulateur, choisissez **Carte suivante : refusée**, puis payez par carte. Vous revenez avec un message et rien n'est débité. Remettez sur acceptée.

### Faux billets et billets refusés

Sur l'écran de paiement, cliquez sur **Insérer un faux billet de 20 €** et sur le billet de **200 €**. Les deux sont rendus, avec des raisons différentes.

### Annuler et rembourser

Payez en espèces, insérez quelques pièces, puis **Annuler et rembourser**. Votre argent ressort et un ticket d'annulation s'imprime.

### Plus de papier

Choisissez **Papier : vide** et terminez une vente. L'écran du personnel affiche l'alerte imprimante. Bloquez un rendu pendant qu'il n'y a plus de papier : l'écran client vous demande de noter le code du bon.

### Imprimer un vrai ticket

Après une vente, cliquez sur **Imprimer ce ticket sur cet ordinateur** sous le ticket dans le panneau du simulateur (ou cliquez sur le ticket dans la démo 3D). Il s'imprime à la largeur d'un ticket sur l'imprimante de votre ordinateur, ou choisissez « Enregistrer au format PDF ». Le QR code d'un bon est réel : un téléphone qui le scanne lit le code du bon.

### La langue

Passez en anglais pendant une vente : l'écran, les messages et le ticket imprimé suivent. Le client suivant revient en français.

### Une coupure de courant pendant le paiement

1. Commencez un paiement en espèces et insérez une ou deux pièces.
2. Dans la fenêtre PowerShell, appuyez sur **Ctrl+C** (la coupure).
3. Relancez le serveur avec la même commande et rechargez la page. La vente est toujours là avec votre argent ; terminez la vente.

### Tâches du personnel

* Appuyez sur **+10** et **Remplir** sur une trémie ; **Remettre le fonds standard**.
* **Vider le coffre** et confirmer.
* Fermez la session, puis tapez cinq fois un mauvais code : la connexion se bloque une minute.

### Vérifier que le journal des ventes ne peut pas être modifié en silence

1. Arrêtez le serveur et copiez le journal : `Copy-Item data\transactions.jsonl $env:TEMP\copie.jsonl`
2. Ouvrez la copie dans le Bloc-notes et changez n'importe quel montant sur la première ligne. Enregistrez.
3. Vérifiez cette copie : `.venv\Scripts\python -m cashlane.audit $env:TEMP\copie.jsonl`. Le programme indique la ligne et « record changed after it was written ».

Ne modifiez jamais le vrai `data\transactions.jsonl` : la caisse le signalerait comme falsifié à chaque démarrage.

### Lancer les études matérielles

```powershell
.venv\Scripts\python -m cashlane.daysim --days 20 --refill-every 25 --out results\mon_essai.json
```

```powershell
.venv\Scripts\python -m cashlane.studies --days 10 --out results\mes_etudes.json
```

La première compare les configurations matérielles sur des journées entières ; la seconde ajoute la part d'espèces, la taille du fonds, les pannes de rendu et le temps par client. Résultats et interprétation : [la simulation](04-simulation.md).

## 6. Arrêter et remettre à zéro

* Arrêter : **Ctrl+C** dans la fenêtre PowerShell.
* Repartir d'une machine vide et fraîchement remplie : arrêtez le serveur, puis

```powershell
Remove-Item data\inventory.json, data\transactions.jsonl, data\vouchers.json, data\session.json -ErrorAction SilentlyContinue
```

Pour choisir un nouveau code PIN, démarrez avec `CASHLANE_STAFF_PIN` défini (voir plus haut).

## 7. Réglages

Définissez ces réglages dans la même fenêtre PowerShell avant de démarrer, sous la forme `$env:NOM = "valeur"` :

| Réglage | Exemple | Effet |
| --- | --- | --- |
| `CASHLANE_DEVICES` | `emulated` | Vrais pilotes sur matériel émulé (option B). |
| `CASHLANE_PROFILE` | `nv9_6_hoppers_roundup` | Configuration matérielle à utiliser. Les noms sont dans [gestion des espèces](05-gestion-especes.md#profils-matériels). |
| `CASHLANE_STAFF_PIN` | `246810` | Code PIN du personnel ; remplace le code enregistré au démarrage. |
| `CASHLANE_DATA` | `C:\cashlane-data` | Ranger les données de la machine ailleurs (copiez d'abord `catalog.json`). |
| `PORT` | `8500` | Utiliser un autre port. |
| `CASHLANE_SIMULATOR` | `off` | Retire les points d'accès du simulateur et la démo 3D. À utiliser pour une caisse dans un vrai magasin. |
