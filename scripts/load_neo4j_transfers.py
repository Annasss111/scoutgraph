"""Idempotent MongoDB -> Neo4j loader for the ScoutGraph transfer graph.

Builds:
  Nodes:
    - (:Competition {competition_id, name})
    - (:Club {club_tm_id, name, domestic_competition_id})
    - (:Player {tm_id, name, position, sub_position, date_of_birth, country_of_citizenship})
    - (:Transfer {transfer_key, date, season, transfer_fee, market_value_in_eur})

  Relationships:
    - (:Club)-[:IN_COMPETITION]->(:Competition)
    - (:Transfer)-[:OF]->(:Player)
    - (:Transfer)-[:FROM]->(:Club)
    - (:Transfer)-[:TO]->(:Club)
    - (:Player)-[:PLAYED_FOR {season, minutes, appearances, goals, assists}]->(:Club)
    - (:Player)-[:TEAMMATE {club_tm_id, shared_games}]-(:Player)

Uses UNWIND $batch AS row + MERGE so re-running never creates duplicates.
Supports --dry-run to inspect exact node/edge counts from MongoDB without Neo4j.
"""

from __future__ import annotations

import argparse
import os
from collections import defaultdict
from itertools import combinations
from typing import Any, Iterable

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass

from pymongo import MongoClient

COMPETITIONS = [
    {"competition_id": "ES1", "name": "La Liga"},
    {"competition_id": "GB1", "name": "Premier League"},
    {"competition_id": "IT1", "name": "Serie A"},
    {"competition_id": "FR1", "name": "Ligue 1"},
]

CONSTRAINTS = [
    "CREATE CONSTRAINT competition_id_unique IF NOT EXISTS FOR (c:Competition) REQUIRE c.competition_id IS UNIQUE",
    "CREATE CONSTRAINT club_tm_id_unique IF NOT EXISTS FOR (c:Club) REQUIRE c.club_tm_id IS UNIQUE",
    "CREATE CONSTRAINT player_tm_id_unique IF NOT EXISTS FOR (p:Player) REQUIRE p.tm_id IS UNIQUE",
    "CREATE CONSTRAINT transfer_key_unique IF NOT EXISTS FOR (t:Transfer) REQUIRE t.transfer_key IS UNIQUE",
]


def batched(items: Iterable[dict[str, Any]], size: int) -> Iterable[list[dict[str, Any]]]:
    buf: list[dict[str, Any]] = []
    for item in items:
        buf.append(item)
        if len(buf) >= size:
            yield buf
            buf = []
    if buf:
        yield buf


def run_batches(session: Any, cypher: str, rows: list[dict[str, Any]], batch_size: int) -> None:
    for chunk in batched(rows, batch_size):
        session.run(cypher, batch=chunk).consume()


def extract_clubs(db: Any) -> list[dict[str, Any]]:
    rows = []
    for doc in db.tm_clubs.find(
        {},
        {"_id": 0, "club_tm_id": 1, "name": 1, "domestic_competition_id": 1},
    ):
        rows.append(
            {
                "club_tm_id": doc["club_tm_id"],
                "name": doc.get("name"),
                "domestic_competition_id": doc.get("domestic_competition_id"),
            }
        )
    return rows


def extract_players(db: Any) -> list[dict[str, Any]]:
    rows = []
    for doc in db.tm_players.find(
        {},
        {
            "_id": 0,
            "tm_id": 1,
            "name": 1,
            "position": 1,
            "sub_position": 1,
            "date_of_birth": 1,
            "country_of_citizenship": 1,
        },
    ):
        dob = doc.get("date_of_birth")
        rows.append(
            {
                "tm_id": doc["tm_id"],
                "name": doc.get("name"),
                "position": doc.get("position"),
                "sub_position": doc.get("sub_position"),
                "date_of_birth": dob.date().isoformat() if dob else None,
                "country_of_citizenship": doc.get("country_of_citizenship"),
            }
        )
    return rows


def extract_transfers(db: Any) -> list[dict[str, Any]]:
    rows = []
    for doc in db.tm_transfers.find(
        {},
        {
            "_id": 0,
            "tm_id": 1,
            "player_name": 1,
            "transfer_date": 1,
            "transfer_season": 1,
            "from_club_id": 1,
            "to_club_id": 1,
            "from_club_name": 1,
            "to_club_name": 1,
            "transfer_fee": 1,
            "market_value_in_eur": 1,
        },
    ):
        dt = doc.get("transfer_date")
        dt_str = dt.date().isoformat() if dt else "unknown"
        from_id = doc.get("from_club_id")
        to_id = doc.get("to_club_id")
        transfer_key = f"{doc['tm_id']}|{dt_str}|{from_id}|{to_id}"
        rows.append(
            {
                "transfer_key": transfer_key,
                "tm_id": doc["tm_id"],
                "player_name": doc.get("player_name"),
                "date": dt_str,
                "season": doc.get("transfer_season"),
                "from_club_id": from_id,
                "from_club_name": doc.get("from_club_name"),
                "to_club_id": to_id,
                "to_club_name": doc.get("to_club_name"),
                "transfer_fee": doc.get("transfer_fee"),
                "market_value_in_eur": doc.get("market_value_in_eur"),
            }
        )
    return rows


def extract_played_for_and_teammates(
    db: Any,
    min_shared_games: int,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Derive PLAYED_FOR (player, club, season) and TEAMMATE (player pair, club) from appearances."""
    game_seasons: dict[int, int | None] = {
        doc["tm_game_id"]: doc.get("season")
        for doc in db.tm_games.find({}, {"_id": 0, "tm_game_id": 1, "season": 1})
    }

    played_agg: dict[tuple[int, int, int | None], list[int]] = defaultdict(lambda: [0, 0, 0, 0])
    game_club_players: dict[tuple[int, int], set[int]] = defaultdict(set)

    cursor = db.tm_appearances.find(
        {},
        {
            "_id": 0,
            "tm_game_id": 1,
            "tm_id": 1,
            "club_tm_id": 1,
            "minutes_played": 1,
            "goals": 1,
            "assists": 1,
        },
    )
    for doc in cursor:
        tm_id = doc.get("tm_id")
        club_id = doc.get("club_tm_id")
        game_id = doc.get("tm_game_id")
        if tm_id is None or club_id is None or game_id is None:
            continue
        season = game_seasons.get(game_id)
        acc = played_agg[(tm_id, club_id, season)]
        acc[0] += doc.get("minutes_played") or 0
        acc[1] += 1
        acc[2] += doc.get("goals") or 0
        acc[3] += doc.get("assists") or 0
        game_club_players[(game_id, club_id)].add(tm_id)

    played_rows = [
        {
            "tm_id": tm_id,
            "club_tm_id": club_id,
            "season": season,
            "minutes": vals[0],
            "appearances": vals[1],
            "goals": vals[2],
            "assists": vals[3],
        }
        for (tm_id, club_id, season), vals in played_agg.items()
    ]

    pair_counts: dict[tuple[int, int, int], int] = defaultdict(int)
    for (_, club_id), players in game_club_players.items():
        if len(players) < 2:
            continue
        for p1, p2 in combinations(sorted(players), 2):
            pair_counts[(p1, p2, club_id)] += 1

    teammate_rows = [
        {
            "p1": p1,
            "p2": p2,
            "club_tm_id": club_id,
            "shared_games": count,
        }
        for (p1, p2, club_id), count in pair_counts.items()
        if count >= min_shared_games
    ]
    return played_rows, teammate_rows


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Load Transfermarkt transfer graph from MongoDB into Neo4j."
    )
    parser.add_argument("--mongo-uri", default=os.environ.get("MONGO_URI", "mongodb://localhost:27017"))
    parser.add_argument("--mongo-db", default=os.environ.get("MONGO_DB", "scoutgraph"))
    parser.add_argument("--neo4j-uri", default=os.environ.get("NEO4J_URI", "bolt://localhost:7687"))
    parser.add_argument("--neo4j-user", default=os.environ.get("NEO4J_USER", "neo4j"))
    parser.add_argument("--neo4j-password", default=os.environ.get("NEO4J_PASSWORD", ""))
    parser.add_argument("--neo4j-db", default=os.environ.get("NEO4J_DB", "neo4j"))
    parser.add_argument("--min-shared-games", type=int, default=3)
    parser.add_argument("--batch-size", type=int, default=1000)
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    mongo_client = MongoClient(args.mongo_uri, serverSelectionTimeoutMS=5000)
    mongo_client.admin.command("ping")
    db = mongo_client[args.mongo_db]

    print(f"Extracting Transfermarkt graph data from MongoDB ({args.mongo_db})...")
    clubs = extract_clubs(db)
    players = extract_players(db)
    transfers = extract_transfers(db)
    played_for, teammates = extract_played_for_and_teammates(db, args.min_shared_games)
    mongo_client.close()

    print(f"  Competitions : {len(COMPETITIONS):>8,}")
    print(f"  Clubs        : {len(clubs):>8,}")
    print(f"  Players      : {len(players):>8,}")
    print(f"  Transfers    : {len(transfers):>8,}")
    print(f"  PLAYED_FOR   : {len(played_for):>8,}")
    print(f"  TEAMMATE     : {len(teammates):>8,} (min_shared_games={args.min_shared_games})")

    if args.dry_run:
        print("DRY-RUN complete (Neo4j not modified).")
        return

    if not args.neo4j_password:
        raise SystemExit("NEO4J_PASSWORD is empty. Pass --neo4j-password or set it in .env.")

    from neo4j import GraphDatabase

    driver = GraphDatabase.driver(args.neo4j_uri, auth=(args.neo4j_user, args.neo4j_password))
    driver.verify_connectivity()

    with driver.session(database=args.neo4j_db) as session:
        print("\nCreating uniqueness constraints...")
        for stmt in CONSTRAINTS:
            session.run(stmt).consume()

        print("Loading Competitions...")
        run_batches(
            session,
            """
            UNWIND $batch AS row
            MERGE (c:Competition {competition_id: row.competition_id})
            SET c.name = row.name
            """,
            COMPETITIONS,
            args.batch_size,
        )

        print("Loading Clubs & IN_COMPETITION...")
        run_batches(
            session,
            """
            UNWIND $batch AS row
            MERGE (cl:Club {club_tm_id: row.club_tm_id})
            SET cl.name = row.name,
                cl.domestic_competition_id = row.domestic_competition_id
            WITH cl, row
            WHERE row.domestic_competition_id IN ['ES1', 'GB1', 'IT1', 'FR1']
            MATCH (comp:Competition {competition_id: row.domestic_competition_id})
            MERGE (cl)-[:IN_COMPETITION]->(comp)
            """,
            clubs,
            args.batch_size,
        )

        print("Loading Players...")
        run_batches(
            session,
            """
            UNWIND $batch AS row
            MERGE (p:Player {tm_id: row.tm_id})
            SET p.name = row.name,
                p.position = row.position,
                p.sub_position = row.sub_position,
                p.date_of_birth = row.date_of_birth,
                p.country_of_citizenship = row.country_of_citizenship
            """,
            players,
            args.batch_size,
        )

        print("Loading Transfers (OF, FROM, TO)...")
        run_batches(
            session,
            """
            UNWIND $batch AS row
            MERGE (t:Transfer {transfer_key: row.transfer_key})
            SET t.date = row.date,
                t.season = row.season,
                t.transfer_fee = row.transfer_fee,
                t.market_value_in_eur = row.market_value_in_eur
            WITH t, row
            MERGE (p:Player {tm_id: row.tm_id})
            ON CREATE SET p.name = row.player_name
            MERGE (t)-[:OF]->(p)
            FOREACH (_ IN CASE WHEN row.from_club_id IS NOT NULL THEN [1] ELSE [] END |
                MERGE (fc:Club {club_tm_id: row.from_club_id})
                ON CREATE SET fc.name = row.from_club_name
                MERGE (t)-[:FROM]->(fc)
            )
            FOREACH (_ IN CASE WHEN row.to_club_id IS NOT NULL THEN [1] ELSE [] END |
                MERGE (tc:Club {club_tm_id: row.to_club_id})
                ON CREATE SET tc.name = row.to_club_name
                MERGE (t)-[:TO]->(tc)
            )
            """,
            transfers,
            args.batch_size,
        )

        print("Loading PLAYED_FOR...")
        run_batches(
            session,
            """
            UNWIND $batch AS row
            MATCH (p:Player {tm_id: row.tm_id})
            MATCH (c:Club {club_tm_id: row.club_tm_id})
            MERGE (p)-[r:PLAYED_FOR {season: row.season}]->(c)
            SET r.minutes = row.minutes,
                r.appearances = row.appearances,
                r.goals = row.goals,
                r.assists = row.assists
            """,
            played_for,
            args.batch_size,
        )

        print("Loading TEAMMATE...")
        run_batches(
            session,
            """
            UNWIND $batch AS row
            MATCH (p1:Player {tm_id: row.p1})
            MATCH (p2:Player {tm_id: row.p2})
            MERGE (p1)-[r:TEAMMATE {club_tm_id: row.club_tm_id}]-(p2)
            SET r.shared_games = row.shared_games
            """,
            teammates,
            args.batch_size,
        )

        print("\n=== Neo4j Graph Counts ===")
        for label in ("Competition", "Club", "Player", "Transfer"):
            cnt = session.run(f"MATCH (n:{label}) RETURN count(n) AS c").single()["c"]
            print(f"  (:{label:<12}) = {cnt:>8,}")
        for rel in ("IN_COMPETITION", "OF", "FROM", "TO", "PLAYED_FOR", "TEAMMATE"):
            cnt = session.run(f"MATCH ()-[r:{rel}]->() RETURN count(r) AS c").single()["c"]
            print(f"  [:{rel:<14}] = {cnt:>8,}")

    driver.close()
    print("\nDone.")


if __name__ == "__main__":
    main()
