"""pass_edges (MongoDB) -> (:Player)-[:PASSED_TO]->(:Player), par lots et sans doublons.

À lancer après load_neo4j_transfers.py et link_neo4j_sb_ids.py.
"""
from lot3.common import mongo_db, neo4j_driver

FIELDS = ["from_sb_id", "to_sb_id", "club_sb_id", "competition_id", "season", "passes_count"]

SETUP = [
    "DROP INDEX player_sb_id_idx IF EXISTS",  # index simple créé par le Lot 2
    "CREATE CONSTRAINT player_sb_id_unique IF NOT EXISTS FOR (p:Player) REQUIRE p.sb_id IS UNIQUE",
    "CREATE CONSTRAINT team_sb_id_unique IF NOT EXISTS FOR (t:Team) REQUIRE t.club_sb_id IS UNIQUE",
]

LOAD = """
UNWIND $batch AS row
MERGE (a:Player {sb_id: row.from_sb_id})
MERGE (b:Player {sb_id: row.to_sb_id})
MERGE (a)-[r:PASSED_TO {club_sb_id: row.club_sb_id, season: row.season,
                        competition_id: row.competition_id}]->(b)
SET r.passes = row.passes_count
"""


def clean(doc):
    missing = [f for f in FIELDS if doc.get(f) is None]
    if missing:
        raise ValueError(f"pass_edges : champs manquants {missing}")
    return {f: doc[f] for f in FIELDS}


def main(batch_size=5000):
    db = mongo_db()
    rows = [clean(d) for d in db.pass_edges.find({}, {"_id": 0})]
    if not rows:
        raise SystemExit("pass_edges est vide.")
    with neo4j_driver() as driver, driver.session() as s:
        for stmt in SETUP:
            s.run(stmt).consume()
        for i in range(0, len(rows), batch_size):
            s.run(LOAD, batch=rows[i:i + batch_size]).consume()
        names = [{"id": d["sb_id"], "name": d.get("player_nickname") or d["sb_name"]}
                 for d in db.player_season.find({"sb_name": {"$ne": None}})]
        s.run("UNWIND $rows AS r MATCH (p:Player {sb_id: r.id}) "
              "SET p.name = coalesce(p.name, r.name)", rows=names).consume()
        total = s.run("MATCH ()-[r:PASSED_TO]->() RETURN count(r) AS c").single()["c"]
    print(f"{len(rows)} lignes lues, {total} relations PASSED_TO")


if __name__ == "__main__":
    main()
