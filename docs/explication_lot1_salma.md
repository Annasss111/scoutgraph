# Lot 1 — Données & Performance (Salma)

## 1. Lancer MongoDB + App + Chargement automatique
```bash
docker compose up -d
```
* **Aucun `.env` requis** pour Docker (tout est déjà configuré dans `docker-compose.yml`).
* Si vous lancez des scripts Python **en dehors de Docker**, créez un `.env` avec :
  `MONGO_URI=mongodb://localhost:27017/?directConnection=true` et `MONGO_DB=scoutgraph`.
* App Streamlit : `http://localhost:8501` (`Home.py` relie `performance.py` et `transferts.py`).

*(Par défaut `docker-compose.yml` charge **La Liga = 380 matchs** pour tester vite. Pour charger les **4 championnats = 1 517 matchs**, supprimez `SB_LEAGUE: "La Liga"` et lancez `docker compose run --rm etl python scripts/run_lot1_pipeline.py --force`.)*

## 2. Scripts du Lot 1
* `scripts/load_statsbomb.py` : charge `matches`, `lineups`, `events` (idempotent, 0 doublon).
* `scripts/build_player_season_and_passes.py` : génère `player_season` (stats/90 min) et `pass_edges` (`$merge`).
* `scripts/setup_validation_and_indexes.py` : validation `$jsonSchema` + index + mesures `explain()`.
* `scripts/compute_league_summary.py` : `$unwind`, `$lookup`, `$out` (`league_summary`) et `$facet`.
* `scripts/run_lot1_pipeline.py` : lance tout le pipeline automatiquement via le service `etl`.

## 3. Notes pour l'équipe
* **Contrats complets :** voir `docs/data_contracts.md`.
* **Sahar :** `pass_edges` est prêt et MongoDB tourne déjà en **Replica Set (`rs0`)** pour les Change Streams.
```

