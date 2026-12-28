"""Calcule les scores de toutes les équipes, les écrit dans MongoDB et regroupe les styles."""
from pymongo import UpdateOne
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler

from lot3.common import mongo_db, neo4j_driver
from lot3.metrics import team_metrics
from lot3.network import analyze, teams

FEATURES = ["passes", "density", "top3_share", "reciprocity"]


def main(n_styles=4):
    db = mongo_db()
    rows = []
    with neo4j_driver() as driver, driver.session() as s:
        for club, season in teams(s):
            key = {"club_sb_id": club, "season": season}
            scores = analyze(s, club, season)
            ops = [UpdateOne({"sb_id": i, **key}, {"$set": v}) for i, v in scores.items()]
            matched = db.player_season.bulk_write(ops).matched_count
            if matched < len(ops):
                print(f"Équipe {club} : {len(ops) - matched} joueurs absents de player_season")
            edges = [(d["from_sb_id"], d["to_sb_id"], d["passes_count"]) for d in db.pass_edges.find(key)]
            rows.append({**key, **team_metrics(edges)})
    if not rows:
        raise SystemExit("Aucune relation PASSED_TO : lancer load_passes d'abord.")
    x = StandardScaler().fit_transform([[r[f] for f in FEATURES] for r in rows])
    labels = KMeans(min(n_styles, len(rows)), n_init=10, random_state=42).fit_predict(x)
    for row, label in zip(rows, labels):
        row["style"] = int(label)
        db.team_style.replace_one(
            {"club_sb_id": row["club_sb_id"], "season": row["season"]}, row, upsert=True)
    print(f"{len(rows)} équipes analysées")


if __name__ == "__main__":
    main()
