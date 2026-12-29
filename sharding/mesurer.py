"""Mesure les deux clés de sharding sur le cluster d'essai.

python sharding/mesurer.py etat       répartition des documents et des chunks
python sharding/mesurer.py requetes   shards interrogés (explain) et temps médian de 20 essais
"""
import sys
import time
from statistics import median

from pymongo import MongoClient

from charger import BASE, CLES, MONGOS

ESSAIS = 20


def etat(client):
    config, taille = client.config, client.config.settings.find_one({"_id": "chunksize"})
    print(f"\nChunk : {taille['value'] if taille else 128} Mo ; rééquilibrage actif : {client.admin.command('balancerStatus')['mode']}")
    for c in CLES:
        ns = f"{BASE}.{c}"
        uuid = config.collections.find_one({"_id": ns})["uuid"]
        shards = next(client.admin.aggregate([{"$shardedDataDistribution": {}}, {"$match": {"ns": ns}}]))["shards"]
        total = sum(s["numOwnedDocuments"] for s in shards)
        statut = client.admin.command("balancerCollectionStatus", ns)
        print(f"{c} : équilibrée selon MongoDB : {statut['balancerCompliant']} {statut.get('firstComplianceViolation', '')}")
        for s in sorted(shards, key=lambda s: s["shardName"]):
            chunks = list(config.chunks.find({"uuid": uuid, "shard": s["shardName"]}).sort("min", 1))
            print(f"   {s['shardName']} : {s['numOwnedDocuments']:>9} documents ({s['numOwnedDocuments'] / total:5.1%}), {s['ownedSizeBytes'] / 2**20:5.0f} Mo, "
                  f"{s['numOrphanedDocs']} en attente d'effacement, {len(chunks)} chunk(s)")
            for k in chunks[:6]:
                print(f"      {list(k['min'].values())[0]} -> {list(k['max'].values())[0]}{'  jumbo' if k.get('jumbo') else ''}")


def shards_interroges(coll, filtre):
    plan = coll.database.command("explain", {"find": coll.name, "filter": filtre}, verbosity="executionStats")
    lus = plan["executionStats"]
    return plan["queryPlanner"]["winningPlan"]["stage"], [s["shardName"] for s in plan["queryPlanner"]["winningPlan"]["shards"]], lus["totalDocsExamined"]


def requetes(client):
    base = client[BASE]
    ref = base.par_match
    matchs = sorted(ref.distinct("match_id"))[::75][:ESSAIS]
    championnats = sorted(ref.distinct("competition_id")) * 5
    joueurs = [d["_id"] for d in ref.aggregate([{"$match": {"type": "Pass"}}, {"$group": {"_id": "$player_id", "n": {"$sum": 1}}},
                                                {"$match": {"n": {"$gte": 500}}}, {"$sort": {"_id": 1}}])][::50][:ESSAIS]
    cas = [("Passes d'un match", "match_id", matchs, "Pass"), ("Tirs d'un championnat", "competition_id", championnats, "Shot"),
           ("Passes d'un joueur", "player_id", joueurs, "Pass")]
    print(f"\n{'Requête':24}{'Collection':18}{'Shards interrogés':22}{'Documents lus':>14}{'Temps médian':>14}{'min - max':>16}")
    for nom, champ, valeurs, type_ in cas:
        assert len(valeurs) == ESSAIS
        temps = {c: [] for c in CLES}
        for tour in range(2):  # premier tour : échauffement, non compté
            for k, v in enumerate(valeurs):
                resultats = {}
                for c in list(CLES)[:: 1 if k % 2 else -1]:
                    t = time.perf_counter()
                    resultats[c] = len(list(base[c].find({champ: v, "type": type_})))
                    if tour:
                        temps[c].append((time.perf_counter() - t) * 1000)
                assert len(set(resultats.values())) == 1, resultats
        for c in CLES:
            vus = [shards_interroges(base[c], {champ: v, "type": type_}) for v in valeurs]
            detail = " ou ".join(sorted({str(len(s)) for _, s, _ in vus}))
            print(f"{nom:24}{c:18}{detail + ' (' + '/'.join(sorted({e for e, _, _ in vus})) + ')':22}{median(n for *_, n in vus):14.0f}"
                  f"{median(temps[c]):11.1f} ms{min(temps[c]):8.1f} - {max(temps[c]):.1f}")


if __name__ == "__main__":
    client = MongoClient(MONGOS)
    {"etat": etat, "requetes": requetes}[sys.argv[1]](client)
