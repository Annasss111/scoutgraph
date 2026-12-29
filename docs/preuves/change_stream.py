"""ET5 : une modification de player_season (MongoDB) arrive dans Neo4j, avec le délai.

python docs/preuves/change_stream.py   (depuis la racine du dépôt)
Modifie puis remet un joueur : refuse de tourner sur une base complète. Lance et arrête lui-même lot3.sync.
"""
import statistics
import subprocess
import sys
import time
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RACINE))
from lot3.common import mongo_db, neo4j_driver

LIRE = """MATCH (p:Player {sb_id: $sb_id})-[r:SEASON_STATS {season: $season}]->(:Team {club_sb_id: $club_sb_id})
RETURN p.name AS joueur, r.goals AS buts"""


def main():
    db = mongo_db()
    if db.matches.count_documents({}) > 100:
        raise SystemExit("Base complète : lancer cette preuve seulement dans un environnement de test (SB_LIMIT=10).")
    joueur = db.player_season.find_one({"sb_name": {"$regex": "Cristiano Ronaldo"}}) or db.player_season.find_one({"goals": {"$gt": 0}})
    cle, buts = {k: joueur[k] for k in ("sb_id", "club_sb_id", "season")}, joueur["goals"]

    def neo4j():
        r = session.run(LIRE, **cle).single()
        return dict(r) if r else None

    def ecouter():
        p = subprocess.Popen([sys.executable, "-u", "-m", "lot3.sync"], cwd=RACINE, stdout=subprocess.PIPE, text=True, encoding="utf-8")
        print("  sync  :", p.stdout.readline().strip())
        time.sleep(1)
        return p

    def attendre(valeur, limite=10):
        debut = time.perf_counter()
        while time.perf_counter() - debut < limite:
            if (r := neo4j()) and r["buts"] == valeur:
                return (time.perf_counter() - debut) * 1000
        raise SystemExit(f"Modification non reçue en {limite} s")

    def modifier(valeur):
        db.player_season.update_one(cle, {"$set": {"goals": valeur}})

    with neo4j_driver() as driver, driver.session() as session:
        print(f"Joueur : {joueur['sb_name']} {cle}, buts dans MongoDB : {buts}\n")
        sync = ecouter()
        for nouveau in (buts + 1, buts + 5):
            print(f"\nMongoDB : goals -> {nouveau}\n  avant :", neo4j())
            modifier(nouveau)
            delai = attendre(nouveau)
            print("  après :", neo4j(), f"délai {delai:.0f} ms")
        delais = []
        for i in range(20):
            modifier(100 + i)
            delais.append(attendre(100 + i))
        print(f"\n20 modifications de suite : délai médian {statistics.median(delais):.0f} ms, maximum {max(delais):.0f} ms")

        sync.kill(), sync.wait()
        print("\nsync arrêté, puis MongoDB : goals -> 200")
        modifier(200)
        time.sleep(2)
        print("  Neo4j :", neo4j())
        sync = ecouter()
        attendre(200)
        print("  Neo4j après relance de sync :", neo4j())

        modifier(buts)
        attendre(buts)
        print(f"\nRemise à la valeur de départ : MongoDB {db.player_season.find_one(cle)['goals']}, Neo4j {neo4j()}")
        print("Relations SEASON_STATS :", session.run("MATCH ()-[r:SEASON_STATS]->() RETURN count(r)").single()[0],
              "(seules les lignes modifiées sont copiées, pas l'existant)")
        sync.kill()


if __name__ == "__main__":
    main()
