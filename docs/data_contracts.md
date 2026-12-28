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

*À figer avec Salma, Sahar et Anas (champs de performance saison par joueur, clé `(sb_id, club_sb_id, season)`).*

| Champ | Type | Description |
| :--- | :--- | :--- |
| `sb_id` | `int` | Identifiant joueur StatsBomb |
| `club_sb_id` | `int` | Identifiant club StatsBomb |
| `season` | `str` | Saison (ex. `"2015/2016"`) |
| `...` | `...` | *À compléter avec Salma* |

---

## 3. `pass_edges` (Salma → Sahar)

*À figer avec Salma et Sahar (arêtes de passes agrégées pour le graphe Neo4j).*

| Champ | Type | Description |
| :--- | :--- | :--- |
| `from_sb_id` | `int` | Passeur (à confirmer avec Salma/Sahar) |
| `to_sb_id` | `int` | Receveur (à confirmer avec Salma/Sahar) |
| `...` | `...` | *À compléter avec Salma et Sahar* |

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
