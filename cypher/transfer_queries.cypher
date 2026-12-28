// ScoutGraph — Cypher queries for the Transfermarkt transfer & teammate graph
// Author: Ghaith Sayari (Lot: Rapprochement et transferts)

// 1. Sanity check: node and relationship counts (also verifies idempotence)
MATCH (n)
RETURN labels(n)[0] AS label, count(n) AS total
ORDER BY total DESC;

// 2. Top club-to-club transfer flows (number of transfers and total fee in EUR)
MATCH (from:Club)<-[:FROM]-(t:Transfer)-[:TO]->(to:Club)
WHERE from <> to AND t.transfer_fee > 0
RETURN from.name AS club_vendeur,
       to.name AS club_acheteur,
       count(t) AS nb_transferts,
       round(sum(t.transfer_fee)) AS montant_total_eur
ORDER BY montant_total_eur DESC
LIMIT 15;

// 3. Most expensive transfers in 2015-2018
MATCH (from:Club)<-[:FROM]-(t:Transfer)-[:TO]->(to:Club),
      (t)-[:OF]->(p:Player)
WHERE t.transfer_fee > 0
RETURN p.name AS joueur,
       from.name AS de,
       to.name AS vers,
       t.date AS date_transfert,
       t.transfer_fee AS montant_eur
ORDER BY t.transfer_fee DESC
LIMIT 15;

// 4. Former teammates linking a player to a target club
// Example params: {player_tm_id: 68290, club_tm_id: 583}  (Neymar -> PSG)
MATCH (p:Player {tm_id: $player_tm_id})-[r:TEAMMATE]-(mate:Player)-[pf:PLAYED_FOR]->(c:Club {club_tm_id: $club_tm_id})
WHERE p <> mate
RETURN mate.name AS intermediaire,
       r.shared_games AS matchs_ensemble,
       collect(DISTINCT pf.season) AS saisons_au_club,
       sum(pf.minutes) AS minutes_au_club
ORDER BY matchs_ensemble DESC, minutes_au_club DESC
LIMIT 15;

// 5. Shortest path between a player and a target club via transfers or teammates
// Example params: {player_tm_id: 28003, club_tm_id: 281}  (Messi -> Man City)
MATCH (p:Player {tm_id: $player_tm_id}), (c:Club {club_tm_id: $club_tm_id})
MATCH path = shortestPath((p)-[:TEAMMATE|PLAYED_FOR|OF|FROM|TO*..6]-(c))
RETURN [n IN nodes(path) | coalesce(n.name, n.transfer_key)] AS chemin,
       length(path) AS nb_sauts;

// 6. Transfer hubs: clubs with the highest total paid incoming + outgoing volume
MATCH (c:Club)<-[:FROM|TO]-(t:Transfer)
WHERE t.transfer_fee > 0
RETURN c.name AS club,
       c.domestic_competition_id AS ligue,
       count(t) AS nb_transferts_payants,
       round(sum(t.transfer_fee)) AS volume_total_eur
ORDER BY volume_total_eur DESC
LIMIT 15;
