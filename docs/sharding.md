# Comparaison de deux clés de sharding (ET7)

## 1. Attentes, écrites avant toute mesure

**Données.** Les 5 321 459 événements, avec les champs utiles seulement : `match_id`, `competition_id`, `player_id`, `team_id`, `type`, `minute`.
Ils sont chargés deux fois dans un cluster d'essai (2 shards), une collection par clé, avec les mêmes index secondaires.

**Clés comparées.** A : `match_id` haché (1 517 matchs). B : `competition_id` (4 championnats de taille proche).

| Point mesuré | A : `match_id` haché | B : `competition_id` |
|---|---|---|
| Répartition des documents | Entre 47 et 53 % par shard, sans rien faire | Tout sur un seul shard au départ ; au mieux 2 championnats par shard |
| Chunks | Répartis dès la création | 4 morceaux au maximum, car un championnat ne peut pas être coupé |
| Requête par match | 1 shard | 2 shards, dès que les données sont sur les deux |
| Requête par championnat | 2 shards | 1 shard |
| Requête par joueur | 2 shards | 2 shards |
| Temps médian | Un peu meilleur par match | Un peu meilleur par championnat ; égal par joueur |

**Rééquilibrage.** Avec les réglages par défaut (chunk de 128 Mo, déplacement seulement si l'écart entre shards dépasse trois chunks), je
m'attends à ce que B reste entièrement ou en grande partie sur un seul shard. Un championnat peut aussi dépasser la taille d'un chunk et devenir
impossible à déplacer automatiquement. Je note d'abord l'état avec les réglages par défaut, puis je répartis B au mieux pour comparer les requêtes.

**Règle de choix, fixée d'avance.** Je recommande la clé qui répartit le mieux les données et peut encore grandir. Les temps ne départagent
que si les deux clés sont équivalentes sur ce point, car tout tourne sur une seule machine.

**Mesures.** Répartition des documents et des chunks, shards interrogés d'après `explain()`, temps médian de 20 essais par requête, en alternant
les deux collections.
