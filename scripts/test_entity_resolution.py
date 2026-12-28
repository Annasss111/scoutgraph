"""Self-contained smoke test for the ScoutGraph entity resolution pipeline.

Tests tricky cases without waiting for Salma's StatsBomb data and without modifying MongoDB:
  1. Club overrides (Atletico Madrid -> 13, PSG -> 583) & fuzzy club matching
  2. Match date +-1 day timezone tolerance
  3. Exact player match, accented name, nickname ("Chicharito"), fuzzy + nationality
  4. Ambiguous homonym -> unmatched_reason="homonymie_ambigue"
  5. Missing player -> unmatched_reason="absent_transfermarkt"
  6. Unmapped club -> unmatched_reason="club_non_mappe"
  7. Audit precision/recall computation (target >= 95%)
"""

from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from audit_player_map import compute_metrics
from build_player_map import match_player_in_club
from match_clubs_games import (
    DEFAULT_OVERRIDES,
    load_overrides,
    match_club,
    match_game,
    normalize_club_name,
    normalize_name,
)


def make_tm_candidate(tm_id: int, name: str, nat: str, minutes: int) -> dict:
    return {
        "tm_id": tm_id,
        "name": name,
        "country_of_citizenship": nat,
        "minutes_tm": minutes,
        "_norm_name": normalize_name(name),
        "_norm_nat": normalize_name(nat),
    }


def main() -> None:
    overrides = load_overrides(DEFAULT_OVERRIDES)
    tm_clubs = [
        {"club_tm_id": 131, "name": "FC Barcelona", "domestic_competition_id": "ES1"},
        {"club_tm_id": 13, "name": "Atlético de Madrid", "domestic_competition_id": "ES1"},
        {"club_tm_id": 583, "name": "Paris Saint-Germain", "domestic_competition_id": "FR1"},
    ]
    for c in tm_clubs:
        c["_norm_raw"] = normalize_name(c["name"])
        c["_norm_core"] = normalize_club_name(c["name"])
    tm_by_id = {c["club_tm_id"]: c for c in tm_clubs}

    # 1. Club matching
    c1 = match_club(217, "Barcelona", tm_clubs, tm_by_id, overrides)
    c2 = match_club(212, "Atletico Madrid", tm_clubs, tm_by_id, overrides)
    c3 = match_club(524, "PSG", tm_clubs, tm_by_id, overrides)
    assert c1["club_tm_id"] == 131 and c2["club_tm_id"] == 13 and c3["club_tm_id"] == 583

    # 2. Game matching (+-1 day tolerance)
    tm_games_by_pair = {
        (131, 13): [{"tm_game_id": 999999, "date": datetime(2016, 1, 30, tzinfo=timezone.utc)}]
    }
    gm = match_game(
        {
            "match_id": 1001,
            "match_date": "2016-01-31",
            "competition": "La Liga",
            "season": "2015/2016",
            "home_team_id": 217,
            "away_team_id": 212,
        },
        {217: 131, 212: 13},
        tm_games_by_pair,
        date_tolerance_days=1,
    )
    assert gm["status"] == "matched" and gm["tm_game_id"] == 999999 and gm["date_diff_days"] == 1

    # 3. Player matching cascade
    barca_roster = [
        make_tm_candidate(28003, "Lionel Messi", "Argentina", 2700),
        make_tm_candidate(68290, "Neymar", "Brazil", 2900),
        make_tm_candidate(50935, "Chicharito", "Mexico", 1800),
        make_tm_candidate(10001, "Juan García", "Spain", 500),
        make_tm_candidate(10002, "Juan García", "Spain", 520),
    ]

    # Exact + accented / token fuzzy
    r_messi = match_player_in_club(
        {"sb_id": 5503, "sb_name": "Lionel Andrés Messi Cuccittini", "club_sb_id": 217, "country": "Argentina", "minutes_sb": 2730},
        barca_roster,
        131,
    )
    assert r_messi["status"] == "matched" and r_messi["tm_id"] == 28003

    # Nickname match
    r_chicha = match_player_in_club(
        {"sb_id": 6000, "sb_name": "Javier Hernández Balcázar", "player_nickname": "Chicharito", "club_sb_id": 217, "country": "Mexico", "minutes_sb": 1750},
        barca_roster,
        131,
    )
    assert r_chicha["status"] == "matched" and r_chicha["tm_id"] == 50935 and r_chicha["method"] == "exact_nickname_club"

    # Ambiguous homonym
    r_homo = match_player_in_club(
        {"sb_id": 7000, "sb_name": "Juan García", "club_sb_id": 217, "country": "Spain", "minutes_sb": 510},
        barca_roster,
        131,
    )
    assert r_homo["status"] == "unmatched" and r_homo["unmatched_reason"] == "homonymie_ambigue"

    # Absent from Transfermarkt
    r_absent = match_player_in_club(
        {"sb_id": 8000, "sb_name": "Zzz Unknown Youth", "club_sb_id": 217, "country": "France", "minutes_sb": 450},
        barca_roster,
        131,
    )
    assert r_absent["status"] == "unmatched" and r_absent["unmatched_reason"] == "absent_transfermarkt"

    # Unmapped club
    r_noclub = match_player_in_club(
        {"sb_id": 9000, "sb_name": "Some Player", "club_sb_id": 99999, "minutes_sb": 100},
        [],
        None,
    )
    assert r_noclub["status"] == "unmatched" and r_noclub["unmatched_reason"] == "club_non_mappe"

    # 4. Audit precision/recall metrics
    audit_rows = [{"status": "matched", "is_correct": "1"}] * 19 + [
        {"status": "matched", "is_correct": "0"},
    ]
    metrics = compute_metrics(audit_rows)
    assert metrics["precision"] == 0.95 and metrics["tp"] == 19 and metrics["fp"] == 1

    print("ALL ENTITY RESOLUTION TESTS PASSED!")
    print(f"  Club overrides : OK (Barcelona=131, Atletico=13, PSG=583)")
    print(f"  Game date +-1d : OK (tm_game_id={gm['tm_game_id']})")
    print(f"  Messi fuzzy    : {r_messi['method']} conf={r_messi['confidence']}")
    print(f"  Chicharito     : {r_chicha['method']} conf={r_chicha['confidence']}")
    print(f"  Homonym        : status={r_homo['status']} reason={r_homo['unmatched_reason']}")
    print(f"  Absent player  : status={r_absent['status']} reason={r_absent['unmatched_reason']}")
    print(f"  Unmapped club  : status={r_noclub['status']} reason={r_noclub['unmatched_reason']}")
    print(f"  Audit precision: {metrics['precision'] * 100:.1f}% (target >= 95%)")


if __name__ == "__main__":
    main()
