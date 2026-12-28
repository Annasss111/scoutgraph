"""Idempotent Transfermarkt CSV -> MongoDB loader for ScoutGraph.

Aligns identifier field names with player_map:
  - tm_id      : Transfermarkt player ID
  - club_tm_id : Transfermarkt club ID

Uses only modern PyMongo APIs (bulk_write + UpdateOne upsert, count_documents).
Supports --dry-run to validate parsing/filtering without connecting to MongoDB.
"""

from __future__ import annotations

import argparse
import csv
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterable

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DATA_DIR = ROOT / "data"
DEFAULT_LEAGUES = ("ES1", "GB1", "IT1", "FR1")
ALL_COLLECTIONS = ("clubs", "players", "valuations", "transfers", "games", "appearances")


def parse_int(value: str | None) -> int | None:
    if value is None:
        return None
    text = value.strip()
    if not text:
        return None
    try:
        return int(float(text))
    except ValueError:
        return None


def parse_float(value: str | None) -> float | None:
    if value is None:
        return None
    text = value.strip()
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def parse_str(value: str | None) -> str | None:
    if value is None:
        return None
    text = value.strip()
    return text if text else None


def parse_date(value: str | None) -> datetime | None:
    if value is None:
        return None
    text = value.strip()
    if not text:
        return None
    date_part = text[:10]
    try:
        return datetime.strptime(date_part, "%Y-%m-%d").replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def in_year_range(dt: datetime | None, start_year: int, end_year: int) -> bool:
    if dt is None:
        return False
    return start_year <= dt.year <= end_year


def read_csv_rows(path: Path) -> Iterable[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as f:
        yield from csv.DictReader(f)


def flush_bulk(collection: Any, ops: list[Any], stats: dict[str, int]) -> None:
    if not ops:
        return
    result = collection.bulk_write(ops, ordered=False)
    stats["upserted"] += result.upserted_count
    stats["matched"] += result.matched_count
    stats["modified"] += result.modified_count
    ops.clear()


def run_upsert_stream(
    collection: Any,
    items: Iterable[tuple[dict[str, Any], dict[str, Any]]],
    *,
    batch_size: int,
    dry_run: bool,
) -> dict[str, int]:
    stats = {"written_or_planned": 0, "upserted": 0, "matched": 0, "modified": 0}
    if dry_run:
        for _ in items:
            stats["written_or_planned"] += 1
        return stats

    from pymongo import UpdateOne

    ops: list[UpdateOne] = []
    for filter_doc, doc in items:
        ops.append(UpdateOne(filter_doc, {"$set": doc}, upsert=True))
        stats["written_or_planned"] += 1
        if len(ops) >= batch_size:
            flush_bulk(collection, ops, stats)
    flush_bulk(collection, ops, stats)
    return stats


def load_target_club_ids(data_dir: Path, leagues: set[str]) -> set[int]:
    club_ids: set[int] = set()
    for row in read_csv_rows(data_dir / "clubs.csv"):
        comp = parse_str(row.get("domestic_competition_id"))
        cid = parse_int(row.get("club_id"))
        if comp in leagues and cid is not None:
            club_ids.add(cid)
    return club_ids


def iter_clubs(data_dir: Path, leagues: set[str], extra_club_ids: set[int] | None = None):
    for row in read_csv_rows(data_dir / "clubs.csv"):
        cid = parse_int(row.get("club_id"))
        if cid is None:
            continue
        comp = parse_str(row.get("domestic_competition_id"))
        if comp not in leagues and (not extra_club_ids or cid not in extra_club_ids):
            continue
        doc = {
            "club_tm_id": cid,
            "club_code": parse_str(row.get("club_code")),
            "name": parse_str(row.get("name")),
            "domestic_competition_id": comp,
            "squad_size": parse_int(row.get("squad_size")),
            "average_age": parse_float(row.get("average_age")),
            "stadium_name": parse_str(row.get("stadium_name")),
            "stadium_seats": parse_int(row.get("stadium_seats")),
            "last_season": parse_int(row.get("last_season")),
            "url": parse_str(row.get("url")),
        }
        yield {"club_tm_id": cid}, doc


def iter_players(data_dir: Path, leagues: set[str], referenced_tm_ids: set[int] | None = None):
    for row in read_csv_rows(data_dir / "players.csv"):
        tm_id = parse_int(row.get("player_id"))
        if tm_id is None:
            continue
        comp = parse_str(row.get("current_club_domestic_competition_id"))
        if comp not in leagues and (not referenced_tm_ids or tm_id not in referenced_tm_ids):
            continue
        doc = {
            "tm_id": tm_id,
            "first_name": parse_str(row.get("first_name")),
            "last_name": parse_str(row.get("last_name")),
            "name": parse_str(row.get("name")),
            "last_season": parse_int(row.get("last_season")),
            "club_tm_id": parse_int(row.get("current_club_id")),
            "current_club_name": parse_str(row.get("current_club_name")),
            "current_club_domestic_competition_id": comp,
            "country_of_birth": parse_str(row.get("country_of_birth")),
            "country_of_citizenship": parse_str(row.get("country_of_citizenship")),
            "date_of_birth": parse_date(row.get("date_of_birth")),
            "position": parse_str(row.get("position")),
            "sub_position": parse_str(row.get("sub_position")),
            "foot": parse_str(row.get("foot")),
            "height_in_cm": parse_int(row.get("height_in_cm")),
            "market_value_in_eur": parse_int(row.get("market_value_in_eur")),
            "highest_market_value_in_eur": parse_int(row.get("highest_market_value_in_eur")),
            "url": parse_str(row.get("url")),
        }
        yield {"tm_id": tm_id}, doc


def iter_valuations(
    data_dir: Path,
    leagues: set[str],
    start_year: int,
    end_year: int,
    seen_players: set[int] | None = None,
):
    for row in read_csv_rows(data_dir / "player_valuations.csv"):
        comp = parse_str(row.get("player_club_domestic_competition_id"))
        if comp not in leagues:
            continue
        dt = parse_date(row.get("date"))
        if not in_year_range(dt, start_year, end_year):
            continue
        tm_id = parse_int(row.get("player_id"))
        if tm_id is None:
            continue
        if seen_players is not None:
            seen_players.add(tm_id)
        doc = {
            "tm_id": tm_id,
            "date": dt,
            "market_value_in_eur": parse_int(row.get("market_value_in_eur")),
            "club_tm_id": parse_int(row.get("current_club_id")),
            "current_club_name": parse_str(row.get("current_club_name")),
            "competition_id": comp,
        }
        yield {"tm_id": tm_id, "date": dt}, doc


def iter_transfers(
    data_dir: Path,
    target_club_ids: set[int],
    start_year: int,
    end_year: int,
    seen_players: set[int] | None = None,
    seen_clubs: set[int] | None = None,
):
    for row in read_csv_rows(data_dir / "transfers.csv"):
        dt = parse_date(row.get("transfer_date"))
        if not in_year_range(dt, start_year, end_year):
            continue
        from_id = parse_int(row.get("from_club_id"))
        to_id = parse_int(row.get("to_club_id"))
        if from_id not in target_club_ids and to_id not in target_club_ids:
            continue
        tm_id = parse_int(row.get("player_id"))
        if tm_id is None:
            continue
        if seen_players is not None:
            seen_players.add(tm_id)
        if seen_clubs is not None:
            if from_id is not None:
                seen_clubs.add(from_id)
            if to_id is not None:
                seen_clubs.add(to_id)
        doc = {
            "tm_id": tm_id,
            "player_name": parse_str(row.get("player_name")),
            "transfer_date": dt,
            "transfer_season": parse_str(row.get("transfer_season")),
            "from_club_id": from_id,
            "to_club_id": to_id,
            "from_club_name": parse_str(row.get("from_club_name")),
            "to_club_name": parse_str(row.get("to_club_name")),
            "transfer_fee": parse_float(row.get("transfer_fee")),
            "market_value_in_eur": parse_float(row.get("market_value_in_eur")),
        }
        filter_doc = {
            "tm_id": tm_id,
            "transfer_date": dt,
            "from_club_id": from_id,
            "to_club_id": to_id,
        }
        yield filter_doc, doc


def iter_games(data_dir: Path, leagues: set[str], start_year: int, end_year: int):
    for row in read_csv_rows(data_dir / "games.csv"):
        comp = parse_str(row.get("competition_id"))
        if comp not in leagues:
            continue
        dt = parse_date(row.get("date"))
        if not in_year_range(dt, start_year, end_year):
            continue
        game_id = parse_int(row.get("game_id"))
        if game_id is None:
            continue
        doc = {
            "tm_game_id": game_id,
            "competition_id": comp,
            "season": parse_int(row.get("season")),
            "round": parse_str(row.get("round")),
            "date": dt,
            "home_club_id": parse_int(row.get("home_club_id")),
            "away_club_id": parse_int(row.get("away_club_id")),
            "home_club_name": parse_str(row.get("home_club_name")),
            "away_club_name": parse_str(row.get("away_club_name")),
            "home_club_goals": parse_int(row.get("home_club_goals")),
            "away_club_goals": parse_int(row.get("away_club_goals")),
            "stadium": parse_str(row.get("stadium")),
            "attendance": parse_int(row.get("attendance")),
            "referee": parse_str(row.get("referee")),
            "url": parse_str(row.get("url")),
        }
        yield {"tm_game_id": game_id}, doc


def iter_appearances(
    data_dir: Path,
    leagues: set[str],
    start_year: int,
    end_year: int,
    seen_players: set[int] | None = None,
):
    for row in read_csv_rows(data_dir / "appearances.csv"):
        comp = parse_str(row.get("competition_id"))
        if comp not in leagues:
            continue
        dt = parse_date(row.get("date"))
        if not in_year_range(dt, start_year, end_year):
            continue
        app_id = parse_str(row.get("appearance_id"))
        tm_id = parse_int(row.get("player_id"))
        if app_id is None or tm_id is None:
            continue
        if seen_players is not None:
            seen_players.add(tm_id)
        doc = {
            "appearance_id": app_id,
            "tm_game_id": parse_int(row.get("game_id")),
            "tm_id": tm_id,
            "club_tm_id": parse_int(row.get("player_club_id")),
            "player_current_club_id": parse_int(row.get("player_current_club_id")),
            "date": dt,
            "player_name": parse_str(row.get("player_name")),
            "competition_id": comp,
            "yellow_cards": parse_int(row.get("yellow_cards")),
            "red_cards": parse_int(row.get("red_cards")),
            "goals": parse_int(row.get("goals")),
            "assists": parse_int(row.get("assists")),
            "minutes_played": parse_int(row.get("minutes_played")),
        }
        yield {"appearance_id": app_id}, doc


def ensure_indexes(db: Any, selected: set[str]) -> None:
    if "clubs" in selected:
        db.tm_clubs.create_index("club_tm_id", unique=True)
        db.tm_clubs.create_index("domestic_competition_id")
    if "players" in selected:
        db.tm_players.create_index("tm_id", unique=True)
        db.tm_players.create_index("club_tm_id")
        db.tm_players.create_index("current_club_domestic_competition_id")
    if "valuations" in selected:
        db.tm_valuations.create_index([("tm_id", 1), ("date", 1)], unique=True)
        db.tm_valuations.create_index([("competition_id", 1), ("date", 1)])
    if "transfers" in selected:
        db.tm_transfers.create_index(
            [("tm_id", 1), ("transfer_date", 1), ("from_club_id", 1), ("to_club_id", 1)],
            unique=True,
        )
        db.tm_transfers.create_index("from_club_id")
        db.tm_transfers.create_index("to_club_id")
        db.tm_transfers.create_index("transfer_date")
    if "games" in selected:
        db.tm_games.create_index("tm_game_id", unique=True)
        db.tm_games.create_index([("competition_id", 1), ("date", 1)])
    if "appearances" in selected:
        db.tm_appearances.create_index("appearance_id", unique=True)
        db.tm_appearances.create_index([("tm_id", 1), ("date", 1)])
        db.tm_appearances.create_index("tm_game_id")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Idempotently load Transfermarkt CSVs into MongoDB (ScoutGraph)."
    )
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR)
    parser.add_argument(
        "--mongo-uri",
        default=os.environ.get("MONGO_URI", "mongodb://localhost:27017"),
    )
    parser.add_argument("--db", default=os.environ.get("MONGO_DB", "scoutgraph"))
    parser.add_argument("--leagues", nargs="+", default=list(DEFAULT_LEAGUES))
    parser.add_argument("--start-year", type=int, default=2015)
    parser.add_argument("--end-year", type=int, default=2018)
    parser.add_argument(
        "--collections",
        nargs="+",
        choices=ALL_COLLECTIONS,
        default=list(ALL_COLLECTIONS),
    )
    parser.add_argument("--batch-size", type=int, default=1000)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Parse and count records without connecting to MongoDB.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    data_dir: Path = args.data_dir
    if not data_dir.exists():
        raise SystemExit(f"Data directory not found: {data_dir}")

    leagues = set(args.leagues)
    selected = set(args.collections)
    target_club_ids = load_target_club_ids(data_dir, leagues)

    db = None
    client = None
    if not args.dry_run:
        from pymongo import MongoClient

        client = MongoClient(args.mongo_uri, serverSelectionTimeoutMS=5000)
        client.admin.command("ping")
        db = client[args.db]
        ensure_indexes(db, selected)

    mode = "DRY-RUN" if args.dry_run else f"MongoDB ({args.db})"
    print(
        f"Loading Transfermarkt [{mode}] | leagues={sorted(leagues)} "
        f"| years={args.start_year}-{args.end_year}"
    )

    seen_players: set[int] = set()
    seen_clubs: set[int] = set()

    def load_step(
        key: str,
        mongo_name: str,
        factory: Callable[[], Iterable[tuple[dict[str, Any], dict[str, Any]]]],
    ) -> None:
        if key not in selected:
            return
        coll = None if args.dry_run else db[mongo_name]
        stats = run_upsert_stream(
            coll,
            factory(),
            batch_size=args.batch_size,
            dry_run=args.dry_run,
        )
        if args.dry_run:
            print(f"  {mongo_name:<16} planned={stats['written_or_planned']:>8,}")
        else:
            total = coll.count_documents({})
            print(
                f"  {mongo_name:<16} processed={stats['written_or_planned']:>8,} "
                f"upserted={stats['upserted']:>8,} matched={stats['matched']:>8,} "
                f"modified={stats['modified']:>8,} total={total:>8,}"
            )

    # Load time-scoped collections first so referenced players/clubs are captured.
    load_step(
        "valuations",
        "tm_valuations",
        lambda: iter_valuations(data_dir, leagues, args.start_year, args.end_year, seen_players),
    )
    load_step(
        "transfers",
        "tm_transfers",
        lambda: iter_transfers(
            data_dir, target_club_ids, args.start_year, args.end_year, seen_players, seen_clubs
        ),
    )
    load_step(
        "games",
        "tm_games",
        lambda: iter_games(data_dir, leagues, args.start_year, args.end_year),
    )
    load_step(
        "appearances",
        "tm_appearances",
        lambda: iter_appearances(data_dir, leagues, args.start_year, args.end_year, seen_players),
    )
    load_step(
        "clubs",
        "tm_clubs",
        lambda: iter_clubs(data_dir, leagues, seen_clubs),
    )
    load_step(
        "players",
        "tm_players",
        lambda: iter_players(data_dir, leagues, seen_players),
    )

    if client is not None:
        client.close()
    print("Done.")


if __name__ == "__main__":
    main()
