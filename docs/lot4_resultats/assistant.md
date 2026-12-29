# Assistant en français : résultats

Passage unique du 2026-12-29 01:36, commit `a4b5f3f`, modèle `qwen2.5-coder:7b-instruct-q4_K_M`, prompt v5. Règles : `lot4/PROTOCOLE.md`.

**21 questions réussies sur 30, soit 70 % (intervalle à 95 % : 52 % à 83 %).** Les trois répétitions donnent les mêmes requêtes et les mêmes résultats.

| Mesure | Résultat |
|---|---|
| simple | 7 / 8 |
| filtre ou agrégation | 5 / 8 |
| transferts | 4 / 6 |
| coéquipiers ou chemins | 3 / 5 |
| sans réponse | 2 / 3 |
| Requêtes acceptées et exécutées sans erreur | 78 / 81 |
| Refus corrects | 6 / 9 |
| Refus à tort | 3 / 81 |
| Secondes tentatives | 3 / 90 |
| Temps médian, 95e percentile | 1,3 s, 2,4 s |

Les quatre lignes sur les requêtes et les refus comptent les 3 répétitions.

**À retenir** : une requête peut être valide et fausse. Sur les 9 échecs, 7 affichent une réponse fausse ou incomplète sans aucune alerte ; un affiche « aucun résultat » et un refuse à tort. Il faut lire la requête.

## Mise au point (12 questions)

| Passage | Prompt | Score |
|---|---|---|
| 1 | v1 | 7 / 12 |
| 2 | v2 | 7 / 12 |
| 3 | v3 | 8 / 12 |
| 4 | v4 | 10 / 12 |
| 5 | v5 | 11 / 12 |
| 6 | v5 | 11 / 12 |

Le sixième passage contrôle une correction de la reconnaissance des noms ; le prompt est le même que pour le cinquième.

## Tous les échecs

### S6 : Combien de joueurs y a-t-il dans la base ?

**mauvais filtre ou agrégation**. Compte tous les nœuds (18 408) au lieu des joueurs (11 809).

```cypher
MATCH (n) RETURN count(DISTINCT n) AS nombre_joueurs
```

Obtenu : 18 408.

### A2 : Combien de joueurs brésiliens ont joué pour un club de Ligue 1 en 2015/2016 ?

**mauvaise relation ou propriété**. Passe par les transferts au lieu de `PLAYED_FOR` : 0 au lieu de 25.

```cypher
MATCH (p:Player {country_of_citizenship: $pays1})-[:PASSED_TO]->(t:Transfer {season: $saison1_transfert})-[:TO]->(c:Club)-[:IN_COMPETITION]->(:Competition {competition_id: $championnat1}) RETURN count(DISTINCT p) AS joueurs
```

Obtenu : 0.

### A5 : Quels clubs ont utilisé au moins 35 joueurs en 2015/2016 ?

**mauvais filtre ou agrégation**. Invente un filtre sur la Liga et ajoute les transferts : aucun résultat au lieu de 3 clubs.

```cypher
MATCH (c:Club)-[r:IN_COMPETITION]->(comp:Competition) WHERE comp.competition_id = 'ES1' MATCH (p:Player)-[:PLAYED_FOR {season: $saison1}]->(c), (t:Transfer {season: $saison1_transfert})-[:FROM]->(c) WITH c, count(DISTINCT p) AS joueurs WHERE joueurs >= 35 RETURN c.name AS club
```

### A8 : Quel joueur a réussi le plus de passes avec Leicester en 2015/2016 ?

**mauvaise relation ou propriété**. Ajoute une relation avec les transferts : Christian Fuchs au lieu de Danny Drinkwater.

```cypher
MATCH (a:Player)-[r:PASSED_TO {club_sb_id: $club1_passes}]->(:Player)<-[:OF]-(t:Transfer {season: $saison1_transfert}) WHERE t.transfer_fee > 0 WITH a, sum(r.passes) AS passes RETURN a.name AS joueur, passes ORDER BY passes DESC LIMIT 1
```

Obtenu : Christian Fuchs, 267.

### T1 : Quel est le transfert le plus cher de la base : quel joueur et quel montant ?

**refus à tort**. Première requête avec `t.OF.name`, propriété absente ; à la seconde tentative, le modèle répond que l'information manque. Attendu : Neymar, 222 M€.

```cypher
// première tentative, retrouvée après le passage en renvoyant la même consigne
MATCH (t:Transfer) WHERE t.transfer_fee IS NOT NULL RETURN t.OF.name AS joueur, t.transfer_fee AS montant ORDER BY montant DESC LIMIT 1
```

### T5 : Combien de transferts payants y a-t-il eu pendant l'année civile 2016, d'un club rattaché à la Ligue 1 dans la base vers un club rattaché à la Premier League dans la base ?

**mauvais format (saison, date, montant)**. Prend la saison '2015/2016' au lieu des dates de 2016 : 0 au lieu de 8.

```cypher
MATCH (c1:Club)-[:IN_COMPETITION]->(comp1:Competition {competition_id: $championnat1}), (c2:Club)-[:IN_COMPETITION]->(comp2:Competition {competition_id: $championnat2}), (t:Transfer {season: '2015/2016'})-[:FROM]->(c1), (t)-[:TO]->(c2) WHERE t.transfer_fee > 0 RETURN count(t) AS transferts
```

Obtenu : 0.

### C1 : Combien de coéquipiers différents Riyad Mahrez a-t-il eus ?

**mauvaise relation ou propriété**. Met une flèche à `TEAMMATE`, qui n'a pas de sens : 20 coéquipiers au lieu de 63.

```cypher
MATCH (p:Player {tm_id: $joueur1})-[:TEAMMATE]->(coequipier) RETURN count(DISTINCT coequipier) AS coequipiers
```

Obtenu : 20.

### C3 : Quels joueurs ont été coéquipiers à la fois de Neymar et de Kylian Mbappé ?

**mauvaise relation ou propriété**. Même erreur de flèche : 14 joueurs sur 24, aucun faux.

```cypher
MATCH (a:Player {tm_id: $joueur1})-[:TEAMMATE]->(c)-[:TEAMMATE]-(b:Player {tm_id: $joueur2}) RETURN c.name AS joueur_coequipier
```

Obtenu : Juan Bernat ; Thilo Kehrer ; Marco Verratti ; Layvin Kurzawa ; Thomas Meunier ; … (14 lignes).

### N3 : Quel entraîneur dirigeait Leicester en 2015/2016 ?

**absence de refus**. Affiche les clubs vendeurs sous le nom « entraîneur ».

```cypher
MATCH (c:Club {club_tm_id: $club1})<-[:TO]-(t:Transfer {season: $saison1_transfert}), (t)-[:FROM]->(v:Club) RETURN v.name AS entraîneur
```

Obtenu : 1.FSV Mainz 05 ; Leicester U23 ; SSC Napoli ; FC Copenhagen ; Middlesbrough FC ; … (11 lignes).
