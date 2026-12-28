"""Agregation avancees MongoDB (Chapitre 4 du cours + notions avancees).

Demontre : $unwind, $lookup, $match, $group, $sort, $out, $facet, $setWindowFields.
"""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv
from pymongo import MongoClient

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")


def main() -> None:
    mongo_uri = os.environ.get("MONGO_URI", "mongodb://localhost:27017/?directConnection=true")
    mongo_db = os.environ.get("MONGO_DB", "scoutgraph")
    db = MongoClient(mongo_uri)[mongo_db]

    # 1. $unwind + $group + $lookup : apparitions totales par joueur avec infos du match
    print("1. Pipeline $unwind + $lookup sur lineups -> matches...")
    unwind_res = list(
        db.lineups.aggregate(
            [
                {"$unwind": "$lineup"},
                {"$match": {"lineup.positions.0": {"$exists": True}}},
                {
                    "$lookup": {
                        "from": "matches",
                        "localField": "match_id",
                        "foreignField": "match_id",
                        "as": "match_info",
                    }
                },
                {"$unwind": "$match_info"},
                {
                    "$group": {
                        "_id": {
                            "player_id": "$lineup.player_id",
                            "player_name": "$lineup.player_name",
                            "competition": "$match_info.competition",
                        },
                        "matchs_joues": {"$sum": 1},
                    }
                },
                {"$sort": {"matchs_joues": -1}},
                {"$limit": 5},
            ]
        )
    )
    for r in unwind_res:
        print(f"   {r['_id']['player_name']} ({r['_id']['competition']}) : {r['matchs_joues']} matchs")

    # 2. $group + $out : materialisation d'une synthese par championnat dans league_summary
    print("\n2. Pipeline $group + $out -> collection league_summary...")
    db.player_season.aggregate(
        [
            {"$match": {"minutes_sb": {"$gt": 0}}},
            {
                "$group": {
                    "_id": {"competition": "$competition", "position": "$position"},
                    "nb_joueurs": {"$sum": 1},
                    "avg_goals_per90": {"$avg": "$goals_per90"},
                    "avg_xg_per90": {"$avg": "$xg_per90"},
                    "avg_passes_per90": {"$avg": "$passes_per90"},
                    "total_goals": {"$sum": "$goals"},
                }
            },
            {
                "$project": {
                    "_id": 0,
                    "competition": "$_id.competition",
                    "position": "$_id.position",
                    "nb_joueurs": 1,
                    "avg_goals_per90": {"$round": ["$avg_goals_per90", 3]},
                    "avg_xg_per90": {"$round": ["$avg_xg_per90", 3]},
                    "avg_passes_per90": {"$round": ["$avg_passes_per90", 2]},
                    "total_goals": 1,
                }
            },
            {"$sort": {"competition": 1, "total_goals": -1}},
            {"$out": "league_summary"},
        ]
    )
    print(f"   league_summary creee : {db.league_summary.count_documents({})} documents")

    # 3. $facet (hors cours) : plusieurs classements en une seule requete
    print("\n3. Pipeline $facet (top buteurs, top passeurs, top xG)...")
    facet_res = list(
        db.player_season.aggregate(
            [
                {"$match": {"minutes_sb": {"$gte": 90}}},
                {
                    "$facet": {
                        "top_buteurs": [
                            {"$sort": {"goals_per90": -1}},
                            {"$limit": 5},
                            {"$project": {"_id": 0, "sb_name": 1, "club_name": 1, "goals_per90": 1}},
                        ],
                        "top_passeurs": [
                            {"$sort": {"key_passes_per90": -1}},
                            {"$limit": 5},
                            {"$project": {"_id": 0, "sb_name": 1, "club_name": 1, "key_passes_per90": 1}},
                        ],
                    }
                },
            ]
        )
    )[0]
    print("   Top buteurs/90 :", facet_res["top_buteurs"])
    print("   Top passes cles/90 :", facet_res["top_passeurs"])


if __name__ == "__main__":
    main()