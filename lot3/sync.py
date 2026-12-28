"""Change stream : player_season (MongoDB) -> Neo4j."""
from lot3.common import mongo_db, neo4j_driver

UPSERT = """
MERGE (p:Player {sb_id: $sb_id})
MERGE (t:Team {club_sb_id: $club})
MERGE (p)-[r:SEASON_STATS {season: $season}]->(t)
SET r += $props
"""
KEYS = {"_id", "sb_id", "club_sb_id", "season"}


def to_params(doc):
    """Ne garde que les valeurs simples (Neo4j refuse les objets imbriqués)."""
    props = {k: v for k, v in doc.items()
             if k not in KEYS and isinstance(v, (int, float, str, bool))}
    return {"sb_id": doc["sb_id"], "club": doc["club_sb_id"],
            "season": doc["season"], "props": props}


def main():
    db = mongo_db()
    state = db.sync_state.find_one({"_id": "player_season"}) or {}
    pipeline = [{"$match": {"operationType": {"$in": ["insert", "update", "replace"]}}}]
    with neo4j_driver() as driver, driver.session() as s, db.player_season.watch(
            pipeline, full_document="updateLookup", resume_after=state.get("token")) as stream:
        print("En écoute sur player_season (Ctrl+C pour arrêter)")
        for change in stream:
            doc = change.get("fullDocument")
            if doc:
                s.run(UPSERT, **to_params(doc)).consume()
                print("Synchronisé :", doc["sb_id"])
            db.sync_state.replace_one({"_id": "player_season"},
                                      {"token": change["_id"]}, upsert=True)


if __name__ == "__main__":
    main()
