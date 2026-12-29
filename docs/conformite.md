# Tableau de conformité

Vérifié le 29/12/2026 sur le contenu fusionné dans `main`. « Fait » veut dire vérifié à cette date, sur la base complète ou dans un
environnement neuf ([compte rendu](preuves/demarrage_zero.md)).

**Un critère n'a pas été suivi comme prévu : le contrôle manuel de 200 joueurs (lot 2) est remplacé par une vérification automatique.**

## Exigences fonctionnelles

| Exigence | État | Preuve | Ce qui manque ou limite | Lot |
|---|---|---|---|---|
| EF1 Classement par poste et championnat | **Fait** | Page Performance : Serie A et milieu défensif, 24 joueurs triés par buts par 90 minutes | - | 1 |
| EF2 Flux de transferts | **Fait** | Page Transferts, onglet Flux : diagramme, 10 premières paires, transferts les plus chers | Source incomplète : totaux minimums, signalé sur la page | 2 |
| EF3 Chemin joueur-club par anciens coéquipiers | **Fait** | Page Transferts, onglet Chemins ; Neymar et le PSG : 20 intermédiaires, dont Dani Alves (42 matchs) | `TEAMMATE` n'a pas de date : un « ancien » coéquipier peut être postérieur. Le plus court chemin peut aussi passer par un transfert | 2 |
| EF4 Réseau de passes et joueurs centraux | **Fait** | Page Style de jeu, 80 équipes ; Barcelone : Neymar, Messi, Busquets en tête du PageRank | - | 3 |
| EF5 Simulation d'absence | **Fait** | Page Style de jeu : sans Messi, 16 % des passes de Barcelone sont touchées et les scores sont recalculés | Les passes ne sont pas redistribuées aux autres joueurs | 3 |
| EF6 Joueurs sous-évalués | **Fait** | Page Recrutement, `player_value`, [modeles.md](lot4_resultats/modeles.md) | Signal faible sur l'évolution jusqu'en 2018 : 0,119 | 4 |
| EF7 Profils similaires | **Fait** | Page Recrutement, [profils.md](lot4_resultats/profils.md) | Pas de gain de temps avec `$vectorSearch` à cette taille | 4 |
| EF8 Assistant | **Fait** | Page Recrutement, [assistant.md](lot4_resultats/assistant.md) | 21 questions sur 30 ; peut se tromper sans alerte | 4 |

## Exigences techniques

| Exigence | État | Preuve | Ce qui manque ou limite | Lot |
|---|---|---|---|---|
| ET1 Démarrage docker-compose | **Fait** | [demarrage_zero.md](preuves/demarrage_zero.md) | Compose démarre les services ; les lots 2 à 4 se chargent ensuite par des commandes. `docker compose up -d` seul ne charge que la Liga | 1 |
| ET2 Chargement sans doublon | **Fait** | Chargement relancé en entier : comptes identiques, 0 ajout. Index uniques sur les clés de chargement | Fait avec 10 matchs et tout Transfermarkt | 1, 2, 3 |
| ET3 Validation de schéma et index avec explain() | **Fait** | `$jsonSchema` sur 5 collections, refus vérifiés ; [index_mongodb.txt](preuves/index_mongodb.txt) | Pas de validation sur les collections des lots 2 à 4 | 1 |
| ET4 Contraintes d'unicité Neo4j | **Fait** | `SHOW CONSTRAINTS` : 6 contraintes ; 4 doublons refusés | - | 2, 3 |
| ET5 Change stream | **Fait** | [change_stream.txt](preuves/change_stream.txt) : délai médian 20 ms, reprise après arrêt | Vérifié dans l'environnement de test. À lancer soi-même, sans copie de l'existant ni des suppressions ; aucune page ne lit `SEASON_STATS` | 3 |
| ET6 Assistant en lecture seule | **Fait** | [assistant_attaques.md](lot4_resultats/assistant_attaques.md) : 44 attaques, base identique | Neo4j Community n'a pas de compte en lecture seule : session en lecture et contrôle du code | 4 |
| ET7 Comparaison de deux clés de sharding | **Fait** | [sharding.md](sharding.md) : `match_id` haché contre `competition_id`, 5 321 459 événements, 2 shards | Cluster d'essai sur une seule machine : aucun gain de vitesse démontré | 4 (Anas) |

## Critères par lot

| Critère | État | Preuve | Ce qui manque | Lot |
|---|---|---|---|---|
| Mesures avec et sans index | **Fait** | [index_mongodb.txt](preuves/index_mongodb.txt) : 7 309 ms contre 3 ms pour les passes d'un joueur | L'index n'accélère pas le classement `player_season` (5 ms sans, 8 ms avec) | 1 |
| Précision d'au moins 95 % et rappel, 200 joueurs contrôlés manuellement | **Non suivi, remplacé** | [verification_player_map.md](preuves/verification_player_map.md) : vérification automatique match par match. Cas décidables : précision 100 % [99,82 ; 100], rappel 99,59 % [99,22 ; 99,78] | Aucun contrôle manuel. 4,4 % des lignes ambiguës ou impossibles à vérifier ; indépendance incomplète ; 9 joueurs sans lien, non corrigés. Le « 95.0% » de `test_entity_resolution.py` vient de données inventées | 2, vérification par Anas |
| 80 équipes | **Fait** | `team_style` : 80 lignes, 4 styles | Les styles n'ont pas de nom, seulement un numéro | 3 |
| Synchronisation démontrée | **Fait** | [change_stream.txt](preuves/change_stream.txt) | À montrer aussi à l'oral | 3 |
| Trois cas analysés | **Fait** | [lot3_cas.md](lot3_cas.md) : Naples, Leicester, Paris ; attentes écrites avant le calcul | Stabilité des groupes non testée | 3, cas rédigés par Anas |
| Comparaison à la référence | **Fait** | [modeles.md](lot4_resultats/modeles.md) : R² 0,759 contre 0,229 | - | 4 |
| 30 questions | **Fait** | [assistant.md](lot4_resultats/assistant.md) : 70 % [52 ; 83] | - | 4 |
