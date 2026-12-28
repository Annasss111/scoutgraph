"""Chargement idempotent des donnees StatsBomb Open Data (2015/2016) dans MongoDB.

Usage:
  python scripts/load_statsbomb.py --league "La Liga" --limit 10
  python scripts/load_statsbomb.py --league "La Liga"
  python scripts/load_statsbomb.py
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import requests
from dotenv import load_dotenv
from pymongo import MongoClient, UpdateOne

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

BASE_URL = "https://raw.githubusercontent.com/hudl/open-data/master/data"
TARGET_SEASON = "2015/2016"
TARGET_COMPETITIONS = {"La Liga", "Premier League", "Serie A", "Ligue 1"}


def get_data_dir() -> Path:
    data_dir = Path(os.environ.get("STATSBOMB_DATA_DIR", str(ROOT / "data" / "statsbomb")))
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir


def fetch_json(rel_path: str, data_dir: Path) -> list | dict:
    local_file = data_dir / rel_path
    if local_file.exists():
        with local_file.open("r", encoding="utf-8") as f:
            return json.load(f)

    local_file.parent.mkdir(parents=True, exist_ok=True)
    url = f"{BASE_URL}/{rel_path}"
    resp = requests.get(url, timeout=60)
    resp.raise_for_status()
    data = resp.json()
    with local_file.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    return data


def ensure_unique_keys(db) -> None:
    """Index uniques indispensables pour l'idempotence (ET2) et la vitesse d'upsert."""
    db.matches.create_index("match_id", unique=True)
    db.lineups.create_index([("match_id", 1), ("team_id", 1)], unique=True)
    db.events.create_index("event_id", unique=True)


def build_match_doc(m: dict) -> dict:
    comp = m["competition"]
    season = m["season"]
    home = m["home_team"]
    away = m["away_team"]
    return {
        "match_id": m["match_id"],
        "match_date": m["match_date"],
        "kick_off": m.get("kick_off"),
        "match_week": m.get("match_week"),
        "competition_id": comp["competition_id"],
        "competition": comp["competition_name"],
        "country": comp.get("country_name"),
        "season_id": season["season_id"],
        "season": season["season_name"],
        # Champs plats pratiques pour Ghaith (Lot 2)
        "home_team_id": home["home_team_id"],
        "home_team_name": home["home_team_name"],
        "away_team_id": away["away_team_id"],
        "away_team_name": away["away_team_name"],
        "home_score": m["home_score"],
        "away_score": m["away_score"],
        # Objets imbriques conformes a la section 5.1 du cahier des charges
        "home_team": {
            "team_id": home["home_team_id"],
            "team_name": home["home_team_name"],
            "score": m["home_score"],
        },
        "away_team": {
            "team_id": away["away_team_id"],
            "team_name": away["away_team_name"],
            "score": m["away_score"],
        },
    }


def build_lineup_docs(match_id: int, comp_id: int, season_name: str, raw_lineups: list[dict]) -> list[dict]:
    docs = []
    for team in raw_lineups:
        players = []
        for p in team.get("lineup", []):
            country_obj = p.get("country") or {}
            players.append(
                {
                    "player_id": p["player_id"],
                    "player_name": p["player_name"],
                    "player_nickname": p.get("player_nickname"),
                    "jersey_number": p.get("jersey_number"),
                    "country": country_obj.get("name"),
                    "positions": p.get("positions", []),
                    "cards": p.get("cards", []),
                }
            )
        docs.append(
            {
                "match_id": match_id,
                "competition_id": comp_id,
                "season": season_name,
                "team_id": team["team_id"],
                "team_name": team["team_name"],
                "lineup": players,
            }
        )
    return docs


def main() -> None:
    parser = argparse.ArgumentParser(description="Charge StatsBomb 2015/2016 dans MongoDB")
    parser.add_argument("--league", type=str, default=None, help='Ex: "La Liga"')
    parser.add_argument("--limit", type=int, default=None, help="Nombre max de matchs a charger")
    args = parser.parse_args()

    mongo_uri = os.environ.get("MONGO_URI", "mongodb://localhost:27017/?directConnection=true")
    mongo_db = os.environ.get("MONGO_DB", "scoutgraph")
    db = MongoClient(mongo_uri)[mongo_db]
    ensure_unique_keys(db)

    data_dir = get_data_dir()
    print(f"Dossier cache local : {data_dir}")

    competitions = fetch_json("competitions.json", data_dir)
    selected_comps = [
        c
        for c in competitions
        if c["season_name"] == TARGET_SEASON
        and c["competition_name"] in TARGET_COMPETITIONS
        and (args.league is None or c["competition_name"] == args.league)
    ]

    if not selected_comps:
        raise RuntimeError(f"Aucune competition trouvee pour league={args.league} et season={TARGET_SEASON}")

    all_matches = []
    for c in selected_comps:
        comp_id = c["competition_id"]
        season_id = c["season_id"]
        matches = fetch_json(f"matches/{comp_id}/{season_id}.json", data_dir)
        print(f"  - {c['competition_name']} ({TARGET_SEASON}) : {len(matches)} matchs trouves")
        all_matches.extend(matches)

    if args.limit is not None:
        all_matches = all_matches[: args.limit]

    print(f"\nChargement de {len(all_matches)} matchs dans MongoDB ({mongo_db})...")

    before_counts = {
        "matches": db.matches.count_documents({}),
        "lineups": db.lineups.count_documents({}),
        "events": db.events.count_documents({}),
    }

    match_ops = []
    lineup_ops = []
    event_ops = []

    for idx, m in enumerate(all_matches, start=1):
        match_id = m["match_id"]
        comp_id = m["competition"]["competition_id"]
        season_name = m["season"]["season_name"]

        match_ops.append(
            UpdateOne({"match_id": match_id}, {"$set": build_match_doc(m)}, upsert=True)
        )

        raw_lineups = fetch_json(f"lineups/{match_id}.json", data_dir)
        for ldoc in build_lineup_docs(match_id, comp_id, season_name, raw_lineups):
            lineup_ops.append(
                UpdateOne(
                    {"match_id": ldoc["match_id"], "team_id": ldoc["team_id"]},
                    {"$set": ldoc},
                    upsert=True,
                )
            )

        raw_events = fetch_json(f"events/{match_id}.json", data_dir)
        for ev in raw_events:
            ev_doc = dict(ev)
            ev_doc["event_id"] = ev["id"]
            ev_doc["match_id"] = match_id
            ev_doc["competition_id"] = comp_id
            ev_doc["season"] = season_name
            event_ops.append(
                UpdateOne({"event_id": ev_doc["event_id"]}, {"$set": ev_doc}, upsert=True)
            )

        if len(event_ops) >= 5000:
            db.events.bulk_write(event_ops, ordered=False)
            event_ops.clear()

        if idx % 10 == 0 or idx == len(all_matches):
            print(f"  Progression : {idx}/{len(all_matches)} matchs traites")

    if match_ops:
        db.matches.bulk_write(match_ops, ordered=False)
    if lineup_ops:
        db.lineups.bulk_write(lineup_ops, ordered=False)
    if event_ops:
        db.events.bulk_write(event_ops, ordered=False)

    after_counts = {
        "matches": db.matches.count_documents({}),
        "lineups": db.lineups.count_documents({}),
        "events": db.events.count_documents({}),
    }

    print("\n--- Resume MongoDB ---")
    for col in ("matches", "lineups", "events"):
        added = after_counts[col] - before_counts[col]
        print(f"  {col:8s} : {after_counts[col]:,} documents (ajoutes : +{added:,})")


if __name__ == "__main__":
    main()