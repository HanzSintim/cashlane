# Tests

[English](../10-tests.md) · **Français**

```powershell
.venv\Scripts\python -m pytest
```

82 tests, environ 15 secondes. Les tests d'appareils font tourner les émulateurs 50 fois plus vite que le temps réel.

| Fichier | Tests | Ce qu'il prouve |
| --- | --- | --- |
| `test_change.py` | 10 | Calcul de la monnaie : cas simples, le piège de la méthode simple (60 centimes avec 50 + 3 × 20), montants impossibles, limites du stock, le mode oui ou non, accord avec une recherche exhaustive sur 300 stocks aléatoires, vitesse sur une machine pleine, vitesse quand la monnaie exacte est impossible avec des trémies de 500 pièces. |
| `test_lane.py` | 12 | La caisse sur simulateurs : espèces avec monnaie, fonds conservé au centime près, refus d'un billet sans monnaie possible, liste des pièces acceptées qui change au fil des insertions, le piège de la méthode simple dans une vraie vente, bourrage transformé en bon puis bon utilisé (et refusé la deuxième fois), espèces puis carte, carte refusée qui ramène aux espèces, annulation et remboursement, faux billet et billet de 200 € refusés, aucune pièce prise hors paiement, recycleur plein qui déborde dans le coffre. |
| `test_protocols.py` | 10 | SSP : l'exemple de synchronisation d'ITL octet pour octet, le vecteur de CRC, encodage puis décodage du bourrage d'octets, paquets coupés au hasard et collés les uns aux autres, CRC faux rejeté, lecture de l'exemple d'événements du guide. ccTalk : les vecteurs de somme de contrôle de la spécification, la trame de Wikipédia, resynchronisation après des octets parasites, identifiants de pièces. |
| `test_cctalk.py` | 9 | Pilotes du monnayeur et des trémies avec les émulateurs sur un bus avec écho : lecture de la table des pièces et démarrage sûr, crédits seulement pour les pièces autorisées avec les bonnes raisons de refus, ordre des événements quand plusieurs arrivent entre deux interrogations et comptage des pertes, passage du compteur de 255 à 1, redémarrage de l'appareil détecté et reconfiguré, rendu exact, bourrage en cours de rendu avec le vrai nombre de pièces, trémie vide, capteur de niveau bas. |
| `test_ssp.py` | 8 | Pilote du lecteur de billets avec l'émulateur NV9 : le démarrage lit les canaux et laisse l'appareil sûr, billet accepté via le séquestre, la caisse qui refuse un billet en séquestre, billets bloqués et faux rendus, fin du séquestre quand l'ordinateur se tait, renvoi sur indicateur de séquence répété, bourrage sûr sans crédit, redémarrage de l'appareil reconfiguré. |
| `test_emulated_lane.py` | 4 | La caisse complète sur vrais pilotes et émulateurs : vente pièce plus billet avec monnaie rendue par le pilote des trémies et comptes des trémies conformes aux livres, billet sans monnaie possible refusé en séquestre même avec les blocages volontairement cassés, bourrage de trémie transformé en bon avec des comptes toujours justes, pièces refusées hors vente. |
| `test_printer.py` | 7 | Signe euro et coupe à travers l'émulateur, contenu du ticket anglais et largeur de 42 colonnes, ticket français par défaut (noms français, accents, 7,99 €), QR code du bon contenant le code, chaque ticket qui garde ses propres QR codes, point d'accès QR qui ne dessine que des codes de bon, plus de papier qui lève une alerte et affiche le code à l'écran. |
| `test_audit.py` | 3 | Chaîne valable qui continue après un redémarrage ; modification, suppression et déplacement détectés chacun à la bonne ligne ; journal cassé affiché sur l'écran du personnel. |
| `test_recovery.py` | 4 | Coupure pendant le paiement en espèces (reprise et fin), pendant un paiement par carte (pas de nouvel essai silencieux, alerte, effacée par le personnel), pendant le rendu (bon pour la monnaie non confirmée, vente enregistrée), et après une vente terminée (rien à faire). |
| `test_staff.py` | 7 | Code enregistré seulement sous forme d'empreinte et conservé au redémarrage, code défini au démarrage qui remplace l'ancien, console qui indique à chaque démarrage d'où vient le code, blocage après cinq essais, expiration des jetons, règles du code, points d'accès du personnel qui refusent un jeton absent ou faux pendant que le côté client reste ouvert, réponses et flux client sans stock ni recettes, flux du personnel qui refuse un mauvais jeton et accepte un bon. |
| `test_i18n.py` | 6 | Chaque message client trouvé dans le code a son français, les messages avec valeurs se traduisent, les alertes de panne se traduisent, chaque ligne d'activité d'une séquence chargée a son français, le cas du bourrage raconté en entier dans le journal, et la recherche trouve bien les messages. |
| `test_demo.py` | 2 | La page de démo 3D, sa vue intérieure et le déblocage ; le simulateur désactivé qui retire `/api/sim/*` et `/demo` tandis que les vrais écrans restent. |
