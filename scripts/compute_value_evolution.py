"""Compute Transfermarkt market value evolution (2015-2018) with MongoDB $setWindowFields.

Produces two idempotent collections via $merge:
  1. tm_valuations_enriched : every valuation with prev_value_eur, delta_eur, pct_change,
                              rolling_avg_3, min/max 2015-2018, and val_rank.
  2. tm_value_summary       : one row per tm_id with the valuation nearest to 2016-06-30
                              and 2018-06-30, plus delta_2016_2018_eur and pct_change_2016_2018
                              (ready to join with player_map / player_season for Anas).
"""

from __future__ import annotations

import argparse
import os
from datetime import datetime, timezone

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass

from pymongo import MongoClient

START_DATE = datetime(2015, 1, 1, tzinfo=timezone.utc)
END_DATE = datetime(2018, 12, 31, 23, 59, 59, tzinfo=timezone.utc)
TARGET_2016 = datetime(2016, 6, 30, tzinfo=timezone.utc)
TARGET_2018 = datetime(2018, 6, 30, tzinfo=timezone.utc)
MS_PER_DAY = 86_400_000


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Compute market value evolution with MongoDB $setWindowFields."
    )
    parser.add_argument(
        "--mongo-uri",
        default=os.environ.get("MONGO_URI", "mongodb://localhost:27017"),
    )
    parser.add_argument("--db", default=os.environ.get("MONGO_DB", "scoutgraph"))
    parser.add_argument(
        "--max-days-gap",
        type=int,
        default=270,
        help="Max days distance from June 30 target to accept a valuation (default: 270).",
    )
    return parser.parse_args()


def build_enriched_pipeline() -> list[dict]:
    """$setWindowFields pipeline over tm_valuations (2015-2018)."""
    return [
        {"$match": {"date": {"$gte": START_DATE, "$lte": END_DATE}}},
        {
            "$setWindowFields": {
                "partitionBy": "$tm_id",
                "sortBy": {"date": 1},
                "output": {
                    "prev_value_eur": {
                        "$shift": {"output": "$market_value_in_eur", "by": -1}
                    },
                    "prev_date": {"$shift": {"output": "$date", "by": -1}},
                    "val_rank": {"$documentNumber": {}},
                    "rolling_avg_3": {
                        "$avg": "$market_value_in_eur",
                        "window": {"documents": [-2, 0]},
                    },
                    "max_value_2015_2018": {
                        "$max": "$market_value_in_eur",
                        "window": {"documents": ["unbounded", "unbounded"]},
                    },
                    "min_value_2015_2018": {
                        "$min": "$market_value_in_eur",
                        "window": {"documents": ["unbounded", "unbounded"]},
                    },
                },
            }
        },
        {
            "$addFields": {
                "delta_eur": {
                    "$cond": [
                        {"$ne": ["$prev_value_eur", None]},
                        {"$subtract": ["$market_value_in_eur", "$prev_value_eur"]},
                        None,
                    ]
                },
                "pct_change": {
                    "$cond": [
                        {
                            "$and": [
                                {"$ne": ["$prev_value_eur", None]},
                                {"$gt": ["$prev_value_eur", 0]},
                            ]
                        },
                        {
                            "$round": [
                                {
                                    "$multiply": [
                                        {
                                            "$divide": [
                                                {
                                                    "$subtract": [
                                                        "$market_value_in_eur",
                                                        "$prev_value_eur",
                                                    ]
                                                },
                                                "$prev_value_eur",
                                            ]
                                        },
                                        100,
                                    ]
                                },
                                2,
                            ]
                        },
                        None,
                    ]
                },
                "rolling_avg_3": {"$round": ["$rolling_avg_3", 0]},
            }
        },
        {"$project": {"_id": 0}},
        {
            "$merge": {
                "into": "tm_valuations_enriched",
                "on": ["tm_id", "date"],
                "whenMatched": "replace",
                "whenNotMatched": "insert",
            }
        },
    ]


def build_summary_pipeline(max_days_gap: int) -> list[dict]:
    """One document per tm_id with nearest valuations to 2016-06-30 and 2018-06-30."""
    max_ms = max_days_gap * MS_PER_DAY
    return [
        {
            "$addFields": {
                "dist_2016_ms": {"$abs": {"$subtract": ["$date", TARGET_2016]}},
                "dist_2018_ms": {"$abs": {"$subtract": ["$date", TARGET_2018]}},
            }
        },
        {
            "$group": {
                "_id": "$tm_id",
                "n_valuations_2015_2018": {"$sum": 1},
                "max_value_2015_2018": {"$max": "$market_value_in_eur"},
                "min_value_2015_2018": {"$min": "$market_value_in_eur"},
                "best_2016": {
                    "$min": {
                        "dist": "$dist_2016_ms",
                        "date": "$date",
                        "value": "$market_value_in_eur",
                        "club_tm_id": "$club_tm_id",
                        "competition_id": "$competition_id",
                    }
                },
                "best_2018": {
                    "$min": {
                        "dist": "$dist_2018_ms",
                        "date": "$date",
                        "value": "$market_value_in_eur",
                        "club_tm_id": "$club_tm_id",
                        "competition_id": "$competition_id",
                    }
                },
            }
        },
        {
            "$addFields": {
                "has_jun2016": {"$lte": ["$best_2016.dist", max_ms]},
                "has_jun2018": {"$lte": ["$best_2018.dist", max_ms]},
            }
        },
        {
            "$project": {
                "_id": 0,
                "tm_id": "$_id",
                "n_valuations_2015_2018": 1,
                "max_value_2015_2018": 1,
                "min_value_2015_2018": 1,
                "value_jun2016_eur": {"$cond": ["$has_jun2016", "$best_2016.value", None]},
                "date_jun2016": {"$cond": ["$has_jun2016", "$best_2016.date", None]},
                "days_from_jun2016": {
                    "$cond": [
                        "$has_jun2016",
                        {"$round": [{"$divide": ["$best_2016.dist", MS_PER_DAY]}, 0]},
                        None,
                    ]
                },
                "club_tm_id_2016": {"$cond": ["$has_jun2016", "$best_2016.club_tm_id", None]},
                "competition_id_2016": {
                    "$cond": ["$has_jun2016", "$best_2016.competition_id", None]
                },
                "value_jun2018_eur": {"$cond": ["$has_jun2018", "$best_2018.value", None]},
                "date_jun2018": {"$cond": ["$has_jun2018", "$best_2018.date", None]},
                "days_from_jun2018": {
                    "$cond": [
                        "$has_jun2018",
                        {"$round": [{"$divide": ["$best_2018.dist", MS_PER_DAY]}, 0]},
                        None,
                    ]
                },
                "club_tm_id_2018": {"$cond": ["$has_jun2018", "$best_2018.club_tm_id", None]},
                "competition_id_2018": {
                    "$cond": ["$has_jun2018", "$best_2018.competition_id", None]
                },
            }
        },
        {
            "$addFields": {
                "delta_2016_2018_eur": {
                    "$cond": [
                        {
                            "$and": [
                                {"$ne": ["$value_jun2016_eur", None]},
                                {"$ne": ["$value_jun2018_eur", None]},
                            ]
                        },
                        {"$subtract": ["$value_jun2018_eur", "$value_jun2016_eur"]},
                        None,
                    ]
                },
                "pct_change_2016_2018": {
                    "$cond": [
                        {
                            "$and": [
                                {"$ne": ["$value_jun2016_eur", None]},
                                {"$ne": ["$value_jun2018_eur", None]},
                                {"$gt": ["$value_jun2016_eur", 0]},
                            ]
                        },
                        {
                            "$round": [
                                {
                                    "$multiply": [
                                        {
                                            "$divide": [
                                                {
                                                    "$subtract": [
                                                        "$value_jun2018_eur",
                                                        "$value_jun2016_eur",
                                                    ]
                                                },
                                                "$value_jun2016_eur",
                                            ]
                                        },
                                        100,
                                    ]
                                },
                                2,
                            ]
                        },
                        None,
                    ]
                },
            }
        },
        {
            "$lookup": {
                "from": "tm_players",
                "localField": "tm_id",
                "foreignField": "tm_id",
                "as": "player_info",
            }
        },
        {
            "$addFields": {
                "player_name": {"$arrayElemAt": ["$player_info.name", 0]},
            }
        },
        {"$project": {"player_info": 0}},
        {
            "$merge": {
                "into": "tm_value_summary",
                "on": "tm_id",
                "whenMatched": "replace",
                "whenNotMatched": "insert",
            }
        },
    ]


def print_report(db) -> None:
    enriched_count = db.tm_valuations_enriched.count_documents({})
    summary_count = db.tm_value_summary.count_documents({})
    both_count = db.tm_value_summary.count_documents(
        {"value_jun2016_eur": {"$ne": None}, "value_jun2018_eur": {"$ne": None}}
    )
    print(f"\n=== Results ===")
    print(f"  tm_valuations_enriched : {enriched_count:>8,} documents")
    print(f"  tm_value_summary       : {summary_count:>8,} players")
    print(f"  with BOTH 2016 & 2018  : {both_count:>8,} players")

    print("\nTop 5 market value gainers (June 2016 -> June 2018):")
    top_gainers = db.tm_value_summary.find(
        {"delta_2016_2018_eur": {"$ne": None}},
        {
            "_id": 0,
            "player_name": 1,
            "tm_id": 1,
            "value_jun2016_eur": 1,
            "value_jun2018_eur": 1,
            "delta_2016_2018_eur": 1,
            "pct_change_2016_2018": 1,
        },
    ).sort("delta_2016_2018_eur", -1).limit(5)
    for row in top_gainers:
        print(
            f"  {row.get('player_name') or row['tm_id']:<25} "
            f"{row['value_jun2016_eur']:>11,} -> {row['value_jun2018_eur']:>11,} EUR "
            f"(+{row['delta_2016_2018_eur']:,} | {row['pct_change_2016_2018']}%)"
        )

    print("\nSample player timeline (Lionel Messi, tm_id=28003, last 4 rows):")
    rows = (
        db.tm_valuations_enriched.find(
            {"tm_id": 28003},
            {
                "_id": 0,
                "date": 1,
                "market_value_in_eur": 1,
                "prev_value_eur": 1,
                "delta_eur": 1,
                "pct_change": 1,
                "rolling_avg_3": 1,
                "val_rank": 1,
            },
        )
        .sort("date", -1)
        .limit(4)
    )
    for r in rows:
        print(
            f"  #{r['val_rank']} {r['date'].date()}  val={r['market_value_in_eur']:>11,}  "
            f"prev={str(r['prev_value_eur']):>11}  delta={str(r['delta_eur']):>11}  "
            f"pct={str(r['pct_change']):>6}%  avg3={r['rolling_avg_3']:,.0f}"
        )


def main() -> None:
    args = parse_args()
    client = MongoClient(args.mongo_uri, serverSelectionTimeoutMS=5000)
    client.admin.command("ping")
    db = client[args.db]

    # Ensure unique indexes required for idempotent $merge
    db.tm_valuations_enriched.create_index([("tm_id", 1), ("date", 1)], unique=True)
    db.tm_valuations_enriched.create_index([("competition_id", 1), ("date", 1)])
    db.tm_value_summary.create_index("tm_id", unique=True)
    db.tm_value_summary.create_index("delta_2016_2018_eur")

    print(f"Running $setWindowFields pipeline on {args.db}.tm_valuations...")
    list(db.tm_valuations.aggregate(build_enriched_pipeline(), allowDiskUse=True))

    print(f"Building {args.db}.tm_value_summary (max_days_gap={args.max_days_gap})...")
    list(db.tm_valuations_enriched.aggregate(build_summary_pipeline(args.max_days_gap), allowDiskUse=True))

    print_report(db)
    client.close()
    print("\nDone.")


if __name__ == "__main__":
    main()
