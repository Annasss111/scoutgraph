"""Applique la validation de schema ($jsonSchema), mesure explain() sans puis avec index (ET3)."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv
from pymongo import ASCENDING, DESCENDING, MongoClient

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")


def get_plan_stage(plan: dict) -> str:
    if not isinstance(plan, dict):
        return "UNKNOWN"
    stage = plan.get("stage", "")
    if stage in ("COLLSCAN", "IXSCAN"):
        return stage
    if "inputStage" in plan:
        return get_plan_stage(plan["inputStage"])
    if "inputStages" in plan and plan["inputStages"]:
        return get_plan_stage(plan["inputStages"][0])
    return stage or "UNKNOWN"


def run_explain(db, collection: str, query: dict, sort_spec: list | None = None) -> dict:
    cmd = {"find": collection, "filter": query}
    if sort_spec:
        cmd["sort"] = dict(sort_spec)
    res = db.command("explain", cmd, verbosity="executionStats")
    stats = res["executionStats"]
    winning = res["queryPlanner"]["winningPlan"]
    return {
        "stage": get_plan_stage(winning),
        "time_ms": stats["executionTimeMillis"],
        "docs_examined": stats["totalDocsExamined"],
        "keys_examined": stats["totalKeysExamined"],
        "returned": stats["nReturned"],
    }


def apply_schema_validation(db) -> None:
    schemas = {
        "matches": {
            "$jsonSchema": {
                "bsonType": "object",
                "required": [
                    "match_id",
                    "match_date",
                    "competition_id",
                    "competition",
                    "season",
                    "home_team",
                    "away_team",
                ],
                "properties": {
                    "match_id": {"bsonType": ["int", "long"]},
                    "match_date": {"bsonType": "string"},
                    "competition_id": {"bsonType": ["int", "long"]},
                    "competition": {"bsonType": "string"},
                    "season": {"bsonType": "string"},
                    "home_score": {"bsonType": ["int", "long"]},
                    "away_score": {"bsonType": ["int", "long"]},
                },
            }
        },
        "lineups": {
            "$jsonSchema": {
                "bsonType": "object",
                "required": ["match_id", "team_id", "team_name", "lineup"],
                "properties": {
                    "match_id": {"bsonType": ["int", "long"]},
                    "team_id": {"bsonType": ["int", "long"]},
                    "team_name": {"bsonType": "string"},
                    "lineup": {"bsonType": "array"},
                },
            }
        },
        "events": {
            "$jsonSchema": {
                "bsonType": "object",
                "required": ["event_id", "match_id", "competition_id", "season", "type"],
                "properties": {
                    "event_id": {"bsonType": "string"},
                    "match_id": {"bsonType": ["int", "long"]},
                    "competition_id": {"bsonType": ["int", "long"]},
                    "season": {"bsonType": "string"},
                    "type": {"bsonType": "object"},
                },
            }
        },
        "player_season": {
            "$jsonSchema": {
                "bsonType": "object",
                "required": [
                    "sb_id",
                    "sb_name",
                    "club_sb_id",
                    "club_name",
                    "competition",
                    "season",
                    "minutes_sb",
                    "goals_per90",
                ],
                "properties": {
                    "sb_id": {"bsonType": ["int", "long"]},
                    "sb_name": {"bsonType": "string"},
                    "club_sb_id": {"bsonType": ["int", "long"]},
                    "club_name": {"bsonType": "string"},
                    "competition": {"bsonType": "string"},
                    "season": {"bsonType": "string"},
                    "minutes_sb": {"bsonType": ["double", "int", "long"]},
                    "position": {"bsonType": ["string", "null"]},
                    "goals_per90": {"bsonType": ["double", "int", "long"]},
                },
            }
        },
        "pass_edges": {
            "$jsonSchema": {
                "bsonType": "object",
                "required": ["from_sb_id", "to_sb_id", "club_sb_id", "season", "passes_count"],
                "properties": {
                    "from_sb_id": {"bsonType": ["int", "long"]},
                    "to_sb_id": {"bsonType": ["int", "long"]},
                    "club_sb_id": {"bsonType": ["int", "long"]},
                    "season": {"bsonType": "string"},
                    "passes_count": {"bsonType": ["int", "long"]},
                },
            }
        },
    }

    for col_name, validator in schemas.items():
        db.command(
            {
                "collMod": col_name,
                "validator": validator,
                "validationLevel": "moderate",
                "validationAction": "error",
            }
        )
        print(f"  Schema valide sur : {col_name}")


def create_query_indexes(db) -> None:
    db.matches.create_index([("competition", ASCENDING), ("season", ASCENDING)])
    db.matches.create_index([("match_date", ASCENDING)])
    db.lineups.create_index([("lineup.player_id", ASCENDING)])
    db.events.create_index([("match_id", ASCENDING), ("type.name", ASCENDING)])
    db.events.create_index([("competition_id", ASCENDING), ("type.name", ASCENDING)])
    db.events.create_index([("player.id", ASCENDING), ("type.name", ASCENDING)])
    db.events.create_index([("team.id", ASCENDING), ("type.name", ASCENDING)])
    db.player_season.create_index(
        [("competition", ASCENDING), ("position", ASCENDING), ("minutes_sb", DESCENDING)]
    )
    db.player_season.create_index([("goals_per90", DESCENDING)])
    db.pass_edges.create_index([("club_sb_id", ASCENDING), ("season", ASCENDING)])
    print("  Tous les index secondaires ont ete crees.")


def drop_secondary_indexes(db) -> None:
    """Supprime les index non-uniques pour mesurer l'etat SANS index."""
    for col_name in ("matches", "lineups", "events", "player_season", "pass_edges"):
        col = db[col_name]
        for idx_name, idx_info in list(col.index_information().items()):
            if idx_name == "_id_" or idx_info.get("unique"):
                continue
            col.drop_index(idx_name)


def main() -> None:
    mongo_uri = os.environ.get("MONGO_URI", "mongodb://localhost:27017/?directConnection=true")
    mongo_db = os.environ.get("MONGO_DB", "scoutgraph")
    db = MongoClient(mongo_uri)[mongo_db]

    print("1. Application de la validation de schema ($jsonSchema)...")
    apply_schema_validation(db)

    # Trouver un player.id reel present dans events (ex: Messi ou le 1er joueur trouve)
    sample_ev = db.events.find_one({"player.id": {"$exists": True}}, {"player.id": 1})
    sample_player_id = sample_ev["player"]["id"] if sample_ev else 5503

    benchmarks = [
        (
            "Events par joueur et type (Pass)",
            "events",
            {"player.id": sample_player_id, "type.name": "Pass"},
            None,
        ),
        (
            "Events par competition et type (Shot)",
            "events",
            {"competition_id": 11, "type.name": "Shot"},
            None,
        ),
        (
            "Classement player_season par ligue/minutes",
            "player_season",
            {"competition": "La Liga", "minutes_sb": {"$gte": 90}},
            [("goals_per90", DESCENDING)],
        ),
    ]

    print("\n2. Mesure explain() SANS index secondaires...")
    drop_secondary_indexes(db)
    before = {name: run_explain(db, col, q, s) for name, col, q, s in benchmarks}

    print("\n3. Creation des index secondaires...")
    create_query_indexes(db)

    print("\n4. Mesure explain() AVEC index secondaires...")
    after = {name: run_explain(db, col, q, s) for name, col, q, s in benchmarks}

    print("\n=== COMPARATIF EXPLAIN() (ET3) ===")
    for name, _, _, _ in benchmarks:
        b = before[name]
        a = after[name]
        print(f"\nRequete : {name}")
        print(
            f"  SANS index -> stage={b['stage']:8s} | time={b['time_ms']} ms | "
            f"docs_examined={b['docs_examined']:,} | returned={b['returned']}"
        )
        print(
            f"  AVEC index -> stage={a['stage']:8s} | time={a['time_ms']} ms | "
            f"docs_examined={a['docs_examined']:,} | returned={a['returned']}"
        )


if __name__ == "__main__":
    main()