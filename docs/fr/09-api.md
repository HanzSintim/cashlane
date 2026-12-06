# API HTTP et WebSocket

[English](../09-api.md) · **Français**

Les écrans n'utilisent que ces points d'accès. Requêtes et réponses sont en JSON. Les montants sont en centimes.

Les erreurs de la caisse reviennent en HTTP **409** avec `{"detail": {"en": "...", "fr": "..."}}`. Les points d'accès du personnel sans jeton valable répondent **401**, avec un détail dans les deux langues aussi.

## Pages

| Méthode | Chemin | Renvoie |
| --- | --- | --- |
| GET | `/` | Écran client |
| GET | `/operator` | Écran du personnel |
| GET | `/demo` | Démonstration 3D |
| GET | `/static/...` | Scripts, styles |

## Client

Toutes renvoient la nouvelle vue client, sauf indication contraire.

| Méthode | Chemin | Corps | Effet |
| --- | --- | --- | --- |
| GET | `/api/state` | | Vue client actuelle (voir plus bas). |
| POST | `/api/lang` | `{"lang": "en"}` | Langue du client (`fr` ou `en`), utilisée pour le ticket. |
| GET | `/api/catalog` | | La liste des produits. |
| POST | `/api/scan` | `{"code": "2000000000015"}` | Ajoute un article, ou applique un code de bon qui commence par `CL-`. |
| POST | `/api/qty` | `{"code": "...", "qty": 2}` | Fixe une quantité (0 retire l'article). |
| POST | `/api/pay/cash` | | Ouvre l'écran de paiement en espèces. |
| POST | `/api/pay/card` | | Lance un paiement par carte pour ce qui reste. Répond aussitôt ; le résultat arrive sur le WebSocket. |
| POST | `/api/pay/finish` | | Termine un panier entièrement payé par bons. |
| POST | `/api/back` | | Quitte l'écran de paiement (seulement avant toute insertion). |
| POST | `/api/cancel` | | Vide le panier, ou annule un paiement en espèces et rembourse. |
| POST | `/api/new` | | Passe au client suivant après une vente terminée. |

## Simulateur matériel

Seulement pour le panneau du simulateur.

| Méthode | Chemin | Corps | Effet |
| --- | --- | --- | --- |
| POST | `/api/sim/insert` | `{"denom": 2000, "fake": false}` | Un client insère un billet ou une pièce. |
| POST | `/api/sim/jam` | `{"on": true}` | Bloque le prochain rendu. |
| POST | `/api/sim/card` | `{"on": false}` | La carte suivante est refusée (`true` l'accepte). |
| POST | `/api/sim/paper` | `{"on": false}` | Plus de papier (`true` en remet). |
| GET | `/api/sim/receipt` | | Dernier ticket imprimé en texte, ses QR codes de bon (`qr`), nombre de tickets, état du papier. |
| GET | `/api/sim/inside` | | Pour la démo 3D : niveaux des trémies, coffre, panne de rendu, 12 dernières lignes d'activité, état du journal. |
| POST | `/api/sim/clear-fault` | | Le remplaçant, dans la démo, du personnel qui débloque. |
| GET | `/api/qr.svg?code=CL-...` | | Un vrai QR code pour un code de bon (tout autre texte est refusé). |

Tous les points d'accès `/api/sim/*` et `/demo` répondent 404 quand le serveur tourne avec `CASHLANE_SIMULATOR=off`.

## Personnel

| Méthode | Chemin | Corps | Effet |
| --- | --- | --- | --- |
| POST | `/api/staff/login` | `{"pin": "......"}` | Renvoie `{"token": "..."}` ; 401 mauvais code, 429 bloqué. |
| POST | `/api/staff/logout` | | Termine le jeton donné dans `X-Staff-Token`. |
| GET | `/api/op/check` | | 200 si le jeton est valable. |
| GET | `/api/op/state` | | L'état complet, avec stock, recettes, alertes et activité. |
| POST | `/api/op/refill` | `{"denom": 200, "count": 50}` | Enregistre des pièces ajoutées à une trémie (jusqu'à sa capacité). |
| POST | `/api/op/float` | | Remonte chaque recycleur au fonds standard. |
| POST | `/api/op/empty-cashbox` | | Enregistre le vidage du coffre. |
| POST | `/api/op/clear-fault` | | Efface la panne de rendu et les alertes de reprise. |

## Flux en direct (WebSocket)

| Chemin | Pour | Envoie |
| --- | --- | --- |
| `/ws` | Écran client | La **vue client** à la connexion et après chaque changement : seulement `lane`, `session`, `accepted_now`, `message`, `devices`. Ni stock, ni recettes, ni alertes, ni activité. |
| `/ws/staff` | Écran du personnel | L'**état complet**, mais seulement si le premier message du navigateur est `{"token": "..."}` avec un jeton valable. Un jeton faux ou absent reçoit `{"error": "unauthorised"}` et la connexion se ferme avec le code 4401. Le jeton est envoyé en message, pas dans l'adresse : il n'apparaît jamais dans les journaux ou l'historique. |

Les réponses des points d'accès HTTP côté client sont aussi la vue client.

## L'état

| Champ | Contenu |
| --- | --- |
| `lane` | Nom de la caisse. |
| `session` | `id`, `state`, `lang`, `items` (code, name, name_fr, price, qty), `total`, `cash_in` (pièces), `cash_total`, `card_paid`, `vouchers_in`, `paid`, `remaining`, `change_due`, `change_given` (denom, count), `voucher_out`, `cancelled`, `rounding_gift`. |
| `accepted_now` | Sur l'écran de paiement en espèces : chaque valeur avec `ok` vrai ou faux. |
| `message` | Dernier message au client : `id`, `text`, `text_fr`, `level` (info, ok, warn, error). |
| `inventory` | `profile`, `recyclers` (denom, count, capacity, low), `cashbox`, `cashbox_pieces`, `cashbox_capacity`, `recycler_value`, `cashbox_value`. |
| `alerts` | `level`, `kind` (empty, low, full, cashbox_full, fault), `denom`, et pour les pannes `text` et `text_fr`. |
| `events` | Les 40 dernières lignes d'activité, la plus récente en premier : `ts`, `text`, `text_fr`, `level`. |
| `devices` | `acceptor_enabled`, `dispenser_fault`, `dispenser_fault_fr`, `dispenser_jam_next`, `card_mode`. |
| `today` | `count`, `sales`, `cash`, `card`, `cancelled`. |
| `log` | `ok`, `records`, `why`. |
