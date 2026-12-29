"""Copie les événements (champs utiles) dans le cluster d'essai, une collection par clé. Base principale : lecture seule.

Lancer depuis la racine : python sharding/charger.py
"""
import shutil
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from pymongo import MongoClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lot3.common import mongo_db

MONGOS = "mongodb://127.0.0.1:27117"
BASE = "scoutgraph_sharding"
CLES = {"par_match": {"match_id": "hashed"}, "par_championnat": {"competition_id": 1}}
INDEX = [[("match_id", 1), ("type", 1)], [("competition_id", 1), ("type", 1)], [("player_id", 1), ("type", 1)]]
CHAMPS = {"match_id": 1, "competition_id": 1, "player_id": "$player.id", "team_id": "$team.id", "type": "$type.name", "minute": 1}
DISQUE_MIN = 15  # Go


def verifier_disque():
    libre = shutil.disk_usage(Path.cwd().anchor).free / 1e9
    if libre < DISQUE_MIN:
        raise SystemExit(f"Arrêt : {libre:.0f} Go libres seulement.")


def copier(competition, source, cible):
    n, lot = 0, []
    for doc in source.find({"competition_id": competition}, CHAMPS, batch_size=5000):
        lot.append(doc)
        if len(lot) == 5000:
            verifier_disque()
            for c in CLES:
                cible[c].insert_many(lot, ordered=False)
            n, lot = n + len(lot), []
    if lot:
        for c in CLES:
            cible[c].insert_many(lot, ordered=False)
    return n + len(lot)


def main():
    debut = time.time()
    client = MongoClient(MONGOS)
    for shard in ("shard1", "shard2"):
        client.admin.command("addShard", f"{shard}/{shard}:27017", name=shard)
    client.drop_database(BASE)
    client.admin.command("enableSharding", BASE, primaryShard="shard1")
    for c, cle in CLES.items():
        client.admin.command("shardCollection", f"{BASE}.{c}", key=cle)
    source = mongo_db().events
    with ThreadPoolExecutor(4) as pool:
        total = sum(pool.map(lambda k: copier(k, source, client[BASE]), source.distinct("competition_id")))
    print(f"{total} événements copiés dans chaque collection en {time.time() - debut:.0f} s")
    for c in CLES:
        for cles in INDEX:
            client[BASE][c].create_index(cles)
        print(c, client[BASE][c].count_documents({}), "documents")
    if total != source.estimated_document_count():
        raise SystemExit("Nombre différent de la source.")
    print(f"Terminé en {time.time() - debut:.0f} s")


if __name__ == "__main__":
    main()
