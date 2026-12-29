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

## 2. Résultats

Sortie complète : [sharding.txt](preuves/sharding.txt). Chaque collection contient 5 321 459 documents, environ 578 Mo avant compression.

### Répartition

| Réglage | A : `match_id` haché | B : `competition_id` |
|---|---|---|
| Par défaut (128 Mo) | 50,0 / 50,0 % ; 1 chunk par shard | 75,3 / 24,7 % ; MongoDB a déplacé un championnat, puis s'est arrêté |
| Chunk de 64 Mo pour B | inchangé | 75,3 / 24,7 % ; 3 chunks « jumbo », plus rien ne bouge |
| Chunk de 256 Mo pour B et déplacement à la main | inchangé | 49,9 / 50,1 % ; 2 championnats par shard |

- **Par défaut**, l'écart restant pour B est de 293 Mo. C'est moins que trois chunks de 128 Mo (384 Mo) : MongoDB considère la collection comme équilibrée.
- **Avec 64 Mo**, un championnat (environ 143 Mo) dépasse la taille d'un chunk et ne peut pas être coupé. MongoDB le marque « jumbo » et ne le déplace plus,
  tout en affichant encore « équilibrée ».
- **Réglage retenu** : 256 Mo pour B, puis un championnat déplacé avec `moveRange` ([repartir.js](../sharding/repartir.js)). C'est le meilleur cas possible pour B.

### Requêtes

20 essais par requête, après un tour d'échauffement non compté. Deux passages complets.

| Requête | Clé | Shards interrogés | Documents lus | Temps médian (2 passages) |
|---|---|---|---|---|
| Passes d'un match | A | **1** | 980 | 9,6 et 13,1 ms |
| | B | 2 | 980 | 10,2 et 14,0 ms |
| Tirs d'un championnat | A | 2 | 9 538 | 58,0 et 69,5 ms |
| | B | **1** | 9 538 | 58,5 et 69,6 ms |
| Passes d'un joueur | A | 2 | 1 092 | 13,9 et 13,8 ms |
| | B | 2 | 1 092 | 15,3 et 14,7 ms |

**Les temps ne départagent pas les clés.** L'écart entre deux passages de la même requête atteint 11 ms, plus que l'écart entre les clés.

### Attentes et résultats

| Attente | Verdict |
|---|---|
| A : entre 47 et 53 % par shard, sans rien faire | Confirmée |
| B : tout ou presque sur un shard par défaut | **En partie fausse** : un championnat a été déplacé automatiquement |
| B : 4 morceaux au maximum | Confirmée |
| Nombre de shards interrogés, pour les trois requêtes | Confirmée |
| B un peu plus rapide par championnat | **Non observée** : temps égaux |
| A un peu plus rapide par match | Écart trop petit pour conclure |

## 3. Recommandation

**Choisir `match_id` haché.** Il répartit les documents à égalité sans réglage, et ses 1 517 valeurs permettent d'ajouter des shards. `competition_id` n'a que
4 valeurs : au-delà de 4 shards, les suivants resteraient vides. Chaque championnat ajouté irait en entier sur un seul shard.

Le prix à payer : une requête par championnat interroge tous les shards.

Avec 5,3 millions d'événements, **un seul serveur suffit** au projet : les index donnent déjà des réponses en quelques millisecondes
([mesures](preuves/index_mongodb.txt)). Le sharding serait utile avec beaucoup plus de saisons.

## 4. Limites

- **Une seule machine** : les deux shards partagent le même processeur, le même disque et la même mémoire. Ce test montre où vont les données et
  les requêtes, pas un gain de vitesse.
- Chaque shard n'a qu'un membre : aucune copie de secours, contrairement à un vrai cluster.
- Les documents sont réduits à six champs. Avec les documents complets, les tailles et les réglages changeraient.
- **Mesure refaite** : une première mesure lisait des documents en trop pour B, car MongoDB garde pendant une heure les copies laissées par un déplacement.
  Le délai a été mis à zéro et les requêtes relancées après l'effacement.

## 5. Refaire le test

```powershell
docker compose -f docker-compose.sharding.yml up -d --wait
python sharding/charger.py
python sharding/mesurer.py etat
Get-Content sharding/repartir.js | docker exec -i scoutgraph-sharding-mongos-1 mongosh --quiet
python sharding/mesurer.py etat
python sharding/mesurer.py requetes
```

Le chargement a pris 231 s. Prévoir 6 Go de mémoire libre. Il s'arrête si le disque passe sous 15 Go.

### Garder le cluster pour la soutenance

Le cluster chargé est gardé arrêté. Pas besoin de relancer `charger.py`, qui recommence tout.

```powershell
docker compose -f docker-compose.sharding.yml start      # démarrer, attendre environ 30 secondes
python sharding/mesurer.py etat
docker compose -f docker-compose.sharding.yml stop       # arrêter
docker compose -f docker-compose.sharding.yml down -v    # supprimer : efface seulement ce cluster
```

## 6. À savoir expliquer

**1. Qu'est-ce que le sharding ?** On répartit les documents d'une collection sur plusieurs serveurs. Le `mongos` reçoit la requête et l'envoie aux bons shards.

**2. À quoi sert la clé ?** Elle décide sur quel shard va chaque document. Si la requête contient la clé, un seul shard peut répondre.

**3. Pourquoi hacher `match_id` ?** Le hachage mélange les valeurs. Des matchs aux numéros voisins ne vont pas tous sur le même shard.

**4. Pourquoi `competition_id` est-elle une mauvaise clé ?** Elle n'a que 4 valeurs. Un championnat ne peut pas être coupé, donc on ne peut pas répartir finement.

**5. Avez-vous gagné du temps ?** Non, et le test ne pouvait pas le montrer : tout tourne sur une seule machine. Il montre la répartition et les shards interrogés.
