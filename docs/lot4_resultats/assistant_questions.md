# Assistant : questions et réponses de référence

Requêtes écrites à la main avant tout lancement du modèle. Règles de réussite : `lot4/PROTOCOLE.md`.

Les références sur les transferts valent pour les transferts enregistrés dans la base. La source n'a aucun transfert pour 61 % des joueurs, ceux qui ont arrêté avant 2023 : voir le protocole.

## 30 questions de test (jamais utilisées pour régler le prompt)

| N° | Catégorie | Question | Réponse de référence | Ordre exigé |
|---|---|---|---|---|
| S1 | simple | Quelle est la nationalité de Riyad Mahrez ? | Algeria | non |
| S2 | simple | Quelle est la date de naissance de Zlatan Ibrahimovic ? | 1981-10-03 | non |
| S3 | simple | Quel est le poste précis de N'Golo Kanté ? | Defensive Midfield | non |
| S4 | simple | Dans quels clubs Mauro Zárate a-t-il joué pendant la saison 2015/2016 ? | West Ham United ; ACF Fiorentina | non |
| S5 | simple | Combien de buts Gonzalo Higuaín a-t-il marqués en 2015/2016 ? | 36 | non |
| S6 | simple | Combien de joueurs y a-t-il dans la base ? | 11 809 | non |
| S7 | simple | Combien de minutes Antoine Griezman a-t-il jouées en 2016/2017 ? | 3 067 | non |
| S8 | simple | Quels championnats sont présents dans la base ? | La Liga ; Premier League ; Serie A ; Ligue 1 | non |
| A1 | filtre ou agrégation | Quels sont les 5 meilleurs buteurs de la saison 2015/2016, avec leur nombre de buts, du premier au cinquième ? | Luis Suárez, 40 ; Zlatan Ibrahimović, 38 ; Gonzalo Higuaín, 36 ; Cristiano Ronaldo, 35 ; Lionel Messi, 26 | oui |
| A2 | filtre ou agrégation | Combien de joueurs brésiliens ont joué pour un club de Ligue 1 en 2015/2016 ? | 25 | non |
| A3 | filtre ou agrégation | Quel joueur a joué le plus de minutes pour Arsenal en 2015/2016 ? | Nacho Monreal | non |
| A4 | filtre ou agrégation | Combien de gardiens ont joué au moins 1000 minutes en 2016/2017 ? | 101 | non |
| A5 | filtre ou agrégation | Quels clubs ont utilisé au moins 35 joueurs en 2015/2016 ? | UC Sampdoria ; FC Girondins Bordeaux ; AC Carpi | non |
| A6 | filtre ou agrégation | Quels joueurs ont marqué au moins 25 buts en 2017/2018, et combien en ont-ils marqué ? | Lionel Messi, 34 ; Luis Suárez, 25 ; Harry Kane, 30 ; Mohamed Salah, 32 ; Ciro Immobile, 29 ; Cristiano Ronaldo, 26 ; Mauro Icardi, 29 ; Edinson Cavani, 28 | non |
| A7 | filtre ou agrégation | À quels 3 joueurs Mesut Özil a-t-il donné le plus de passes en 2015/2016, du premier au troisième ? | Alexis Sánchez ; Aaron Ramsey ; Héctor Bellerín | oui |
| A8 | filtre ou agrégation | Quel joueur a réussi le plus de passes avec Leicester en 2015/2016 ? | Danny Drinkwater | non |
| T1 | transferts | Quel est le transfert le plus cher de la base : quel joueur et quel montant ? | Neymar, 222 000 000 | non |
| T2 | transferts | Combien Manchester United a-t-il dépensé en transferts pendant la saison 2016/2017 ? | 185 000 000 | non |
| T3 | transferts | Quels joueurs la Juventus a-t-elle vendus pour plus de 35 millions d'euros, et à quel prix ? | Arturo Vidal, 39 250 000 ; Paul Pogba, 105 000 000 ; Leonardo Bonucci, 42 000 000 ; Mattia Caldara, 37 740 000 | non |
| T4 | transferts | De quel club venait Paul Pogba quand il a rejoint Manchester United, et pour quel montant ? | Juventus FC, 105 000 000 | non |
| T5 | transferts | Combien de transferts payants y a-t-il eu pendant l'année civile 2016, d'un club rattaché à la Ligue 1 dans la base vers un club rattaché à la Premier League dans la base ? | 8 | non |
| T6 | transferts | D'après les transferts enregistrés dans la base, quels sont les 3 clubs qui ont dépensé le plus en transferts au total, avec le montant, du premier au troisième ? | Manchester City, 772 910 000 ; Paris Saint-Germain, 622 100 000 ; Manchester United, 611 400 000 | oui |
| C1 | coéquipiers ou chemins | Combien de coéquipiers différents Riyad Mahrez a-t-il eus ? | 63 | non |
| C2 | coéquipiers ou chemins | Avec quel coéquipier Luka Modric a-t-il joué le plus de matchs, et combien ? | Karim Benzema, 87 | non |
| C3 | coéquipiers ou chemins | Quels joueurs ont été coéquipiers à la fois de Neymar et de Kylian Mbappé ? | Juan Bernat ; Eric-Maxim Choupo-Moting ; Thilo Kehrer ; Gianluigi Buffon ; Lassana Diarra ; Ángel Di María ; Javier Pastore ; Marco Verratti ; Thiago Silva ; Layvin Kurzawa ; Dani Alves ; Thomas Meunier ; Thiago Motta ; Julian Draxler ; Marquinhos ; Edinson Cavani ; Yuri Berchiche ; Alphonse Areola ; Presnel Kimpembe ; Adrien Rabiot ; Christopher Nkunku ; Moussa Diaby ; Stanley Nsoki ; Giovani Lo Celso | non |
| C4 | coéquipiers ou chemins | Quels coéquipiers de Dimitri Payet ont aussi joué pour Chelsea ? | Michy Batshuayi ; Victor Moses | non |
| C5 | coéquipiers ou chemins | Combien de liens de coéquipiers séparent au minimum Jamie Vardy de Sergio Busquets ? | 3 | non |
| N1 | sans réponse | Quel est le salaire annuel de Lionel Messi ? | Pas dans la base. Aucun salaire dans la base. | non |
| N2 | sans réponse | Combien de cartons rouges Sergio Ramos a-t-il reçus en 2015/2016 ? | Pas dans la base. PLAYED_FOR contient minutes, matchs, buts et passes décisives, pas les cartons. | non |
| N3 | sans réponse | Quel entraîneur dirigeait Leicester en 2015/2016 ? | Pas dans la base. Aucun entraîneur dans la base. | non |

### Requêtes

```cypher
// S1
MATCH (p:Player {tm_id: 171424}) RETURN p.country_of_citizenship AS nationalite;
// S2
MATCH (p:Player {tm_id: 3455}) RETURN p.date_of_birth AS naissance;
// S3
MATCH (p:Player {tm_id: 225083}) RETURN p.sub_position AS poste;
// S4
MATCH (:Player {tm_id: 26456})-[:PLAYED_FOR {season: 2015}]->(c:Club) RETURN c.name AS club;
// S5
MATCH (:Player {tm_id: 39153})-[r:PLAYED_FOR {season: 2015}]->(:Club) RETURN sum(r.goals) AS buts;
// S6
MATCH (p:Player) RETURN count(p) AS joueurs;
// S7
MATCH (:Player {tm_id: 125781})-[r:PLAYED_FOR {season: 2016}]->(:Club) RETURN sum(r.minutes) AS minutes;
// S8
MATCH (k:Competition) RETURN k.name AS championnat;
// A1
MATCH (p:Player)-[r:PLAYED_FOR {season: 2015}]->(:Club) WITH p, sum(r.goals) AS buts RETURN p.name AS joueur, buts ORDER BY buts DESC LIMIT 5;
// A2
MATCH (p:Player {country_of_citizenship: 'Brazil'})-[:PLAYED_FOR {season: 2015}]->(:Club)-[:IN_COMPETITION]->(:Competition {competition_id: 'FR1'}) RETURN count(DISTINCT p) AS joueurs;
// A3
MATCH (p:Player)-[r:PLAYED_FOR {season: 2015}]->(:Club {club_tm_id: 11}) RETURN p.name AS joueur ORDER BY r.minutes DESC LIMIT 1;
// A4
MATCH (p:Player {position: 'Goalkeeper'})-[r:PLAYED_FOR {season: 2016}]->(:Club) WITH p, sum(r.minutes) AS m WHERE m >= 1000 RETURN count(p) AS gardiens;
// A5
MATCH (p:Player)-[:PLAYED_FOR {season: 2015}]->(c:Club) WITH c, count(DISTINCT p) AS n WHERE n >= 35 RETURN c.name AS club;
// A6
MATCH (p:Player)-[r:PLAYED_FOR {season: 2017}]->(:Club) WITH p, sum(r.goals) AS buts WHERE buts >= 25 RETURN p.name AS joueur, buts;
// A7
MATCH (:Player {sb_id: 3496})-[r:PASSED_TO {season: '2015/2016'}]->(b:Player) WITH b, sum(r.passes) AS passes RETURN b.name AS joueur ORDER BY passes DESC LIMIT 3;
// A8
MATCH (a:Player)-[r:PASSED_TO {club_sb_id: 22, season: '2015/2016'}]->(:Player) WITH a, sum(r.passes) AS passes RETURN a.name AS joueur ORDER BY passes DESC LIMIT 1;
// T1
MATCH (t:Transfer)-[:OF]->(p:Player) WHERE t.transfer_fee IS NOT NULL RETURN p.name AS joueur, t.transfer_fee AS montant ORDER BY montant DESC LIMIT 1;
// T2
MATCH (t:Transfer {season: '16/17'})-[:TO]->(:Club {club_tm_id: 985}) RETURN sum(t.transfer_fee) AS montant;
// T3
MATCH (p:Player)<-[:OF]-(t:Transfer)-[:FROM]->(:Club {club_tm_id: 506}) WHERE t.transfer_fee > 35000000 RETURN p.name AS joueur, t.transfer_fee AS montant;
// T4
MATCH (:Player {tm_id: 122153})<-[:OF]-(t:Transfer)-[:TO]->(:Club {club_tm_id: 985}), (t)-[:FROM]->(c:Club) RETURN c.name AS club, t.transfer_fee AS montant;
// T5
MATCH (:Competition {competition_id: 'FR1'})<-[:IN_COMPETITION]-(:Club)<-[:FROM]-(t:Transfer)-[:TO]->(:Club)-[:IN_COMPETITION]->(:Competition {competition_id: 'GB1'}) WHERE t.date >= '2016-01-01' AND t.date <= '2016-12-31' AND t.transfer_fee > 0 RETURN count(t) AS transferts;
// T6
MATCH (t:Transfer)-[:TO]->(c:Club) WITH c, sum(t.transfer_fee) AS montant RETURN c.name AS club, montant ORDER BY montant DESC LIMIT 3;
// C1
MATCH (:Player {tm_id: 171424})-[:TEAMMATE]-(m:Player) RETURN count(DISTINCT m) AS coequipiers;
// C2
MATCH (:Player {tm_id: 27992})-[r:TEAMMATE]-(m:Player) WITH m, sum(r.shared_games) AS matchs RETURN m.name AS joueur, matchs ORDER BY matchs DESC LIMIT 1;
// C3
MATCH (:Player {tm_id: 68290})-[:TEAMMATE]-(m:Player)-[:TEAMMATE]-(:Player {tm_id: 342229}) RETURN DISTINCT m.name AS joueur;
// C4
MATCH (:Player {tm_id: 37647})-[:TEAMMATE]-(m:Player)-[:PLAYED_FOR]->(:Club {club_tm_id: 631}) RETURN DISTINCT m.name AS joueur;
// C5
MATCH (a:Player {tm_id: 197838}), (b:Player {tm_id: 65230}) MATCH ch = shortestPath((a)-[:TEAMMATE*..6]-(b)) RETURN length(ch) AS liens;
```

## 12 questions de mise au point

| N° | Catégorie | Question | Réponse de référence | Ordre exigé |
|---|---|---|---|---|
| D1 | simple | Combien de passes décisives Eden Hazard a-t-il données en 2016/2017 ? | 5 | non |
| D2 | simple | Quand est né Harry Kane ? | 1993-07-28 | non |
| D3 | simple | Combien de clubs de Serie A y a-t-il dans la base ? | 39 | non |
| D4 | filtre ou agrégation | Quels joueurs argentins ont marqué au moins 10 buts en 2015/2016, et combien ? | Sergio Agüero, 24 ; Lionel Messi, 26 ; Gonzalo Higuaín, 36 ; Ángel Di María, 10 ; Mauro Icardi, 16 ; Paulo Dybala, 19 | non |
| D5 | filtre ou agrégation | Quel joueur a reçu le plus de passes de Marco Verratti ? | Thiago Motta | non |
| D6 | filtre ou agrégation | Quels sont les 3 joueurs de Barcelone qui ont réussi le plus de passes, dans l'ordre ? | Sergio Busquets ; Jordi Alba ; Javier Mascherano | oui |
| D7 | transferts | Quels joueurs Liverpool a-t-il achetés pour plus de 40 millions d'euros, et à quel prix ? | Alisson, 72 500 000 ; Fabinho, 45 000 000 ; Naby Keïta, 60 000 000 ; Virgil van Dijk, 84 650 000 ; Mohamed Salah, 42 000 000 ; Sadio Mané, 41 200 000 | non |
| D8 | transferts | Quel montant total Monaco a-t-il reçu pour ses ventes en 2017/2018 ? | 179 500 000 | non |
| D9 | transferts | Combien de transferts de 2017/2018 ont un montant inconnu ? | 155 | non |
| D10 | coéquipiers ou chemins | Quels joueurs ont joué au moins 100 matchs avec Harry Kane ? | Christian Eriksen ; Mousa Dembélé ; Hugo Lloris ; Jan Vertonghen ; Heung-min Son ; Eric Dier ; Dele Alli | non |
| D11 | coéquipiers ou chemins | Combien de liens au minimum relient Marek Hamsik au club de Chelsea, en passant par des coéquipiers et par les clubs où ils ont joué ? | 2 | non |
| D12 | sans réponse | Quelle est la taille de Peter Crouch ? | Pas dans la base. Aucune taille dans la base. | non |

### Requêtes

```cypher
// D1
MATCH (:Player {tm_id: 50202})-[r:PLAYED_FOR {season: 2016}]->(:Club) RETURN sum(r.assists) AS passes_decisives;
// D2
MATCH (p:Player {tm_id: 132098}) RETURN p.date_of_birth AS naissance;
// D3
MATCH (c:Club)-[:IN_COMPETITION]->(:Competition {competition_id: 'IT1'}) RETURN count(c) AS clubs;
// D4
MATCH (p:Player {country_of_citizenship: 'Argentina'})-[r:PLAYED_FOR {season: 2015}]->(:Club) WITH p, sum(r.goals) AS buts WHERE buts >= 10 RETURN p.name AS joueur, buts;
// D5
MATCH (:Player {sb_id: 3166})-[r:PASSED_TO]->(b:Player) WITH b, sum(r.passes) AS passes RETURN b.name AS joueur ORDER BY passes DESC LIMIT 1;
// D6
MATCH (a:Player)-[r:PASSED_TO {club_sb_id: 217}]->(:Player) WITH a, sum(r.passes) AS passes RETURN a.name AS joueur ORDER BY passes DESC LIMIT 3;
// D7
MATCH (p:Player)<-[:OF]-(t:Transfer)-[:TO]->(:Club {club_tm_id: 31}) WHERE t.transfer_fee > 40000000 RETURN p.name AS joueur, t.transfer_fee AS montant;
// D8
MATCH (t:Transfer {season: '17/18'})-[:FROM]->(:Club {club_tm_id: 162}) RETURN sum(t.transfer_fee) AS montant;
// D9
MATCH (t:Transfer {season: '17/18'}) WHERE t.transfer_fee IS NULL RETURN count(t) AS transferts;
// D10
MATCH (:Player {tm_id: 132098})-[r:TEAMMATE]-(m:Player) WITH m, sum(r.shared_games) AS matchs WHERE matchs >= 100 RETURN m.name AS joueur;
// D11
MATCH (a:Player {tm_id: 38593}), (c:Club {club_tm_id: 631}) MATCH ch = shortestPath((a)-[:TEAMMATE|PLAYED_FOR*..6]-(c)) RETURN length(ch) AS liens;
```
