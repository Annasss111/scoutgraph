"""Vérification automatique de player_map par la participation match par match. Lecture seule.

Règles : docs/preuves/verification_player_map.md (partie 1), fixées avant le calcul.
Lancer depuis la racine : python scripts/verifier_player_map.py > docs/preuves/verification_player_map.txt
"""
import csv
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from lot3.common import mongo_db

SEUIL, ECART = 0.80, 0.10
DOUTEUX = 0.50


def minute(texte):
    m, s = texte.split(":")[:2]
    return min(int(m) + int(s) / 60, 90.0)


def participations_sb(db):
    """{(joueur, club): {match: minutes}}, temps additionnel retiré (borne à 90)."""
    res = defaultdict(dict)
    for doc in db.lineups.find({}, {"team_id": 1, "match_id": 1, "lineup.player_id": 1, "lineup.positions": 1}):
        for p in doc["lineup"]:
            if p.get("positions"):
                res[p["player_id"], doc["team_id"]][doc["match_id"]] = sum(
                    max(0.0, (minute(x["to"]) if x.get("to") else 90.0) - minute(x["from"])) for x in p["positions"])
    return res


def participations_tm(db, jeux):
    """{club_tm: {joueur_tm: {match StatsBomb: minutes}}}, sur les matchs reliés seulement."""
    res = defaultdict(lambda: defaultdict(dict))
    for a in db.tm_appearances.find({"tm_game_id": {"$in": list(jeux)}}):
        res[a["club_tm_id"]][a["tm_id"]][jeux[a["tm_game_id"]]] = min(float(a["minutes_played"]), 90.0)
    return res


def score(x, y):
    """Moyenne de deux parts communes : celle des matchs joués et celle des minutes. 1 = identique, 0 = rien en commun."""
    matchs = x.keys() | y.keys()
    total = sum(max(x.get(m, 0), y.get(m, 0)) for m in matchs)
    communes = sum(min(x.get(m, 0), y.get(m, 0)) for m in matchs)
    return (len(x.keys() & y.keys()) / len(matchs) + (communes / total if total else 0)) / 2


def meilleur(scores, seuil=SEUIL, ecart=ECART):
    """(issue, candidat) sans regarder player_map."""
    tri = sorted(scores.items(), key=lambda t: -t[1])
    if not tri or tri[0][1] < seuil:
        return "impossible", None
    if len(tri) > 1 and tri[0][1] - tri[1][1] < ecart:
        return "ambigu", None
    return "net", tri[0][0]


def issue(ligne, seuil=SEUIL, ecart=ECART):
    etat, candidat = meilleur(ligne["scores"], seuil, ecart)
    if etat != "net":
        return etat, candidat
    if ligne["lien"] is None:
        return "lien manquant", candidat
    return ("confirmé" if candidat == ligne["lien"] else "contredit"), candidat


def wilson(k, n, z=1.96):
    if not n:
        return "non calculable"
    p, d = k / n, 1 + z * z / n
    c, h = (p + z * z / (2 * n)) / d, z * ((p * (1 - p) + z * z / (4 * n)) / n) ** 0.5 / d
    return f"{k}/{n} = {p:.2%} [{max(0, c - h):.2%} ; {min(1, c + h):.2%}]"


def resume(titre, lignes, seuil=SEUIL, ecart=ECART):
    c = Counter(issue(l, seuil, ecart)[0] for l in lignes)
    ok, faux, manque = c["confirmé"], c["contredit"], c["lien manquant"]
    print(f"\n{titre} : {len(lignes)} lignes")
    print("   " + ", ".join(f"{k} {c[k]}" for k in ("confirmé", "contredit", "lien manquant", "ambigu", "impossible")))
    print(f"   Précision (cas décidables) : {wilson(ok, ok + faux)}")
    print(f"   Rappel (cas décidables)    : {wilson(ok, ok + faux + manque)}")
    print(f"   Ambigus ou impossibles     : {wilson(c['ambigu'] + c['impossible'], len(lignes))}")


def main():
    db = mongo_db()
    jeux = {m["tm_game_id"]: m["sb_match_id"] for m in db.match_map.find({"status": "matched"})}
    clubs = {c["club_sb_id"]: c["club_tm_id"] for c in db.club_map.find()}
    sb, tm = participations_sb(db), participations_tm(db, jeux)
    lignes = []
    for p in db.player_season.find({"minutes_sb": {"$gt": 0}}):
        cle = (p["sb_id"], p["club_sb_id"])
        candidats = tm[clubs[p["club_sb_id"]]]
        lignes.append({"cle": cle, "nom": p["sb_name"], "club": p["club_name"], "minutes": p["minutes_sb"], "matchs": len(sb[cle]),
                       "scores": {i: score(sb[cle], y) for i, y in candidats.items()}})
    # player_map n'est lu qu'ici, une fois tous les scores calculés.
    liens = {(d["sb_id"], d["club_sb_id"]): d for d in db.player_map.find()}
    for l in lignes:
        d = liens[l["cle"]]
        l["lien"], l["methode"] = (d["tm_id"] if d["status"] == "matched" else None), d["method"]
    print(f"{db.player_season.count_documents({})} lignes joueur-club ; {db.player_season.count_documents({'minutes_sb': 0})} à 0 minute exclues ; {len(lignes)} vérifiées.")
    print(f"Matchs reliés utilisés : {len(jeux)}. Seuil {SEUIL}, écart {ECART}.")
    resume("Toutes les lignes ayant joué", lignes)
    resume("900 minutes ou plus", [l for l in lignes if l["minutes"] >= 900])
    with (ROOT / "data" / "audit_player_map_200.csv").open(encoding="utf-8") as f:
        ech = {(int(r["sb_id"]), int(r["club_sb_id"])) for r in csv.DictReader(f)}
    resume(f"Échantillon de {len(ech)} (graine 42), lignes ayant joué", [l for l in lignes if l["cle"] in ech])

    print("\nSensibilité aux réglages (toutes les lignes)")
    for s, e in ((0.70, 0.10), (0.90, 0.10), (0.80, 0.05), (0.80, 0.20)):
        c = Counter(issue(l, s, e)[0] for l in lignes)
        print(f"   seuil {s:.2f}, écart {e:.2f} : " + ", ".join(f"{k} {v}" for k, v in c.most_common()))

    print("\nPar méthode de rapprochement")
    for m in sorted({l["methode"] for l in lignes}):
        print(f"   {m} : " + ", ".join(f"{k} {v}" for k, v in Counter(issue(l)[0] for l in lignes if l["methode"] == m).most_common()))

    # Ajouté après le premier calcul : la méthode voit-elle un lien volontairement faux (joueur suivant de la liste du club) ?
    faux = []
    for l in lignes:
        if l["lien"] is not None:
            autres = [i for i in sorted(l["scores"]) if i != l["lien"]]
            faux.append({**l, "lien": next((i for i in autres if i > l["lien"]), autres[0])})
    print("\nContrôle avec des liens volontairement faux (ajouté après le premier calcul) : "
          + ", ".join(f"{k} {v}" for k, v in Counter(issue(l)[0] for l in faux).most_common()))
    ambigus = [l for l in lignes if issue(l)[0] == "ambigu"]
    print(f"Ambigus dont le lien est le meilleur candidat : {sum(max(l['scores'], key=l['scores'].get) == l['lien'] for l in ambigus)}/{len(ambigus)}")

    noms = {p["tm_id"]: p["name"] for p in db.tm_players.find({}, {"tm_id": 1, "name": 1})}
    noms = {**{a["_id"]: a["n"] for a in db.tm_appearances.aggregate([{"$group": {"_id": "$tm_id", "n": {"$first": "$player_name"}}}])}, **noms}

    def montrer(titre, choisies):
        print(f"\n{titre} : {len(choisies)}")
        for l in sorted(choisies, key=lambda l: -l["minutes"]):
            tri = sorted(l["scores"].items(), key=lambda t: -t[1])[:2]
            lien = f"{noms.get(l['lien'])} ({l['lien']}) score {l['scores'].get(l['lien'], 0):.2f}" if l["lien"] else "aucun"
            print(f"   {l['nom']} | {l['club']} | {l['minutes']:.0f} min, {l['matchs']} matchs | {issue(l)[0]} | lien : {lien} | meilleurs : "
                  + " ; ".join(f"{noms.get(i)} ({i}) {s:.2f}" for i, s in tri))

    montrer("Contredits", [l for l in lignes if issue(l)[0] == "contredit"])
    montrer("Non reliés ayant joué", [l for l in lignes if l["lien"] is None])
    montrer(f"Douteux : ambigu ou impossible, avec un lien sous {DOUTEUX} ou à plus de {ECART} du meilleur",
            [l for l in lignes if l["lien"] is not None and issue(l)[0] in ("ambigu", "impossible")
             and (l["scores"].get(l["lien"], 0) < DOUTEUX or max(l["scores"].values()) - l["scores"].get(l["lien"], 0) >= ECART)])


if __name__ == "__main__":
    main()
