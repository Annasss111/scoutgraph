"""Manual audit helper for player_map (200-player stratified sample -> Precision & Recall).

Subcommands:
  export : sample up to 200 players (random_state=42) -> data/audit_player_map_200.csv
  score  : compute Precision (target >= 95%) and Recall from the annotated CSV.

Usage:
  python scripts/audit_player_map.py export
  python scripts/audit_player_map.py score --csv data/audit_player_map_200.csv
"""

from __future__ import annotations

import argparse
import csv
import os
import random
from collections import defaultdict
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass

from pymongo import MongoClient

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CSV = ROOT / "data" / "audit_player_map_200.csv"
CSV_FIELDS = [
    "sb_id",
    "tm_id",
    "sb_name",
    "tm_name",
    "club_sb_id",
    "club_tm_id",
    "competition",
    "season",
    "method",
    "confidence",
    "status",
    "unmatched_reason",
    "minutes_sb",
    "is_correct",
    "notes",
]


def stratified_sample(docs: list[dict], sample_size: int = 200, seed: int = 42) -> list[dict]:
    """Reproducible stratified sample across (competition, method/status)."""
    rng = random.Random(seed)
    if len(docs) <= sample_size:
        out = list(docs)
        rng.shuffle(out)
        return out

    strata: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for d in docs:
        key = (str(d.get("competition") or "unknown"), str(d.get("method") or d.get("status") or "unknown"))
        strata[key].append(d)

    for bucket in strata.values():
        rng.shuffle(bucket)

    total = len(docs)
    chosen: list[dict] = []
    remainders: list[dict] = []
    for key in sorted(strata.keys()):
        bucket = strata[key]
        k = max(1, round(sample_size * len(bucket) / total))
        chosen.extend(bucket[:k])
        remainders.extend(bucket[k:])

    if len(chosen) > sample_size:
        rng.shuffle(chosen)
        chosen = chosen[:sample_size]
    elif len(chosen) < sample_size:
        rng.shuffle(remainders)
        chosen.extend(remainders[: sample_size - len(chosen)])
    return chosen


def compute_metrics(rows: list[dict[str, str]]) -> dict[str, float | int]:
    """Compute Precision = TP/(TP+FP) and Recall = TP/(TP+FN) from annotated audit rows.

    Convention for manual column `is_correct`:
      - Matched row:   1 = true match (TP), 0 = wrong match (FP)
      - Unmatched row: 1 = correctly left unmatched (TN), 0 = missed match that exists (FN)
    """
    tp = fp = fn = tn = 0
    for row in rows:
        flag = str(row.get("is_correct", "")).strip()
        if flag not in ("0", "1"):
            continue
        is_ok = flag == "1"
        is_matched = str(row.get("status", "")).strip() == "matched"
        if is_matched and is_ok:
            tp += 1
        elif is_matched and not is_ok:
            fp += 1
        elif not is_matched and is_ok:
            tn += 1
        else:
            fn += 1

    precision = (tp / (tp + fp)) if (tp + fp) else 0.0
    recall = (tp / (tp + fn)) if (tp + fn) else 0.0
    return {
        "annotated": tp + fp + tn + fn,
        "tp": tp,
        "fp": fp,
        "tn": tn,
        "fn": fn,
        "precision": precision,
        "recall": recall,
    }


def cmd_export(args: argparse.Namespace) -> None:
    client = MongoClient(args.mongo_uri, serverSelectionTimeoutMS=5000)
    client.admin.command("ping")
    db = client[args.db]
    docs = list(db.player_map.find({}, {"_id": 0}))
    client.close()

    if not docs:
        raise SystemExit("player_map is empty. Run scripts/build_player_map.py first.")

    sample = stratified_sample(docs, sample_size=args.size, seed=args.seed)
    args.csv.parent.mkdir(parents=True, exist_ok=True)
    with args.csv.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDS, extrasaction="ignore")
        writer.writeheader()
        for d in sample:
            row = {k: d.get(k, "") for k in CSV_FIELDS}
            row["is_correct"] = ""
            row["notes"] = ""
            writer.writerow(row)
    print(f"Exported {len(sample)} players (seed={args.seed}) -> {args.csv}")


def cmd_score(args: argparse.Namespace) -> None:
    if not args.csv.exists():
        raise SystemExit(f"Audit CSV not found: {args.csv}")
    with args.csv.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))

    m = compute_metrics(rows)
    target_ok = m["precision"] >= 0.95
    print(f"=== Audit Metrics ({args.csv.name}) ===")
    print(f"  Annotated : {m['annotated']} / {len(rows)}")
    print(f"  TP={m['tp']}  FP={m['fp']}  TN={m['tn']}  FN={m['fn']}")
    print(f"  Precision : {m['precision'] * 100:.2f}%  (target >= 95%: {'PASS' if target_ok else 'NEEDS TUNING'})")
    print(f"  Recall    : {m['recall'] * 100:.2f}%")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Export and score the 200-player player_map audit.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_exp = sub.add_parser("export")
    p_exp.add_argument("--mongo-uri", default=os.environ.get("MONGO_URI", "mongodb://localhost:27017"))
    p_exp.add_argument("--db", default=os.environ.get("MONGO_DB", "scoutgraph"))
    p_exp.add_argument("--size", type=int, default=200)
    p_exp.add_argument("--seed", type=int, default=42)
    p_exp.add_argument("--csv", type=Path, default=DEFAULT_CSV)
    p_exp.set_defaults(func=cmd_export)

    p_scr = sub.add_parser("score")
    p_scr.add_argument("--csv", type=Path, default=DEFAULT_CSV)
    p_scr.set_defaults(func=cmd_score)

    return parser.parse_args()


def main() -> None:
    args = parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
