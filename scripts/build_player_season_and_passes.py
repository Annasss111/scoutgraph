"""Construit les collections agregees player_season et pass_edges dans MongoDB.

Utilise les pipelines d'agregation MongoDB ($match, $group, $project, $merge)
et garantit l'idempotence (ET2).
"""

from __future__ import annotations

import os
from collections import defaultdict
from pathlib import Path

from dotenv import load_dotenv
from pymongo import MongoClient, UpdateOne

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")


def parse_clock_to_minutes(clock: str | None) -> float | None:
    if not clock:
        return None
    parts = clock.split(":")
    if len(parts) != 2:
        return None
    return int(parts[0]) + int(parts[1]) / 60.0


def build_pass_edges(db) -> int:
    """Genere pass_edges via un pipeline d'agregation MongoDB avec $merge."""
    db.pass_edges.create_index(
        [("from_sb_id", 1), ("to_sb_id", 1), ("club_sb_id", 1), ("season", 1)],
        unique=True,
    )

    matches_meta = {
        m["match_id"]: m["competition"]
        for m in db.matches.find({}, {"match_id": 1, "competition": 1})
    }

    pipeline = [
        {
            "$match": {
                "type.name": "Pass",
                "pass.outcome": {"$exists": False},
                "pass.recipient.id": {"$exists": True},
                "player.id": {"$exists": True},
            }
        },
        {
            "$group": {
                "_id": {
                    "from_sb_id": "$player.id",
                    "to_sb_id": "$pass.recipient.id",
                    "club_sb_id": "$team.id",
                    "season": "$season",
                },
                "from_sb_name": {"$first": "$player.name"},
                "to_sb_name": {"$first": "$pass.recipient.name"},
                "club_name": {"$first": "$team.name"},
                "competition_id": {"$first": "$competition_id"},
                "sample_match_id": {"$first": "$match_id"},
                "passes_count": {"$sum": 1},
            }
        },
        {
            "$project": {
                "_id": 0,
                "from_sb_id": "$_id.from_sb_id",
                "from_sb_name": 1,
                "to_sb_id": "$_id.to_sb_id",
                "to_sb_name": 1,
                "club_sb_id": "$_id.club_sb_id",
                "club_name": 1,
                "competition_id": 1,
                "sample_match_id": 1,
                "season": "$_id.season",
                "passes_count": 1,
            }
        },
        {
            "$merge": {
                "into": "pass_edges",
                "on": ["from_sb_id", "to_sb_id", "club_sb_id", "season"],
                "whenMatched": "replace",
                "whenNotMatched": "insert",
            }
        },
    ]

    db.events.aggregate(pipeline)

    # Enrichit avec le nom de la competition si absent
    ops = []
    for doc in db.pass_edges.find({"competition": {"$exists": False}}, {"_id": 1, "sample_match_id": 1}):
        comp_name = matches_meta.get(doc.get("sample_match_id"))
        if comp_name:
            ops.append(
                UpdateOne(
                    {"_id": doc["_id"]},
                    {"$set": {"competition": comp_name}, "$unset": {"sample_match_id": ""}},
                )
            )
    if ops:
        db.pass_edges.bulk_write(ops, ordered=False)

    return db.pass_edges.count_documents({})


def build_player_season(db) -> int:
    """Calcule les minutes jouees et les statistiques par 90 minutes dans player_season."""
    db.player_season.create_index(
        [("sb_id", 1), ("club_sb_id", 1), ("season", 1)],
        unique=True,
    )

    # 1. Duree reelle de chaque match (fin du match en minutes) depuis events
    match_end_minutes: dict[int, float] = {}
    for row in db.events.aggregate(
        [
            {"$match": {"period": {"$lte": 4}}},
            {
                "$group": {
                    "_id": "$match_id",
                    "max_minute": {"$max": "$minute"},
                }
            },
        ]
    ):
        match_end_minutes[row["_id"]] = float(max(row["max_minute"], 90))

    matches_comp = {
        m["match_id"]: m["competition"]
        for m in db.matches.find({}, {"match_id": 1, "competition": 1})
    }

    # 2. Minutes et poste principal depuis lineups
    player_info: dict[tuple[int, int, str], dict] = {}
    position_minutes: dict[tuple[int, int, str], dict[str, float]] = defaultdict(lambda: defaultdict(float))

    for team_doc in db.lineups.find({}):
        match_id = team_doc["match_id"]
        club_sb_id = team_doc["team_id"]
        club_name = team_doc["team_name"]
        comp_id = team_doc["competition_id"]
        comp_name = matches_comp.get(match_id, "")
        season = team_doc["season"]
        end_min = match_end_minutes.get(match_id, 90.0)

        for p in team_doc.get("lineup", []):
            sb_id = p["player_id"]
            key = (sb_id, club_sb_id, season)

            if key not in player_info:
                player_info[key] = {
                    "sb_id": sb_id,
                    "sb_name": p["player_name"],
                    "player_nickname": p.get("player_nickname"),
                    "country": p.get("country"),
                    "club_sb_id": club_sb_id,
                    "club_name": club_name,
                    "competition_id": comp_id,
                    "competition": comp_name,
                    "season": season,
                    "minutes_sb": 0.0,
                    "matches_played": 0,
                }

            match_mins = 0.0
            for pos in p.get("positions", []):
                start_m = parse_clock_to_minutes(pos.get("from"))
                end_m = parse_clock_to_minutes(pos.get("to"))
                if start_m is None:
                    continue
                if end_m is None:
                    end_m = end_min
                dur = max(0.0, end_m - start_m)
                match_mins += dur
                pos_name = pos.get("position")
                if pos_name:
                    position_minutes[key][pos_name] += dur

            if match_mins > 0:
                player_info[key]["minutes_sb"] += match_mins
                player_info[key]["matches_played"] += 1

    # 3. Statistiques brutes par joueur/club/saison depuis events
    event_stats: dict[tuple[int, int, str], dict] = {}
    stats_pipeline = [
        {"$match": {"period": {"$lte": 4}, "player.id": {"$exists": True}}},
        {
            "$group": {
                "_id": {
                    "sb_id": "$player.id",
                    "club_sb_id": "$team.id",
                    "season": "$season",
                },
                "shots": {
                    "$sum": {"$cond": [{"$eq": ["$type.name", "Shot"]}, 1, 0]}
                },
                "goals": {
                    "$sum": {
                        "$cond": [
                            {
                                "$and": [
                                    {"$eq": ["$type.name", "Shot"]},
                                    {"$eq": ["$shot.outcome.name", "Goal"]},
                                ]
                            },
                            1,
                            0,
                        ]
                    }
                },
                "xg": {
                    "$sum": {
                        "$cond": [
                            {"$eq": ["$type.name", "Shot"]},
                            {"$ifNull": ["$shot.statsbomb_xg", 0.0]},
                            0.0,
                        ]
                    }
                },
                "passes_attempted": {
                    "$sum": {"$cond": [{"$eq": ["$type.name", "Pass"]}, 1, 0]}
                },
                "passes_completed": {
                    "$sum": {
                        "$cond": [
                            {
                                "$and": [
                                    {"$eq": ["$type.name", "Pass"]},
                                    {"$eq": [{"$ifNull": ["$pass.outcome", None]}, None]},
                                ]
                            },
                            1,
                            0,
                        ]
                    }
                },
                "assists": {
                    "$sum": {
                        "$cond": [
                            {
                                "$and": [
                                    {"$eq": ["$type.name", "Pass"]},
                                    {"$eq": ["$pass.goal_assist", True]},
                                ]
                            },
                            1,
                            0,
                        ]
                    }
                },
                "key_passes": {
                    "$sum": {
                        "$cond": [
                            {
                                "$and": [
                                    {"$eq": ["$type.name", "Pass"]},
                                    {"$eq": ["$pass.shot_assist", True]},
                                ]
                            },
                            1,
                            0,
                        ]
                    }
                },
                "tackles_won": {
                    "$sum": {
                        "$cond": [
                            {
                                "$and": [
                                    {"$eq": ["$type.name", "Duel"]},
                                    {"$eq": ["$duel.type.name", "Tackle"]},
                                    {"$in": ["$duel.outcome.name", ["Won", "Success", "Success In Play", "Success Out"]]},
                                ]
                            },
                            1,
                            0,
                        ]
                    }
                },
                "interceptions": {
                    "$sum": {"$cond": [{"$eq": ["$type.name", "Interception"]}, 1, 0]}
                },
                "dribbles_completed": {
                    "$sum": {
                        "$cond": [
                            {
                                "$and": [
                                    {"$eq": ["$type.name", "Dribble"]},
                                    {"$eq": ["$dribble.outcome.name", "Complete"]},
                                ]
                            },
                            1,
                            0,
                        ]
                    }
                },
            }
        },
    ]

    for row in db.events.aggregate(stats_pipeline):
        k = (row["_id"]["sb_id"], row["_id"]["club_sb_id"], row["_id"]["season"])
        event_stats[k] = row

    # 4. Fusion et calcul des stats par 90 minutes
    ops = []
    for key, info in player_info.items():
        mins = round(info["minutes_sb"], 2)
        pos_dict = position_minutes.get(key, {})
        main_pos = max(pos_dict.items(), key=lambda x: x[1])[0] if pos_dict else None

        st = event_stats.get(key, {})
        goals = int(st.get("goals", 0))
        assists = int(st.get("assists", 0))
        shots = int(st.get("shots", 0))
        xg = round(float(st.get("xg", 0.0)), 3)
        passes_att = int(st.get("passes_attempted", 0))
        passes_cmp = int(st.get("passes_completed", 0))
        key_passes = int(st.get("key_passes", 0))
        tackles = int(st.get("tackles_won", 0))
        interceptions = int(st.get("interceptions", 0))
        dribbles = int(st.get("dribbles_completed", 0))

        factor = (90.0 / mins) if mins > 0 else 0.0
        pass_acc = round((passes_cmp / passes_att) * 100.0, 2) if passes_att > 0 else 0.0

        doc = {
            **info,
            "minutes_sb": mins,
            "position": main_pos,
            "goals": goals,
            "assists": assists,
            "shots": shots,
            "xg": xg,
            "passes_attempted": passes_att,
            "passes_completed": passes_cmp,
            "pass_accuracy_pct": pass_acc,
            "key_passes": key_passes,
            "tackles_won": tackles,
            "interceptions": interceptions,
            "dribbles_completed": dribbles,
            "goals_per90": round(goals * factor, 3),
            "assists_per90": round(assists * factor, 3),
            "shots_per90": round(shots * factor, 3),
            "xg_per90": round(xg * factor, 3),
            "passes_per90": round(passes_cmp * factor, 3),
            "key_passes_per90": round(key_passes * factor, 3),
            "tackles_per90": round(tackles * factor, 3),
            "interceptions_per90": round(interceptions * factor, 3),
            "dribbles_per90": round(dribbles * factor, 3),
        }

        ops.append(
            UpdateOne(
                {"sb_id": doc["sb_id"], "club_sb_id": doc["club_sb_id"], "season": doc["season"]},
                {"$set": doc},
                upsert=True,
            )
        )

    if ops:
        db.player_season.bulk_write(ops, ordered=False)

    return db.player_season.count_documents({})


def main() -> None:
    mongo_uri = os.environ.get("MONGO_URI", "mongodb://localhost:27017/?directConnection=true")
    mongo_db = os.environ.get("MONGO_DB", "scoutgraph")
    db = MongoClient(mongo_uri)[mongo_db]

    print("Construction de pass_edges...")
    n_edges = build_pass_edges(db)
    print(f"  pass_edges : {n_edges:,} aretes")

    print("Construction de player_season...")
    n_players = build_player_season(db)
    print(f"  player_season : {n_players:,} joueurs")


if __name__ == "__main__":
    main()