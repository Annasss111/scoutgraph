"""Orchestrateur automatique du Lot 1 (chargement -> agregation -> validation/index).

Si la collection player_season contient deja des donnees, ne relance pas
le chargement sauf si --force est passe (pratique pour docker compose up).
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

from dotenv import load_dotenv
from pymongo import MongoClient

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")


def run_step(cmd: list[str]) -> None:
    print(f"\n>>> Execution : {' '.join(cmd)}", flush=True)
    subprocess.run(cmd, cwd=str(ROOT), check=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Pipeline automatique Lot 1")
    parser.add_argument("--force", action="store_true", help="Forcer la re-execution meme si la base est deja remplie")
    args = parser.parse_args()

    mongo_uri = os.environ.get("MONGO_URI", "mongodb://localhost:27017/?directConnection=true")
    mongo_db = os.environ.get("MONGO_DB", "scoutgraph")
    db = MongoClient(mongo_uri, serverSelectionTimeoutMS=5000)[mongo_db]

    n_matches = db.matches.count_documents({})
    n_players = db.player_season.count_documents({})

    if not args.force and n_matches > 0 and n_players > 0:
        print(
            f"Base '{mongo_db}' deja initialisee ({n_matches} matchs, {n_players} joueurs). "
            "Utilisez --force pour relancer le pipeline."
        )
        return

    load_cmd = [sys.executable, "scripts/load_statsbomb.py"]
    sb_league = os.environ.get("SB_LEAGUE", "").strip()
    sb_limit = os.environ.get("SB_LIMIT", "").strip()
    if sb_league:
        load_cmd.extend(["--league", sb_league])
    if sb_limit:
        load_cmd.extend(["--limit", sb_limit])

    run_step(load_cmd)
    run_step([sys.executable, "scripts/build_player_season_and_passes.py"])
    run_step([sys.executable, "scripts/setup_validation_and_indexes.py"])
    run_step([sys.executable, "scripts/compute_league_summary.py"])
    print("\nPipeline Lot 1 termine avec succes !")


if __name__ == "__main__":
    main()