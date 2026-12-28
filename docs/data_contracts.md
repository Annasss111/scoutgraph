# Contrats de données — ScoutGraph

Document de référence pour figer les noms exacts des champs des collections partagées entre **Salma**, **Ghaith**, **Sahar** et **Anas**.

> **Convention globale d'identifiants**
> - Joueur StatsBomb : `sb_id` · Club StatsBomb : `club_sb_id`
> - Joueur Transfermarkt : `tm_id` · Club Transfermarkt : `club_tm_id`

---

## 1. `player_map` (Ghaith → Anas & équipe)

Relie chaque joueur StatsBomb à son identifiant Transfermarkt sur une saison donnée.

| Champ | Type | Description |
| :--- | :--- | :--- |
| `sb_id` | `int` | Identifiant joueur StatsBomb |
| `tm_id` | `int \| null` | Identifiant joueur Transfermarkt (`null` si non relié) |
| `sb_name` | `str` | Nom tel qu'écrit dans StatsBomb |
| `tm_name` | `str \| null` | Nom tel qu'écrit dans Transfermarkt |
| `club_sb_id` | `int` | Identifiant club StatsBomb |
| `club_tm_id` | `int \| null` | Identifiant club Transfermarkt |
| `season` | `str` | Saison (ex. `"2015/2016"`) |
| `method` | `str` | Méthode de rapprochement (ex. `exact_club_name`, `fuzzy_token_club_nat`) |
| `confidence` | `float` | Score de confiance entre `0.0` et `1.0` |
| `status` | `str` | `"matched"` ou `"unmatched"` |
| `unmatched_reason` | `str \| null` | Obligatoire si `status == "unmatched"` (ex. `homonymie_ambigue`, `absent_transfermarkt`, `surnom_non_resolu`) |
| `minutes_sb` | `float` | Minutes jouées dans StatsBomb sur la saison |

---

## 2. `player_season` (Salma → Ghaith / Sahar / Anas)

Statistiques saison 2015/2016 par joueur et par club (clé unique `(sb_id, club_sb_id, season)`).

| Champ | Type | Description |
| :--- | :--- | :--- |
| `sb_id` | `int` | Identifiant joueur StatsBomb |
| `sb_name` | `str` | Nom complet StatsBomb |
| `player_nickname` | `str \| null` | Surnom StatsBomb (utile pour le rapprochement) |
| `country` | `str \| null` | Nationalité StatsBomb |
| `club_sb_id` | `int` | Identifiant club StatsBomb |
| `club_name` | `str` | Nom du club |
| `competition_id` | `int` | Identifiant compétition StatsBomb |
| `competition` | `str` | Nom du championnat (`La Liga`, `Premier League`, `Serie A`, `Ligue 1`) |
| `season` | `str` | Saison (`"2015/2016"`) |
| `minutes_sb` | `float` | Minutes jouées calculées depuis `lineups` et `events` |
| `position` | `str \| null` | Poste principal (poste avec le plus de minutes) |
| `matches_played` | `int` | Nombre de matchs joués |
| `goals`, `assists`, `shots`, `xg` | `int / float` | Totaux bruts sur la saison |
| `passes_attempted`, `passes_completed`, `pass_accuracy_pct`, `key_passes`, `tackles_won`, `interceptions`, `dribbles_completed` | `int / float` | Totaux bruts passes et actions |
| `goals_per90`, `assists_per90`, `shots_per90`, `xg_per90`, `passes_per90`, `key_passes_per90`, `tackles_per90`, `interceptions_per90`, `dribbles_per90` | `float` | Statistiques normalisées par 90 minutes |

---

## 3. `pass_edges` (Salma → Sahar)

Arêtes de passes réussies agrégées (clé unique `(from_sb_id, to_sb_id, club_sb_id, season)`).

| Champ | Type | Description |
| :--- | :--- | :--- |
| `from_sb_id` | `int` | Identifiant StatsBomb du passeur |
| `from_sb_name` | `str` | Nom du passeur |
| `to_sb_id` | `int` | Identifiant StatsBomb du receveur |
| `to_sb_name` | `str` | Nom du receveur |
| `club_sb_id` | `int` | Identifiant club StatsBomb |
| `club_name` | `str` | Nom du club |
| `competition_id` | `int` | Identifiant compétition StatsBomb |
| `competition` | `str` | Nom du championnat |
| `season` | `str` | Saison (`"2015/2016"`) |
| `passes_count` | `int` | Nombre de passes réussies entre le passeur et le receveur |

---

## 3 bis. `matches`, `lineups`, `events`, `league_summary` (Salma)

- **`matches`** *(clé `match_id`)* : `match_id`, `match_date`, `competition_id`, `competition`, `season`, `home_team_id`, `home_team_name`, `away_team_id`, `away_team_name`, `home_score`, `away_score`, `home_team`, `away_team`.  
  *(Note pour `scripts/match_clubs_games.py` : utiliser `--matchs-coll matches`).*
- **`lineups`** *(clé `(match_id, team_id)`)* : `match_id`, `competition_id`, `season`, `team_id`, `team_name`, `lineup: [{player_id, player_name, player_nickname, jersey_number, country, positions, cards}]`.
- **`events`** *(clé `event_id`)* : événements StatsBomb bruts enrichis avec `event_id`, `match_id`, `competition_id`, `season`.
- **`league_summary`** : synthèse par championnat et poste générée via `$group` + `$out`.
---


## 4. Collections Transfermarkt (`tm_*`, gérées par Ghaith)

Alignées sur la même convention `tm_id` / `club_tm_id` :

| Collection | Clé unique d'upsert | Champs clés |
| :--- | :--- | :--- |
| `tm_clubs` | `club_tm_id` | `club_tm_id`, `name`, `domestic_competition_id` |
| `tm_players` | `tm_id` | `tm_id`, `name`, `club_tm_id`, `current_club_domestic_competition_id`, `date_of_birth`, `position`, `country_of_citizenship` |
| `tm_valuations` | `(tm_id, date)` | `tm_id`, `date` (BSON Date), `market_value_in_eur`, `club_tm_id`, `competition_id` |
| `tm_transfers` | `(tm_id, transfer_date, from_club_id, to_club_id)` | `tm_id`, `transfer_date` (BSON Date), `transfer_season`, `from_club_id`, `to_club_id`, `transfer_fee`, `market_value_in_eur` |
| `tm_games` | `tm_game_id` | `tm_game_id`, `competition_id`, `season`, `date` (BSON Date), `home_club_id`, `away_club_id` |
| `tm_appearances` | `appearance_id` | `appearance_id`, `tm_game_id`, `tm_id`, `club_tm_id`, `competition_id`, `date` (BSON Date), `minutes_played`, `goals`, `assists` |
