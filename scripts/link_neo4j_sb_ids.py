"""Attach StatsBomb sb_id from MongoDB player_map onto Neo4j (:Player) nodes.

Idempotent: uses UNWIND $batch AS row + MATCH (p:Player {tm_id: row.tm_id}) SET p.sb_id = row.sb_id.
"""

from __future__ import annotations

import argparse
import os
from typing import Iterable

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass

from pymongo import MongoClient


def batched(items: list[dict], size: int) -> Iterable[list[dict]]:
    for i in range(0, len(items), size):
        yield items[i : i + size]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Link sb_id from player_map onto Neo4j (:Player).")
    parser.add_argument("--mongo-uri", default=os.environ.get("MONGO_URI", "mongodb://localhost:27017"))
    parser.add_argument("--mongo-db", default=os.environ.get("MONGO_DB", "scoutgraph"))
    parser.add_argument("--neo4j-uri", default=os.environ.get("NEO4J_URI", "bolt://localhost:7687"))
    parser.add_argument("--neo4j-user", default=os.environ.get("NEO4J_USER", "neo4j"))
    parser.add_argument("--neo4j-password", default=os.environ.get("NEO4J_PASSWORD", ""))
    parser.add_argument("--neo4j-db", default=os.environ.get("NEO4J_DB", "neo4j"))
    parser.add_argument("--batch-size", type=int, default=1000)
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    mongo_client = MongoClient(args.mongo_uri, serverSelectionTimeoutMS=5000)
    mongo_client.admin.command("ping")
    db = mongo_client[args.mongo_db]

    pairs = [
        {"tm_id": int(d["tm_id"]), "sb_id": int(d["sb_id"])}
        for d in db.player_map.find(
            # 0 minute = joueur jamais entre en jeu : correspondances peu fiables
            {"status": "matched", "tm_id": {"$ne": None}, "sb_id": {"$ne": None}, "minutes_sb": {"$gt": 0}},
            {"_id": 0, "tm_id": 1, "sb_id": 1},
        )
    ]
    mongo_client.close()

    print(f"Found {len(pairs)} matched (tm_id, sb_id) pairs in player_map.")
    if args.dry_run:
        print("DRY-RUN complete (Neo4j not modified).")
        return

    if not args.neo4j_password:
        raise SystemExit("NEO4J_PASSWORD is empty. Pass --neo4j-password or set it in .env.")

    from neo4j import GraphDatabase

    driver = GraphDatabase.driver(args.neo4j_uri, auth=(args.neo4j_user, args.neo4j_password))
    driver.verify_connectivity()
    with driver.session(database=args.neo4j_db) as session:
        session.run("CREATE INDEX player_sb_id_idx IF NOT EXISTS FOR (p:Player) ON (p.sb_id)").consume()
        for chunk in batched(pairs, args.batch_size):
            session.run(
                """
                UNWIND $batch AS row
                MATCH (p:Player {tm_id: row.tm_id})
                SET p.sb_id = row.sb_id
                """,
                batch=chunk,
            ).consume()
        linked = session.run("MATCH (p:Player) WHERE p.sb_id IS NOT NULL RETURN count(p) AS c").single()["c"]
        print(f"Neo4j (:Player) nodes with sb_id: {linked:,}")
    driver.close()


if __name__ == "__main__":
    main()
