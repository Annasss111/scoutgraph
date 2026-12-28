"""Sanity-check the loaded Transfermarkt collections in MongoDB (ScoutGraph)."""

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

COLLECTIONS = (
    "tm_clubs",
    "tm_players",
    "tm_valuations",
    "tm_transfers",
    "tm_games",
    "tm_appearances",
)
SAMPLE_PLAYER_NAMES = ("Lionel Messi", "Cristiano Ronaldo", "Neymar")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Verify Transfermarkt MongoDB collections.")
    parser.add_argument(
        "--mongo-uri",
        default=os.environ.get("MONGO_URI", "mongodb://localhost:27017"),
    )
    parser.add_argument("--db", default=os.environ.get("MONGO_DB", "scoutgraph"))
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    client = MongoClient(args.mongo_uri, serverSelectionTimeoutMS=5000)
    client.admin.command("ping")
    db = client[args.db]

    print(f"=== MongoDB Verification ({args.db}) ===")
    print("\n1. Document counts & indexes:")
    for name in COLLECTIONS:
        coll = db[name]
        count = coll.count_documents({})
        indexes = sorted(coll.index_information().keys())
        print(f"  {name:<16} count={count:>8,}  indexes={indexes}")

    print("\n2. Null key checks:")
    checks = [
        ("tm_valuations", {"tm_id": None}),
        ("tm_valuations", {"date": None}),
        ("tm_transfers", {"tm_id": None}),
        ("tm_transfers", {"transfer_date": None}),
    ]
    for coll_name, query in checks:
        bad = db[coll_name].count_documents(query)
        print(f"  {coll_name:<16} {str(query):<26} -> {bad}")

    print("\n3. Sample players (2016 vs 2018 valuations):")
    t2016_start = datetime(2016, 1, 1, tzinfo=timezone.utc)
    t2016_end = datetime(2016, 12, 31, tzinfo=timezone.utc)
    t2018_start = datetime(2018, 1, 1, tzinfo=timezone.utc)
    t2018_end = datetime(2018, 12, 31, tzinfo=timezone.utc)

    for pname in SAMPLE_PLAYER_NAMES:
        player = db.tm_players.find_one({"name": pname}, {"tm_id": 1, "name": 1})
        if not player:
            print(f"  {pname}: not found")
            continue
        tm_id = player["tm_id"]
        v16 = db.tm_valuations.find_one(
            {"tm_id": tm_id, "date": {"$gte": t2016_start, "$lte": t2016_end}},
            sort=[("date", -1)],
        )
        v18 = db.tm_valuations.find_one(
            {"tm_id": tm_id, "date": {"$gte": t2018_start, "$lte": t2018_end}},
            sort=[("date", -1)],
        )
        val16 = f"{v16['market_value_in_eur']:,} EUR ({v16['date'].date()})" if v16 else "n/a"
        val18 = f"{v18['market_value_in_eur']:,} EUR ({v18['date'].date()})" if v18 else "n/a"
        print(f"  {pname} (tm_id={tm_id}): 2016={val16} | 2018={val18}")

    client.close()
    print("\nDone.")


if __name__ == "__main__":
    main()
