"""Corrections manuelles de player_map et de Neo4j. Relançable sans effet supplémentaire.

À lancer après scripts/build_player_map.py. Avec --neo4j, corrige aussi les sb_id du graphe ;
relancer ensuite lot3.load_passes pour recréer les PASSED_TO des joueurs déplacés.
"""
import argparse
import json
from datetime import datetime
from pathlib import Path

from lot3.common import mongo_db, neo4j_driver

FICHIER = Path(__file__).with_name("corrections.json")


def lire():
    return json.loads(FICHIER.read_text(encoding="utf-8"))


def dates_naissance():
    """{tm_id: date} pour les dates absentes de Transfermarkt."""
    return {d["tm_id"]: datetime.fromisoformat(d["date"]) for d in lire()["dates_naissance"]}


def corriger_mongo(db):
    for c in lire()["joueurs"]:
        tm = db.tm_players.find_one({"tm_id": c["tm_id"]})
        cle = {k: c[k] for k in ("sb_id", "club_sb_id", "season")}
        autre = db.player_map.find_one({"tm_id": c["tm_id"], "sb_id": {"$ne": c["sb_id"]},
                                        "minutes_sb": {"$gt": 0}})
        if tm is None or autre:
            raise SystemExit(f"tm_id {c['tm_id']} absent ou déjà relié à un autre joueur")
        res = db.player_map.update_one(cle, {"$set": {
            "tm_id": c["tm_id"], "tm_name": tm["name"], "method": "correction_lot4",
            "confidence": 1.0, "status": "matched", "unmatched_reason": None}})
        if not res.matched_count:
            raise SystemExit(f"Ligne absente de player_map : {cle}")
        print(f"player_map : {c['sb_id']} -> {tm['name']} (modifié : {res.modified_count})")


def corriger_neo4j(tx, sb_id, tm_id):
    """Déplace sb_id vers le nœud tm_id ; ne supprime que les PASSED_TO et un nœud vidé."""
    if tx.run("MATCH (p:Player {tm_id: $tm}) RETURN p.sb_id AS sb", tm=tm_id).single(strict=True)["sb"] == sb_id:
        return "déjà correct"
    ancien = tx.run("MATCH (p:Player {sb_id: $sb}) RETURN p.tm_id AS tm", sb=sb_id).single()
    if ancien:
        tx.run("MATCH (:Player {sb_id: $sb})-[r:PASSED_TO]-() DELETE r", sb=sb_id).consume()
        if ancien["tm"] is None:
            # sans DETACH : échoue si une autre relation existe encore
            tx.run("MATCH (p:Player {sb_id: $sb}) DELETE p", sb=sb_id).consume()
        else:
            tx.run("MATCH (p:Player {sb_id: $sb}) REMOVE p.sb_id", sb=sb_id).consume()
    tx.run("MATCH (p:Player {tm_id: $tm}) SET p.sb_id = $sb", tm=tm_id, sb=sb_id).consume()
    return "déplacé"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--neo4j", action="store_true", help="corriger aussi le graphe")
    args = parser.parse_args()
    corriger_mongo(mongo_db())
    if args.neo4j:
        with neo4j_driver() as driver, driver.session() as s:
            for c in lire()["joueurs"]:
                print(f"Neo4j : {c['sb_id']} {s.execute_write(corriger_neo4j, c['sb_id'], c['tm_id'])}")
        print("Relancer maintenant : python -m lot3.load_passes")


if __name__ == "__main__":
    main()
