# Sécurité et traçabilité

[English](../08-security-and-records.md) · **Français**

## Code PIN du personnel

`cashlane/staff.py`.

* Chaque point d'accès du personnel (`/api/op/...`) demande un jeton dans l'en-tête `X-Staff-Token`. Sans jeton valable, la réponse est HTTP 401. Le côté client reste ouvert.
* Les données en direct sont séparées en deux. Le flux client (`/ws`) et les réponses côté client ne contiennent que la vente en cours. Le stock, les recettes, les alertes et le journal d'activité ne circulent que sur le flux du personnel (`/ws/staff`), qui attend un jeton valable comme premier message. Le jeton n'est jamais mis dans une adresse.
* Un jeton s'obtient avec `POST /api/staff/login` et le bon code. Il dure 8 heures. L'écran du personnel le garde dans le stockage de session du navigateur : fermer l'onglet l'oublie.
* Le code n'est jamais enregistré. `staff.json` contient un sel aléatoire de 16 octets et une empreinte PBKDF2 SHA 256 avec 200 000 itérations. La vérification utilise une comparaison en temps constant.
* Cinq mauvais codes bloquent la connexion pendant 60 secondes.
* Les codes font 4 à 8 chiffres. À chaque démarrage : si `CASHLANE_STAFF_PIN` est défini, il devient le code (et remplace celui qui était enregistré) ; sinon, si aucun code n'existe, 6 chiffres aléatoires sont créés et affichés ; sinon le code enregistré est conservé. La console indique lequel, à chaque fois.

## Journal des ventes scellé

`cashlane/audit.py`.

Chaque vente terminée et chaque paiement en espèces annulé est ajouté à `transactions.jsonl` sous forme d'un enregistrement JSON : identifiant, caisse, heure, articles, total, pièces insérées, montant et référence de la carte, bons utilisés, monnaie due et rendue, bon émis, arrondi.

Chaque enregistrement porte aussi :

* `prev` : l'empreinte de l'enregistrement précédent (64 zéros pour le premier) ;
* `hash` : l'empreinte SHA 256 de l'enregistrement (tous les champs sauf `hash`, clés triées, JSON compact).

Les enregistrements forment donc une chaîne. **Modifier** un champ d'un ancien enregistrement casse son empreinte ; **supprimer** ou **déplacer** des enregistrements casse le `prev` du suivant. La vérification parcourt le fichier depuis le début et indique la première ligne fautive et pourquoi.

* La caisse vérifie toute la chaîne au démarrage. L'écran du personnel affiche « Journal des ventes intact : N enregistrements scellés », ou une alerte noire avec la ligne et la raison.
* S'il est cassé, les ventes continuent et les nouveaux enregistrements se chaînent au dernier bon : la cassure reste visible.
* Vérifiez n'importe quelle copie à la main : `python -m cashlane.audit chemin\vers\transactions.jsonl` (code de sortie 0 intact, 1 cassé).

C'est le mécanisme sur lequel s'appuient les logiciels de caisse certifiés en France (**NF525**), mais ce n'est **pas** une certification. Un vrai déploiement demande un logiciel certifié ou la certification de ce logiciel, plus les clôtures de période, les archives et les autres exigences.

## Reprise après une coupure de courant

`Lane._journal` et `Lane.recover` dans `cashlane/lane.py`.

Après chaque changement de la vente en cours, la caisse l'écrit dans `session.json` **de façon atomique** : d'abord dans un fichier temporaire, puis renommé à la place de l'ancien. Le fichier contient donc toujours soit l'ancienne vente, soit la nouvelle, jamais une moitié. Au démarrage, le serveur appelle `recover()` :

| Le courant a coupé pendant... | Au redémarrage |
| --- | --- |
| le scan | Le panier est restauré. |
| le paiement en espèces | La vente reprend sur l'écran de paiement avec l'argent déjà inséré ; les lecteurs sont configurés et activés ; le client voit « Désolé pour l'attente. Votre paiement est conservé : vous pouvez continuer. » |
| le paiement par carte | La carte a pu être débitée ou non : la caisse **ne recommence pas**. Elle revient au panier (ou au paiement en espèces si de l'argent était inséré) et lève une alerte pour que le personnel vérifie d'abord le terminal. |
| le rendu de la monnaie | Impossible de savoir ce qui est sorti. Elle émet un bon pour toute la monnaie non confirmée, enregistre la vente et lève une alerte pour faire compter les trémies. Le client n'est jamais lésé ; le risque de payer deux fois est laissé à la vérification du personnel. |
| une vente terminée | Rien à faire. |

Le personnel efface les alertes de reprise avec **Marquer les pannes comme traitées**.

## Autres protections dans la conception

* Les montants sont en centimes entiers partout.
* La monnaie est retirée des comptes **avant** d'être rendue, et seul ce qui n'est pas sorti y est remis : une panne ne peut pas compter des pièces deux fois.
* Une pièce qui arrive alors qu'aucun paiement en espèces n'est ouvert est gardée et rendue sous forme de bon, jamais perdue.
* Les billets sont vérifiés deux fois : par les blocages du lecteur, puis en séquestre.
* Le serveur n'écoute que sur 127.0.0.1.
* Le simulateur (les points d'accès de son panneau et la démo 3D) est ouvert volontairement pour les démonstrations ; `CASHLANE_SIMULATOR=off` le retire pour une caisse dans un vrai magasin.

Ce qui n'est **pas encore** protégé est listé dans [limites et suite](11-limites-et-suite.md).
