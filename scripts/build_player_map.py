"""Entity resolution pipeline: StatsBomb -> Transfermarkt player_map (MongoDB).

Matches each StatsBomb player to their Transfermarkt tm_id **within the same club**
using a cascade:
  1. exact_club_name       (normalized full name == Transfermarkt name)
  2. exact_nickname_club   (normalized player_nickname == Transfermarkt name)
  3. fuzzy_token_club_nat  (fuzzy similarity + nationality bonus + minutes closeness)
  4. unmatched             (mandatory explicit unmatched_reason)

Prioritizes players with minutes_sb > 900 first.
Schema follows docs/data_contracts.md exactly.
"""

from __future__ import annotations

import argparse
import os
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass

from pymongo import MongoClient, UpdateOne

# Allow importing normalization helpers from sibling script.
SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from match_clubs_games import normalize_name, similarity_ratio

PRIORITY_MINUTES_THRESHOLD = 900.0


def match_player_in_club(
    sb_player: dict[str, Any],
    candidates: list[dict[str, Any]],
    club_tm_id: int | None,
    *,
    fuzzy_threshold: float = 0.80,
    ambiguity_margin: float = 0.04,
) -> dict[str, Any]:
    """Match a single StatsBomb player against Transfermarkt candidates from the same club."""
    sb_id = int(sb_player["sb_id"])
    sb_name = str(sb_player.get("sb_name") or "")
    sb_nick = str(sb_player.get("player_nickname") or "").strip() or None
    sb_nat = normalize_name(sb_player.get("country"))
    club_sb_id = sb_player.get("club_sb_id")
    competition = sb_player.get("competition")
    season = sb_player.get("season", "2015/2016")
    minutes_sb = float(sb_player.get("minutes_sb") or 0.0)
    priority_tier = "high" if minutes_sb >= PRIORITY_MINUTES_THRESHOLD else "low"

    base = {
        "sb_id": sb_id,
        "sb_name": sb_name,
        "club_sb_id": club_sb_id,
        "club_tm_id": club_tm_id,
        "competition": competition,
        "season": season,
        "minutes_sb": minutes_sb,
        "priority_tier": priority_tier,
        "manual_check": None,
    }

    if club_tm_id is None:
        return {
            **base,
            "tm_id": None,
            "tm_name": None,
            "method": "none",
            "confidence": 0.0,
            "status": "unmatched",
            "unmatched_reason": "club_non_mappe",
        }

    if not candidates:
        return {
            **base,
            "tm_id": None,
            "tm_name": None,
            "method": "none",
            "confidence": 0.0,
            "status": "unmatched",
            "unmatched_reason": "absent_transfermarkt",
        }

    norm_sb = normalize_name(sb_name)
    norm_nick = normalize_name(sb_nick) if sb_nick else ""

    # 1. Exact normalized full name inside club
    exact_hits = [c for c in candidates if c["_norm_name"] == norm_sb]
    if len(exact_hits) == 1:
        tm = exact_hits[0]
        return {
            **base,
            "tm_id": int(tm["tm_id"]),
            "tm_name": tm.get("name"),
            "method": "exact_club_name",
            "confidence": 1.0,
            "status": "matched",
            "unmatched_reason": None,
        }
    if len(exact_hits) > 1:
        # Break homonym tie using nationality and minutes closeness
        best_tie = _pick_tiebreak(exact_hits, sb_nat, minutes_sb)
        if best_tie is not None:
            return {
                **base,
                "tm_id": int(best_tie["tm_id"]),
                "tm_name": best_tie.get("name"),
                "method": "exact_club_name_tiebreak",
                "confidence": 0.97,
                "status": "matched",
                "unmatched_reason": None,
            }
        return {
            **base,
            "tm_id": None,
            "tm_name": None,
            "method": "exact_club_name",
            "confidence": 0.0,
            "status": "unmatched",
            "unmatched_reason": "homonymie_ambigue",
        }

    # 2. Exact nickname inside club (e.g. "Javier Hernández Balcázar" -> "Chicharito")
    if norm_nick:
        nick_hits = [c for c in candidates if c["_norm_name"] == norm_nick]
        if len(nick_hits) == 1:
            tm = nick_hits[0]
            return {
                **base,
                "tm_id": int(tm["tm_id"]),
                "tm_name": tm.get("name"),
                "method": "exact_nickname_club",
                "confidence": 0.98,
                "status": "matched",
                "unmatched_reason": None,
            }

    # 3. Cascaded fuzzy score: name/nickname similarity + nationality bonus + minutes closeness
    scored: list[tuple[float, dict[str, Any]]] = []
    for c in candidates:
        sim = similarity_ratio(norm_sb, c["_norm_name"])
        if norm_nick:
            sim = max(sim, similarity_ratio(norm_nick, c["_norm_name"]))

        nat_bonus = 0.0
        if sb_nat and c["_norm_nat"] and sb_nat == c["_norm_nat"]:
            nat_bonus = 0.05

        mins_bonus = 0.0
        tm_mins = float(c.get("minutes_tm") or 0.0)
        if minutes_sb > 0 and tm_mins > 0:
            ratio = min(minutes_sb, tm_mins) / max(minutes_sb, tm_mins)
            if ratio >= 0.7:
                mins_bonus = 0.04

        total_score = min(1.0, sim + nat_bonus + mins_bonus)
        scored.append((total_score, c))

    scored.sort(key=lambda x: x[0], reverse=True)
    best_score, best_tm = scored[0]
    second_score = scored[1][0] if len(scored) > 1 else 0.0

    if best_score >= fuzzy_threshold:
        if len(scored) > 1 and (best_score - second_score) < ambiguity_margin and second_score >= fuzzy_threshold:
            return {
                **base,
                "tm_id": None,
                "tm_name": None,
                "method": "fuzzy_token_club_nat",
                "confidence": round(best_score, 4),
                "status": "unmatched",
                "unmatched_reason": "homonymie_ambigue",
            }
        return {
            **base,
            "tm_id": int(best_tm["tm_id"]),
            "tm_name": best_tm.get("name"),
            "method": "fuzzy_token_club_nat",
            "confidence": round(best_score, 4),
            "status": "matched",
            "unmatched_reason": None,
        }

    # 4. Unmatched with explicit reason
    if sb_nick:
        reason = "surnom_non_resolu"
    elif minutes_sb < 180:
        reason = "minutes_insuffisantes"
    else:
        reason = "absent_transfermarkt"

    return {
        **base,
        "tm_id": None,
        "tm_name": None,
        "method": "none",
        "confidence": round(best_score, 4),
        "status": "unmatched",
        "unmatched_reason": reason,
    }


def _pick_tiebreak(
    hits: list[dict[str, Any]],
    sb_nat: str,
    minutes_sb: float,
) -> dict[str, Any] | None:
    if sb_nat:
        nat_hits = [h for h in hits if h["_norm_nat"] == sb_nat]
        if len(nat_hits) == 1:
            return nat_hits[0]
    if minutes_sb > 0:
        by_mins = sorted(hits, key=lambda h: abs(float(h.get("minutes_tm") or 0.0) - minutes_sb))
        if len(by_mins) >= 2:
            d0 = abs(float(by_mins[0].get("minutes_tm") or 0.0) - minutes_sb)
            d1 = abs(float(by_mins[1].get("minutes_tm") or 0.0) - minutes_sb)
            if d0 < d1 * 0.5:
                return by_mins[0]
    return None


def load_tm_club_rosters(db: Any) -> dict[int, list[dict[str, Any]]]:
    """Build club_tm_id -> list of Transfermarkt candidate players with minutes."""
    minutes_by_player_club: dict[tuple[int, int], int] = defaultdict(int)
    for doc in db.tm_appearances.find(
        {},
        {"_id": 0, "tm_id": 1, "club_tm_id": 1, "minutes_played": 1},
    ):
        tid = doc.get("tm_id")
        cid = doc.get("club_tm_id")
        if tid is not None and cid is not None:
            minutes_by_player_club[(int(tid), int(cid))] += int(doc.get("minutes_played") or 0)

    players_by_id: dict[int, dict[str, Any]] = {}
    for p in db.tm_players.find(
        {},
        {"_id": 0, "tm_id": 1, "name": 1, "country_of_citizenship": 1, "club_tm_id": 1},
    ):
        players_by_id[int(p["tm_id"])] = p

    rosters: dict[int, list[dict[str, Any]]] = defaultdict(list)
    seen: set[tuple[int, int]] = set()
    for (tid, cid), mins in minutes_by_player_club.items():
        p = players_by_id.get(tid)
        if not p:
            continue
        seen.add((tid, cid))
        rosters[cid].append(
            {
                "tm_id": tid,
                "name": p.get("name"),
                "country_of_citizenship": p.get("country_of_citizenship"),
                "minutes_tm": mins,
                "_norm_name": normalize_name(p.get("name")),
                "_norm_nat": normalize_name(p.get("country_of_citizenship")),
            }
        )

    # Also add players whose current club_tm_id wasn't in appearances (rare youth/subs)
    for tid, p in players_by_id.items():
        cid = p.get("club_tm_id")
        if cid is None or (tid, int(cid)) in seen:
            continue
        rosters[int(cid)].append(
            {
                "tm_id": tid,
                "name": p.get("name"),
                "country_of_citizenship": p.get("country_of_citizenship"),
                "minutes_tm": 0,
                "_norm_name": normalize_name(p.get("name")),
                "_norm_nat": normalize_name(p.get("country_of_citizenship")),
            }
        )
    return rosters


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build player_map (StatsBomb <-> Transfermarkt).")
    parser.add_argument("--mongo-uri", default=os.environ.get("MONGO_URI", "mongodb://localhost:27017"))
    parser.add_argument("--db", default=os.environ.get("MONGO_DB", "scoutgraph"))
    parser.add_argument("--player-season-coll", default="player_season")
    parser.add_argument("--lineups-coll", default="lineups")
    parser.add_argument("--fuzzy-threshold", type=float, default=0.80)
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    client = MongoClient(args.mongo_uri, serverSelectionTimeoutMS=5000)
    client.admin.command("ping")
    db = client[args.db]

    if args.player_season_coll not in db.list_collection_names():
        raise SystemExit(
            f"Collection '{args.player_season_coll}' not found in DB '{args.db}'. "
            "Ask Salma to load StatsBomb player_season first (or run scripts/test_entity_resolution.py)."
        )

    club_lookup = {
        int(d["club_sb_id"]): d.get("club_tm_id")
        for d in db.club_map.find({}, {"_id": 0, "club_sb_id": 1, "club_tm_id": 1})
    }

    # Optional enrichment from lineups (player_nickname, country)
    lineup_meta: dict[int, dict[str, Any]] = {}
    if args.lineups_coll in db.list_collection_names():
        for row in db[args.lineups_coll].find(
            {},
            {"_id": 0, "player_id": 1, "player_nickname": 1, "country": 1},
        ):
            pid = row.get("player_id")
            if pid is None:
                continue
            existing = lineup_meta.setdefault(int(pid), {})
            if not existing.get("player_nickname") and row.get("player_nickname"):
                existing["player_nickname"] = row["player_nickname"]
            if not existing.get("country") and row.get("country"):
                existing["country"] = row["country"]

    rosters = load_tm_club_rosters(db)
    sb_players = list(db[args.player_season_coll].find({}, {"_id": 0}))
    # Prioritize >900 minutes first
    sb_players.sort(key=lambda p: float(p.get("minutes_sb") or 0.0), reverse=True)

    results = []
    for sp in sb_players:
        sid = int(sp["sb_id"])
        meta = lineup_meta.get(sid, {})
        enriched = {
            **sp,
            "player_nickname": sp.get("player_nickname") or meta.get("player_nickname"),
            "country": sp.get("country") or meta.get("country"),
        }
        club_tm_id = club_lookup.get(int(sp["club_sb_id"])) if sp.get("club_sb_id") is not None else None
        candidates = rosters.get(int(club_tm_id), []) if club_tm_id is not None else []
        results.append(
            match_player_in_club(
                enriched,
                candidates,
                club_tm_id,
                fuzzy_threshold=args.fuzzy_threshold,
            )
        )

    matched = sum(1 for r in results if r["status"] == "matched")
    reasons = Counter(r["unmatched_reason"] for r in results if r["status"] == "unmatched")
    methods = Counter(r["method"] for r in results if r["status"] == "matched")
    print(f"player_map: {matched}/{len(results)} matched ({(matched / len(results) * 100) if results else 0:.1f}%)")
    print(f"  Methods : {dict(methods)}")
    print(f"  Reasons : {dict(reasons)}")

    if args.dry_run:
        print("DRY-RUN complete (MongoDB not modified).")
    else:
        db.player_map.create_index([("sb_id", 1), ("club_sb_id", 1), ("season", 1)], unique=True)
        db.player_map.create_index("tm_id")
        db.player_map.create_index("status")
        ops = [
            UpdateOne(
                {"sb_id": r["sb_id"], "club_sb_id": r["club_sb_id"], "season": r["season"]},
                {"$set": r},
                upsert=True,
            )
            for r in results
        ]
        if ops:
            db.player_map.bulk_write(ops, ordered=False)
        print(f"Saved: player_map={db.player_map.count_documents({})}")

    client.close()


if __name__ == "__main__":
    main()
