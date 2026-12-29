"""Trois cas analysés : joueurs centraux, groupes et effet d'une absence. Lecture seule.

python -m lot3.cas > docs/preuves/lot3_cas.txt   (attentes et lecture : docs/lot3_cas.md)
"""
from collections import defaultdict
from statistics import median

from lot3.common import mongo_db, neo4j_driver
from lot3.metrics import absence_effect
from lot3.network import analyze

SAISON = "2015/2016"
CAS = [("Napoli", "Jorg"), ("Leicester City", "Kant"), ("Paris Saint-Germain", "Ibrahimovi")]


def main():
    db = mongo_db()
    mediane = median(t["top3_share"] for t in db.team_style.find({"season": SAISON}))
    with neo4j_driver() as driver, driver.session() as s:
        for club, absent in CAS:
            joueurs = list(db.player_season.find({"club_name": club, "season": SAISON}))
            nom = {p["sb_id"]: p["player_nickname"] if isinstance(p.get("player_nickname"), str) else p["sb_name"] for p in joueurs}
            minutes = {p["sb_id"]: p["minutes_sb"] for p in joueurs}
            cle = {"club_sb_id": joueurs[0]["club_sb_id"], "season": SAISON}
            passes = [(d["from_sb_id"], d["to_sb_id"], d["passes_count"]) for d in db.pass_edges.find(cle)]
            avant = analyze(s, cle["club_sb_id"], SAISON)
            part = {i: absence_effect(passes, i)["lost_pass_share"] for i in avant}
            equipe = db.team_style.find_one(cle)
            rang = {m: {i: r for r, i in enumerate(sorted(avant, key=lambda i: -v[i]), 1)} for m, v in
                    {"pr": {i: a["pagerank"] for i, a in avant.items()}, "int": {i: a["betweenness"] for i, a in avant.items()}, "part": part}.items()}
            print(f"\n=== {club} : {equipe['passes']} passes, top3_share {equipe['top3_share']:.3f} (médiane des 80 équipes {mediane:.3f})")
            print(f"{'Joueur':24}{'Minutes':>8}{'PageRank':>10}{'Interm.':>9}{'(rang)':>7}{'Part passes':>13}{'(rang)':>7}{'Par 90 min':>12}{'Groupe':>8}")
            for i in sorted(avant, key=lambda i: rang["pr"][i])[:14]:
                a = avant[i]
                print(f"{nom.get(i, str(i))[:23]:24}{minutes.get(i, 0):8.0f}{a['pagerank']:10.2f}{a['betweenness']:9.1f}{rang['int'][i]:7}"
                      f"{part[i]:13.1%}{rang['part'][i]:7}{part[i] * equipe['passes'] * 90 / max(minutes.get(i, 0), 1):12.0f}{a['community']:8}")
            groupes = defaultdict(list)
            for i in sorted(avant, key=lambda i: -minutes.get(i, 0)):
                if minutes.get(i, 0) >= 900:
                    groupes[avant[i]["community"]].append(nom.get(i, str(i)))
            for g, noms in sorted(groupes.items()):
                print(f"Groupe {g} (900 minutes ou plus) : {', '.join(noms)}")
            out = next(i for i in avant if absent in nom.get(i, ""))
            apres, effet = analyze(s, cle["club_sb_id"], SAISON, [out]), absence_effect(passes, out)
            print(f"Sans {nom[out]} : {effet['lost_pass_share']:.1%} des passes touchées, {effet['before']['passes']} -> {effet['after']['passes']} ; "
                  f"top3_share {effet['before']['top3_share']:.3f} -> {effet['after']['top3_share']:.3f}")
            print("PageRank sans ce joueur :", ", ".join(f"{nom.get(i, i)} {apres[i]['pagerank']:.2f} ({apres[i]['pagerank'] - avant[i]['pagerank']:+.2f})"
                                                       for i in sorted(apres, key=lambda i: -apres[i]["pagerank"])[:5]))


if __name__ == "__main__":
    main()
