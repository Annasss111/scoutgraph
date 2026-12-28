"""Match StatsBomb clubs and matches to Transfermarkt (club_map, match_map).

Reads StatsBomb matches from MongoDB (default collection: `matchs`, customizable via CLI)
and Transfermarkt clubs/games from `tm_clubs` and `tm_games`.
Writes idempotently via bulk_write + UpdateOne(..., upsert=True).

Usage (for Salma / testing):
  python scripts/match_clubs_games.py --dry-run
  python scripts/match_clubs_games.py --matchs-coll matchs
"""

from __future__ import annotations

import argparse
import json
import os
import re
import unicodedata
from datetime import datetime, timedelta, timezone
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass

try:
    from rapidfuzz import fuzz as _rf_fuzz
except ImportError:
    _rf_fuzz = None

try:
    from unidecode import unidecode as _unidecode
except ImportError:
    _unidecode = None

from pymongo import MongoClient, UpdateOne

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OVERRIDES = ROOT / "config" / "club_overrides.json"
TARGET_LEAGUES = {"ES1", "GB1", "IT1", "FR1"}

CLUB_STOPWORDS = {
    "fc", "cf", "sc", "ac", "as", "rc", "rcd", "ud", "cd", "sd", "sv",
    "afc", "ssc", "ss", "us", "ogc", "sm", "aj", "ea", "de", "la", "el", "los", "las", "calcio", "spa",
}


def strip_accents(text: str) -> str:
    if _unidecode is not None:
        return _unidecode(text)
    normalized = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in normalized if not unicodedata.combining(ch))


def normalize_name(text: str | None) -> str:
    if not text:
        return ""
    cleaned = strip_accents(str(text)).lower()
    cleaned = re.sub(r"[^a-z0-9\s]", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def normalize_club_name(text: str | None) -> str:
    tokens = [t for t in normalize_name(text).split() if t not in CLUB_STOPWORDS]
    return " ".join(tokens)


def similarity_ratio(a: str, b: str) -> float:
    """Return similarity in [0.0, 1.0], using rapidfuzz token_set_ratio if installed."""
    if not a or not b:
        return 0.0
    if _rf_fuzz is not None:
        return float(_rf_fuzz.token_set_ratio(a, b)) / 100.0
    sa, sb = set(a.split()), set(b.split())
    inter = " ".join(sorted(sa & sb))
    if inter:
        s1 = SequenceMatcher(None, inter, " ".join(sorted(sa))).ratio()
        s2 = SequenceMatcher(None, inter, " ".join(sorted(sb))).ratio()
        base = SequenceMatcher(None, a, b).ratio()
        return max(base, (s1 + s2) / 2.0)
    return SequenceMatcher(None, a, b).ratio()


def parse_match_date(value: Any) -> datetime | None:
    if isinstance(value, datetime):
        return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)
    if isinstance(value, str) and len(value.strip()) >= 10:
        try:
            return datetime.strptime(value.strip()[:10], "%Y-%m-%d").replace(tzinfo=timezone.utc)
        except ValueError:
            return None
    return None


def load_overrides(path: Path) -> dict[str, int]:
    if not path.exists():
        return {}
    raw = json.loads(path.read_text(encoding="utf-8"))
    return {normalize_name(k): int(v) for k, v in raw.items() if not k.startswith("_")}


def match_club(
    sb_club_id: int,
    sb_club_name: str,
    tm_clubs: list[dict[str, Any]],
    tm_by_id: dict[int, dict[str, Any]],
    overrides: dict[str, int],
    min_score: float = 0.80,
) -> dict[str, Any]:
    """Match a single StatsBomb club to Transfermarkt using override -> exact -> fuzzy."""
    norm_raw = normalize_name(sb_club_name)
    norm_core = normalize_club_name(sb_club_name)

    # 1. Manual override
    override_id = overrides.get(norm_raw) or overrides.get(norm_core)
    if override_id is not None and override_id in tm_by_id:
        tm = tm_by_id[override_id]
        return {
            "club_sb_id": sb_club_id,
            "club_sb_name": sb_club_name,
            "club_tm_id": override_id,
            "club_tm_name": tm.get("name"),
            "competition_id": tm.get("domestic_competition_id"),
            "method": "manual_override",
            "confidence": 1.0,
            "status": "matched",
            "unmatched_reason": None,
        }

    # 2. Exact normalized name (full or stripped stopwords)
    for tm in tm_clubs:
        if tm["_norm_raw"] == norm_raw or (norm_core and tm["_norm_core"] == norm_core):
            return {
                "club_sb_id": sb_club_id,
                "club_sb_name": sb_club_name,
                "club_tm_id": tm["club_tm_id"],
                "club_tm_name": tm.get("name"),
                "competition_id": tm.get("domestic_competition_id"),
                "method": "exact_club_name",
                "confidence": 1.0,
                "status": "matched",
                "unmatched_reason": None,
            }

    # 3. Fuzzy match fallback
    scored = []
    for tm in tm_clubs:
        score = max(
            similarity_ratio(norm_raw, tm["_norm_raw"]),
            similarity_ratio(norm_core, tm["_norm_core"]),
        )
        scored.append((score, tm))
    scored.sort(key=lambda x: x[0], reverse=True)

    if scored and scored[0][0] >= min_score:
        best_score, best_tm = scored[0]
        return {
            "club_sb_id": sb_club_id,
            "club_sb_name": sb_club_name,
            "club_tm_id": best_tm["club_tm_id"],
            "club_tm_name": best_tm.get("name"),
            "competition_id": best_tm.get("domestic_competition_id"),
            "method": "fuzzy_club_name",
            "confidence": round(best_score, 4),
            "status": "matched",
            "unmatched_reason": None,
        }

    return {
        "club_sb_id": sb_club_id,
        "club_sb_name": sb_club_name,
        "club_tm_id": None,
        "club_tm_name": None,
        "competition_id": None,
        "method": "none",
        "confidence": round(scored[0][0], 4) if scored else 0.0,
        "status": "unmatched",
        "unmatched_reason": "score_insuffisant",
    }


def match_game(
    sb_match: dict[str, Any],
    club_lookup: dict[int, int | None],
    tm_games_by_pair: dict[tuple[int, int], list[dict[str, Any]]],
    date_tolerance_days: int = 1,
) -> dict[str, Any]:
    """Match a StatsBomb match to Transfermarkt by (home_club_tm_id, away_club_tm_id, date +- 1d)."""
    match_id = sb_match.get("match_id")
    home_sb = sb_match.get("home_team_id")
    away_sb = sb_match.get("away_team_id")
    dt = parse_match_date(sb_match.get("match_date"))

    home_tm = club_lookup.get(home_sb)
    away_tm = club_lookup.get(away_sb)

    base = {
        "sb_match_id": match_id,
        "match_date": dt,
        "competition": sb_match.get("competition"),
        "season": sb_match.get("season"),
        "home_club_sb_id": home_sb,
        "away_club_sb_id": away_sb,
        "home_club_tm_id": home_tm,
        "away_club_tm_id": away_tm,
    }

    if home_tm is None or away_tm is None:
        return {**base, "tm_game_id": None, "date_diff_days": None, "status": "unmatched", "unmatched_reason": "club_non_mappe"}
    if dt is None:
        return {**base, "tm_game_id": None, "date_diff_days": None, "status": "unmatched", "unmatched_reason": "date_manquante"}

    candidates = tm_games_by_pair.get((home_tm, away_tm), [])
    best_game = None
    best_diff = timedelta(days=date_tolerance_days + 1)
    for g in candidates:
        gdt = parse_match_date(g.get("date"))
        if gdt is None:
            continue
        diff = abs(gdt - dt)
        if diff <= timedelta(days=date_tolerance_days) and diff < best_diff:
            best_diff = diff
            best_game = g

    if best_game is not None:
        return {
            **base,
            "tm_game_id": best_game["tm_game_id"],
            "date_diff_days": best_diff.days,
            "status": "matched",
            "unmatched_reason": None,
        }
    return {**base, "tm_game_id": None, "date_diff_days": None, "status": "unmatched", "unmatched_reason": "match_introuvable"}


def upsert_docs(collection: Any, key_field: str, docs: list[dict[str, Any]]) -> None:
    if not docs:
        return
    ops = [UpdateOne({key_field: d[key_field]}, {"$set": d}, upsert=True) for d in docs]
    collection.bulk_write(ops, ordered=False)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Match StatsBomb clubs & matches to Transfermarkt.")
    parser.add_argument("--mongo-uri", default=os.environ.get("MONGO_URI", "mongodb://localhost:27017"))
    parser.add_argument("--db", default=os.environ.get("MONGO_DB", "scoutgraph"))
    parser.add_argument("--matchs-coll", default="matchs")
    parser.add_argument("--overrides", type=Path, default=DEFAULT_OVERRIDES)
    parser.add_argument("--min-club-score", type=float, default=0.80)
    parser.add_argument("--date-tolerance-days", type=int, default=1)
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    client = MongoClient(args.mongo_uri, serverSelectionTimeoutMS=5000)
    client.admin.command("ping")
    db = client[args.db]

    if args.matchs_coll not in db.list_collection_names():
        raise SystemExit(
            f"Collection '{args.matchs_coll}' not found in DB '{args.db}'. "
            "Ask Salma to load StatsBomb matches first (or pass --matchs-coll)."
        )

    overrides = load_overrides(args.overrides)
    tm_clubs = []
    tm_by_id: dict[int, dict[str, Any]] = {}
    for doc in db.tm_clubs.find(
        {"domestic_competition_id": {"$in": list(TARGET_LEAGUES)}},
        {"_id": 0, "club_tm_id": 1, "name": 1, "domestic_competition_id": 1},
    ):
        doc["_norm_raw"] = normalize_name(doc.get("name"))
        doc["_norm_core"] = normalize_club_name(doc.get("name"))
        tm_clubs.append(doc)
        tm_by_id[doc["club_tm_id"]] = doc

    sb_matches = list(db[args.matchs_coll].find({}, {"_id": 0}))
    sb_clubs_map: dict[int, str] = {}
    for m in sb_matches:
        if m.get("home_team_id") is not None and m.get("home_team_name"):
            sb_clubs_map[int(m["home_team_id"])] = str(m["home_team_name"])
        if m.get("away_team_id") is not None and m.get("away_team_name"):
            sb_clubs_map[int(m["away_team_id"])] = str(m["away_team_name"])

    club_docs = [
        match_club(cid, cname, tm_clubs, tm_by_id, overrides, min_score=args.min_club_score)
        for cid, cname in sorted(sb_clubs_map.items())
    ]
    club_lookup = {d["club_sb_id"]: d["club_tm_id"] for d in club_docs}

    tm_games_by_pair: dict[tuple[int, int], list[dict[str, Any]]] = {}
    for g in db.tm_games.find(
        {},
        {"_id": 0, "tm_game_id": 1, "home_club_id": 1, "away_club_id": 1, "date": 1},
    ):
        pair = (g.get("home_club_id"), g.get("away_club_id"))
        if None not in pair:
            tm_games_by_pair.setdefault(pair, []).append(g)

    match_docs = [
        match_game(m, club_lookup, tm_games_by_pair, date_tolerance_days=args.date_tolerance_days)
        for m in sb_matches
    ]

    clubs_ok = sum(1 for d in club_docs if d["status"] == "matched")
    games_ok = sum(1 for d in match_docs if d["status"] == "matched")
    print(f"Clubs matched   : {clubs_ok}/{len(club_docs)}")
    print(f"Matches matched : {games_ok}/{len(match_docs)}")

    if args.dry_run:
        print("DRY-RUN complete (MongoDB not modified).")
    else:
        db.club_map.create_index("club_sb_id", unique=True)
        db.match_map.create_index("sb_match_id", unique=True)
        upsert_docs(db.club_map, "club_sb_id", club_docs)
        upsert_docs(db.match_map, "sb_match_id", match_docs)
        print(
            f"Saved: club_map={db.club_map.count_documents({})}, "
            f"match_map={db.match_map.count_documents({})}"
        )

    client.close()


if __name__ == "__main__":
    main()
