"""Day 1 check: Verify Transfermarkt 2015-2018 coverage for the 4 ScoutGraph leagues.

Uses only the Python standard library (no pandas required).
Expected CSV directory: data/ (relative to the repository root).
"""

from __future__ import annotations

import csv
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"

TARGET_LEAGUES = {
    "ES1": "La Liga",
    "GB1": "Premier League",
    "IT1": "Serie A",
    "FR1": "Ligue 1",
}
TARGET_YEARS = {"2015", "2016", "2017", "2018"}
JUNE_2016_MONTHS = {"2016-05", "2016-06", "2016-07"}
JUNE_2018_MONTHS = {"2018-05", "2018-06", "2018-07"}


def load_clubs() -> tuple[dict[str, str], dict[str, set[str]]]:
    """Return (club_id -> league_code, league_code -> set of club_ids) for target leagues."""
    club_to_league: dict[str, str] = {}
    league_clubs: dict[str, set[str]] = defaultdict(set)
    with (DATA_DIR / "clubs.csv").open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            comp = row.get("domestic_competition_id", "").strip()
            if comp in TARGET_LEAGUES:
                cid = row["club_id"].strip()
                club_to_league[cid] = comp
                league_clubs[comp].add(cid)
    return club_to_league, league_clubs


def check_players() -> tuple[dict[str, set[str]], Counter[str]]:
    """Count players whose current club is in the 4 leagues."""
    players_by_league: dict[str, set[str]] = defaultdict(set)
    active_since_2015: Counter[str] = Counter()
    with (DATA_DIR / "players.csv").open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            comp = row.get("current_club_domestic_competition_id", "").strip()
            if comp not in TARGET_LEAGUES:
                continue
            pid = row["player_id"].strip()
            players_by_league[comp].add(pid)
            last_season = row.get("last_season", "").strip()
            if last_season.isdigit() and int(last_season) >= 2015:
                active_since_2015[comp] += 1
    return players_by_league, active_since_2015


def check_valuations() -> None:
    """Analyze player_valuations.csv for 2015-2018 and June 2016 / June 2018 windows."""
    rows_by_year_all: Counter[str] = Counter()
    rows_by_year_league: dict[str, Counter[str]] = defaultdict(Counter)
    june_2016_rows: Counter[str] = Counter()
    june_2018_rows: Counter[str] = Counter()

    # Track distinct players with a valuation recorded in a target league in 2016 / 2018
    players_2016: dict[str, set[str]] = defaultdict(set)
    players_2018: dict[str, set[str]] = defaultdict(set)
    players_2016_any: set[str] = set()
    players_2018_any: set[str] = set()

    with (DATA_DIR / "player_valuations.csv").open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            date_str = row.get("date", "").strip()
            if len(date_str) < 7:
                continue
            year = date_str[:4]
            if year not in TARGET_YEARS:
                continue
            ym = date_str[:7]
            pid = row.get("player_id", "").strip()
            comp = row.get("player_club_domestic_competition_id", "").strip()

            rows_by_year_all[year] += 1
            if comp in TARGET_LEAGUES:
                rows_by_year_league[comp][year] += 1
                if ym in JUNE_2016_MONTHS:
                    june_2016_rows[comp] += 1
                if ym in JUNE_2018_MONTHS:
                    june_2018_rows[comp] += 1
                if year == "2016":
                    players_2016[comp].add(pid)
                    players_2016_any.add(pid)
                elif year == "2018":
                    players_2018[comp].add(pid)
                    players_2018_any.add(pid)

    print("\n=== 2. PLAYER VALUATIONS (2015-2018) ===")
    print("All leagues total rows by year:")
    for y in sorted(TARGET_YEARS):
        print(f"  {y}: {rows_by_year_all[y]:,}")

    print("\nTarget 4 leagues rows by year:")
    print(f"  {'League':<16} {'2015':>8} {'2016':>8} {'2017':>8} {'2018':>8} {'May-Jul 16':>12} {'May-Jul 18':>12}")
    for code, name in TARGET_LEAGUES.items():
        c = rows_by_year_league[code]
        print(
            f"  {name:<16} {c['2015']:>8,} {c['2016']:>8,} {c['2017']:>8,} {c['2018']:>8,}"
            f" {june_2016_rows[code]:>12,} {june_2018_rows[code]:>12,}"
        )

    print("\nDistinct players with valuations in 2016 AND 2018:")
    for code, name in TARGET_LEAGUES.items():
        both = len(players_2016[code] & players_2018[code])
        print(
            f"  {name:<16} 2016={len(players_2016[code]):>5,}  "
            f"2018={len(players_2018[code]):>5,}  both={both:>5,}"
        )
    both_any = len(players_2016_any & players_2018_any)
    print(
        f"  {'TOTAL (union)':<16} 2016={len(players_2016_any):>5,}  "
        f"2018={len(players_2018_any):>5,}  both={both_any:>5,}"
    )


def check_transfers(club_to_league: dict[str, str]) -> None:
    """Analyze transfers.csv for 2015-2018 involving clubs in the 4 target leagues."""
    total_by_year: Counter[str] = Counter()
    paid_by_year: Counter[str] = Counter()
    target_by_year: Counter[str] = Counter()
    target_paid_by_year: Counter[str] = Counter()
    target_by_league: Counter[str] = Counter()
    target_paid_by_league: Counter[str] = Counter()

    with (DATA_DIR / "transfers.csv").open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            date_str = row.get("transfer_date", "").strip()
            if len(date_str) < 4:
                continue
            year = date_str[:4]
            if year not in TARGET_YEARS:
                continue

            fee_raw = row.get("transfer_fee", "").strip()
            try:
                fee = float(fee_raw) if fee_raw else 0.0
            except ValueError:
                fee = 0.0
            is_paid = fee > 0

            total_by_year[year] += 1
            if is_paid:
                paid_by_year[year] += 1

            from_id = row.get("from_club_id", "").strip()
            to_id = row.get("to_club_id", "").strip()
            leagues = set()
            if from_id in club_to_league:
                leagues.add(club_to_league[from_id])
            if to_id in club_to_league:
                leagues.add(club_to_league[to_id])

            if leagues:
                target_by_year[year] += 1
                if is_paid:
                    target_paid_by_year[year] += 1
                for lg in leagues:
                    target_by_league[lg] += 1
                    if is_paid:
                        target_paid_by_league[lg] += 1

    print("\n=== 3. TRANSFERS (2015-2018) ===")
    print(f"  {'Year':<6} {'All':>8} {'All paid':>10} {'4-league':>10} {'4-lg paid':>10}")
    for y in sorted(TARGET_YEARS):
        print(
            f"  {y:<6} {total_by_year[y]:>8,} {paid_by_year[y]:>10,}"
            f" {target_by_year[y]:>10,} {target_paid_by_year[y]:>10,}"
        )

    print("\nTransfers involving each target league (2015-2018 combined):")
    for code, name in TARGET_LEAGUES.items():
        print(
            f"  {name:<16} total={target_by_league[code]:>5,}  "
            f"paid={target_paid_by_league[code]:>5,}"
        )


def main() -> None:
    if not DATA_DIR.exists():
        raise SystemExit(f"Data directory not found: {DATA_DIR}")

    print(f"Checking Transfermarkt CSV coverage in: {DATA_DIR}")
    club_to_league, league_clubs = load_clubs()
    players_by_league, active_since_2015 = check_players()

    print("\n=== 1. CLUBS & PLAYERS (4 target leagues) ===")
    for code, name in TARGET_LEAGUES.items():
        print(
            f"  {name:<16} ({code}): clubs={len(league_clubs[code]):>3}, "
            f"players={len(players_by_league[code]):>5,}, "
            f"last_season>=2015={active_since_2015[code]:>5,}"
        )

    check_valuations()
    check_transfers(club_to_league)
    print("\nDone.")


if __name__ == "__main__":
    main()
