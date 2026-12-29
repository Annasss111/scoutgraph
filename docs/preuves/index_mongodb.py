"""ET3 : requêtes avec et sans index, en lecture seule (aucun index n'est supprimé).

python docs/preuves/index_mongodb.py   (depuis la racine du dépôt)
Sans index : la lecture complète est imposée avec hint {$natural: 1}.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from lot3.common import mongo_db

REPETITIONS = 3


def mesurer(db, collection, filtre, tri=None, sans_index=False):
    commande = {"find": collection, "filter": filtre}
    if tri:
        commande["sort"] = tri
    if sans_index:
        commande["hint"] = {"$natural": 1}
    plan = db.command("explain", commande, verbosity="executionStats")
    etape = plan["queryPlanner"]["winningPlan"]
    etape = etape.get("queryPlan", etape)
    while "inputStage" in etape:
        etape = etape["inputStage"]
    s = plan["executionStats"]
    return etape["stage"], s["executionTimeMillis"], s["totalDocsExamined"], s["nReturned"]


def main():
    db = mongo_db()
    joueur = db.events.find_one({"player.id": {"$exists": True}})["player"]["id"]
    print(f"events : {db.events.estimated_document_count()} documents. Temps : médiane de {REPETITIONS} mesures.\n")
    print(f"{'Requête':<42}{'Mode':<12}{'Plan':<10}{'ms':>7}{'Documents lus':>15}{'Rendus':>8}")
    for nom, c, f, t in (
            ("Passes d'un joueur (events)", "events", {"player.id": joueur, "type.name": "Pass"}, None),
            ("Tirs de la Liga (events)", "events", {"competition_id": 11, "type.name": "Shot"}, None),
            ("Passes d'une équipe (pass_edges)", "pass_edges", {"club_sb_id": 217, "season": "2015/2016"}, None),
            ("Classement de la Liga (player_season)", "player_season", {"competition": "La Liga", "minutes_sb": {"$gte": 90}},
             {"goals_per90": -1})):
        for mode, sans in (("sans index", True), ("avec index", False)):
            m = sorted((mesurer(db, c, f, t, sans) for _ in range(REPETITIONS)), key=lambda x: x[1])[REPETITIONS // 2]
            print(f"{nom:<42}{mode:<12}{m[0]:<10}{m[1]:>7}{m[2]:>15}{m[3]:>8}")


if __name__ == "__main__":
    main()
