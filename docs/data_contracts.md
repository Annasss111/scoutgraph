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

---

## 5. Collections du lot 4 (Anas)

### `player_value` (base principale, clé unique `(sb_id, season)`)

Écrite par `python -m lot4.model` : 1 255 joueurs de champ à 900 minutes ou plus, une ligne par joueur, clubs regroupés.

| Champ | Type | Description |
| :--- | :--- | :--- |
| `sb_id`, `tm_id` | `int` | Identifiants StatsBomb et Transfermarkt |
| `season` | `str` | `"2015/2016"` |
| `nom`, `poste`, `club_name`, `competition` | `str` | Poste parmi six ; club et championnat : ceux du plus grand nombre de minutes |
| `clubs` | `list` | Un objet par club : `club_sb_id`, `club_name`, `competition`, `minutes`, `dernier_match` (texte `AAAA-MM-JJ`) |
| `age`, `age_revolu` | `float`, `int` | Âge au 30/06/2016 |
| `minutes` | `float` | Minutes de la saison, tous clubs |
| `valeur_reelle_eur`, `date_valeur` | `int`, `date` | Dernière valeur Transfermarkt au 30/06/2016 |
| `valeur_estimee_eur`, `estimee_basse_eur`, `estimee_haute_eur` | `int` | Estimation hors échantillon et fourchette (percentiles 10 et 90 des erreurs) |
| `ecart_log`, `rang` | `float`, `int` | log(estimée) - log(réelle) ; rang 1 = écart le plus élevé |
| `sous_evalue` | `bool` | Parmi les 20 % d'écarts les plus élevés |
| `confirme_sans_equipe` | `bool` | Aussi parmi les 20 % sans les points par match de l'équipe (M2) |
| `ecart_log_m0`, `rang_m0`, `ecart_log_m2`, `rang_m2` | `float`, `int` | Mêmes mesures pour les modèles M0 et M2 |
| `stats` | `object` | 12 mesures : 9 par 90 minutes, précision des passes, PageRank et intermédiarité relatifs à l'équipe |
| `historique` | `list` | Valeurs jusqu'au 30/06/2016 : `date`, `valeur_eur` |
| `a_posteriori` | `object` | Valeurs de l'été 2016 et de juin 2018. Contrôle et affichage seulement, **jamais une variable du modèle** |
| `version_modele` | `str` | `"M3 boosting v1"` |

### `scoutgraph_search.player_profile` (service de recherche séparé, port 27018)

Écrite par `python -m lot4.profils` à partir de `player_value`. Aucune donnée de cette base n'est unique : elle peut être reconstruite.

| Champ | Type | Description |
| :--- | :--- | :--- |
| `sb_id`, `season`, `nom`, `poste` | `int`, `str` | Joueur |
| `vecteur` | `list` de 12 `float` | Mesures de `stats`, centrées et réduites par poste |
| `valeur_2016_eur`, `age_revolu`, `championnats` | `int`, `int`, `list` | Filtres de la recherche |
| `empreinte` | `str` | Empreinte de `player_value` : la page ignore des profils périmés |

Index : `profil_cosinus` (`vectorSearch`, 12 dimensions, cosinus, filtres sur `sb_id`, `poste`, `valeur_2016_eur`, `age_revolu`, `championnats`).

### Modification d'une collection partagée

`python -m lot4.corrections` modifie deux lignes de `player_map` (`method = "correction_lot4"`). À relancer après `build_player_map.py`.

L'assistant n'écrit dans aucune base.
