# Démarrage depuis zéro : compte rendu

Test du 29/12/2026, sous Windows 11, en suivant le [README](../../README.md) dans un clone neuf de la branche `lot4-valeur-recrutement`.

## Différences avec le README

Le test tournait à côté du projet réel. Seuls ces points changent :

- projet Compose `sgzero`, conteneurs `sgzero-*`, volumes et réseau propres, ports 37017, 37474, 37687, 38501 et 37018 ;
- moins de mémoire pour MongoDB et Neo4j ;
- clone de la branche du lot 4, car `main` ne la contient pas encore ;
- 10 matchs (`SB_LIMIT=10`), donc sans `lot4.corrections`, comme indiqué dans l'essai rapide.

## Résultat

| Étape | Résultat | Durée |
|---|---|---|
| `pip install -r requirements.txt` (Python 3.12.5) | réussi | 266 s |
| `docker compose up -d --build mongodb neo4j app` | réussi | 199 s |
| Téléchargement et extraction de Transfermarkt | réussi, mêmes empreintes | 82 s |
| GDS | version 2.13.16 | 7 s |
| Lot 1 : 10 matchs, 33 145 événements | réussi | 36 s |
| `load_transfermarkt.py` | réussi | 98 s |
| `compute_value_evolution.py` | réussi | 10 s |
| `match_clubs_games.py` | 13 clubs sur 13, 10 matchs sur 10 | 1 s |
| `build_player_map.py` | 258 joueurs reliés sur 261 | 2 s |
| `load_neo4j_transfers.py` | réussi | 25 s |
| `link_neo4j_sb_ids.py` | 208 joueurs | 2 s |
| `lot3.load_passes`, puis `lot3.analyze` | 1 976 relations, 13 équipes | 3 s, 23 s |
| Cinq pages ouvertes dans le conteneur | aucune erreur ; Recrutement demande de lancer `lot4.model` | |

Les trois premières étapes ont été lancées en même temps. Les images de base étaient déjà sur la machine : une première installation est plus longue.

## Autres vérifications dans cet environnement

- **Relance de tout le chargement** : 0 ajout, et comptes identiques avant et après dans toutes les collections et tout le graphe (ET2).
- **Refus** : ligne sans champ obligatoire, mauvais type et doublon refusés par MongoDB ; doublons des quatre clés du lot 2 refusés par Neo4j (ET3, ET4).
- **Change stream** : voir [change_stream.txt](change_stream.txt) (ET5). Observé aussi : une suppression dans MongoDB n'est pas transmise à Neo4j.
- **Service de recherche** : démarre et répond.
- **Tests** : aucun échec, 13 tests ignorés sur 68 car ils demandent la base complète. Trois tests de l'assistant échouaient d'abord avec
  10 matchs ; ils sont maintenant ignorés dans ce cas.

## Ce qui n'a pas été rejoué depuis zéro

- Le chargement des 1 517 matchs et le lot 4 : avec 10 matchs, aucun joueur n'atteint 900 minutes et `lot4.model` s'arrête sur une erreur.
  Ils ont été faits sur la base principale.
- Les commandes Linux.
- Le téléchargement du modèle de langage.
