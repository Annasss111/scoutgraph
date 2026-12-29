"""Évaluation des profils similaires : exactitude, temps, stabilité, exemples (règles : PROTOCOLE.md).

python -m lot4.evaluer_profils   (service de recherche et Neo4j démarrés)
"""
import json
import uuid
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from time import perf_counter

import numpy as np
import pandas as pd

from lot3.common import mongo_db, neo4j_driver
from lot4 import profils as p
from lot4.dataset import SAISON, TOTAUX, regrouper
from lot4.recrutement import RESULTATS, charger, texte_clubs

TIRAGES, MINUTES_MOITIE = 2000, 450
EXEMPLES = {"Mesut Özil": 3496, "Riyad Mahrez": 3814, "N'Golo Kanté": 3961, "Dani Alves": 4324, "Robert Huth": 40123}
CAS = {
    "sans filtre": lambda j: {},
    "moins cher": lambda j: {"valeur_max": j.valeur_reelle_eur // 2, "age_max": 30},
    "moins cher, même championnat": lambda j: {"valeur_max": j.valeur_reelle_eur // 2, "age_max": 30,
                                               "championnat": j.competition},
}


# --- exactitude et temps

def exactitude(col, df, v):
    res = {}
    for nom, cas in CAS.items():
        parts, sans, ecart = [], 0, 0.0
        for j in df.itertuples():
            vrais = dict(p.exacte(df, v, j.sb_id, **cas(j)))
            if not vrais:
                sans += 1
                continue
            trouves = dict(p.vectorielle(col, df, v, j.sb_id, **cas(j)))
            parts.append(len(set(vrais) & set(trouves)) / len(vrais))
            ecart = max([ecart] + [abs(vrais[i] - trouves[i]) for i in set(vrais) & set(trouves)])
        res[nom] = {"joueurs": len(parts), "sans_candidat": sans, "rappel": float(np.mean(parts)),
                    "parfaits": float(np.mean(np.array(parts) == 1)), "ecart_score_max": ecart}
    return res


def temps(col, df, v):
    """Médiane et 95e percentile en millisecondes, après 50 requêtes de chauffe."""
    methodes = {"exact numpy": lambda i, f: p.exacte(df, v, i, **f),
                "$vectorSearch approché": lambda i, f: p.vectorielle(col, df, v, i, **f),
                "$vectorSearch exact": lambda i, f: p.vectorielle(col, df, v, i, exact=True, **f)}
    res = {}
    for nom, cas in list(CAS.items())[:2]:
        for methode, appel in methodes.items():
            durees = []
            for n, j in enumerate(list(df.itertuples())[:50] + list(df.itertuples())):
                f, t = cas(j), perf_counter()
                appel(j.sb_id, f)
                if n >= 50:
                    durees.append((perf_counter() - t) * 1000)
            res.setdefault(nom, {})[methode] = [float(np.median(durees)), float(np.percentile(durees, 95))]
    return res


# --- stabilité : profils par moitié de saison

def minutes(horloge):
    m, s = horloge.split(":")
    return int(m) + int(s) / 60


def par_match(db):
    """Minutes, statistiques et passes par match, avec les règles du lot 1 et les penaltys retirés."""
    def somme(type_, *conditions, valeur=1):
        return {"$sum": {"$cond": [{"$and": [{"$eq": ["$type.name", type_]}, *conditions]}, valeur, 0]}}
    hors_pen = {"$ne": ["$shot.type.name", "Penalty"]}
    reussie = {"$eq": [{"$ifNull": ["$pass.outcome", None]}, None]}
    stats = {"$group": {
        "_id": {"j": "$player.id", "c": "$team.id", "m": "$match_id"},
        "shots": somme("Shot"), "buts_hp": somme("Shot", hors_pen, {"$eq": ["$shot.outcome.name", "Goal"]}),
        "xg_hp": somme("Shot", hors_pen, valeur={"$ifNull": ["$shot.statsbomb_xg", 0]}),
        "passes_attempted": somme("Pass"), "passes_completed": somme("Pass", reussie),
        "assists": somme("Pass", {"$eq": ["$pass.goal_assist", True]}),
        "key_passes": somme("Pass", {"$eq": ["$pass.shot_assist", True]}),
        "tackles_won": somme("Duel", {"$eq": ["$duel.type.name", "Tackle"]},
                             {"$in": ["$duel.outcome.name", ["Won", "Success", "Success In Play", "Success Out"]]}),
        "interceptions": somme("Interception"),
        "dribbles_completed": somme("Dribble", {"$eq": ["$dribble.outcome.name", "Complete"]})}}
    types = {"$in": ["Shot", "Pass", "Duel", "Interception", "Dribble"]}

    def lire(comp):
        s = list(db.events.aggregate([{"$match": {"competition_id": comp, "type.name": types, "period": {"$lte": 4},
                                                  "season": SAISON, "player.id": {"$exists": True}}}, stats],
                                     allowDiskUse=True))
        a = list(db.events.aggregate([
            {"$match": {"competition_id": comp, "type.name": "Pass", "season": SAISON, "pass.outcome": {"$exists": False},
                        "pass.recipient.id": {"$exists": True}, "player.id": {"$exists": True}}},
            {"$group": {"_id": {"c": "$team.id", "m": "$match_id", "a": "$player.id", "b": "$pass.recipient.id"},
                        "n": {"$sum": 1}}}], allowDiskUse=True))
        f = list(db.events.aggregate([{"$match": {"competition_id": comp, "season": SAISON, "period": {"$lte": 4}}},
                                      {"$group": {"_id": "$match_id", "fin": {"$max": "$minute"}}}]))
        return s, a, f

    lignes, aretes, fins = {}, defaultdict(list), {}
    with ThreadPoolExecutor(2) as ex:                   # deux championnats à la fois, pour ménager la base
        for s, a, f in ex.map(lire, db.matches.distinct("competition_id")):
            lignes |= {(d["_id"]["j"], d["_id"]["c"], d["_id"]["m"]): d for d in s}
            for d in a:
                aretes[d["_id"]["c"], d["_id"]["m"]].append((d["_id"]["a"], d["_id"]["b"], d["n"]))
            fins |= {d["_id"]: max(d["fin"], 90) for d in f}
    joues = defaultdict(list)                           # joueur -> [(match, club, minutes)]
    for d in db.lineups.find({"season": SAISON}):
        for j in d["lineup"]:
            duree = sum(max(0.0, (minutes(x["to"]) if x.get("to") else fins[d["match_id"]]) - minutes(x["from"]))
                        for x in j["positions"] if x.get("from"))
            if duree > 0:
                joues[j["player_id"]].append((d["match_id"], d["team_id"], duree))
    return lignes, aretes, joues


RESEAU = """
UNWIND $aretes AS e
WITH gds.graph.project($nom, e[0], e[1],
  {relationshipProperties: {passes: toFloat(e[2]), distance: 1.0 / e[2]}}) AS g
RETURN g.nodeCount
"""


def scores_graphe(driver, aretes):
    """PageRank et intermédiarité (mêmes réglages que lot3.network), relatifs à la moyenne de l'équipe."""
    nom = f"tmp_{uuid.uuid4().hex}"
    with driver.session() as s:
        try:
            s.run(RESEAU, nom=nom, aretes=aretes).consume()
            res = []
            for algo, poids in (("pageRank", "passes"), ("betweenness", "distance")):
                x = {r["i"]: r["v"] for r in s.run(
                    f"CALL gds.{algo}.stream($nom, {{relationshipWeightProperty: '{poids}'}}) "
                    "YIELD nodeId, score RETURN nodeId AS i, score AS v", nom=nom)}
                m = np.mean(list(x.values()))
                res.append({i: a / m if m else None for i, a in x.items()})
            return res
        finally:
            s.run("CALL gds.graph.drop($nom, false) YIELD graphName RETURN graphName", nom=nom).consume()


def profils_partiels(driver, donnees, choix, tous=None):
    """{joueur: stats} à partir des seuls matchs choisis. choix : {joueur: [(match, club, minutes)]}

    tous : {club: matchs de la saison}, pour calculer le réseau sur la saison entière de l'équipe (contrôle).
    """
    lignes, aretes, _ = donnees
    clubs = {}
    for j, matchs in choix.items():
        for m, c, _ in matchs:
            clubs.setdefault((j, c), set()).add(m)
    reseau = lambda c, ms: (c, frozenset(tous[c] if tous else ms))
    reseaux = {reseau(c, ms) for (_, c), ms in clubs.items()}

    def calculer(cle):
        poids = defaultdict(int)
        for m in cle[1]:
            for a, b, n in aretes[cle[0], m]:
                poids[a, b] += n
        return cle, scores_graphe(driver, [[a, b, n] for (a, b), n in sorted(poids.items())])

    with ThreadPoolExecutor(6) as ex:
        scores = dict(ex.map(calculer, reseaux))
    entrees = []
    for (j, c), ms in clubs.items():
        pr, bt = scores[reseau(c, ms)]
        s = [lignes.get((j, c, m), {}) for m in ms]
        entrees.append({"sb_id": j, "nom": "", "club_name": c, "competition": "", "position": "Center Back",
                        "minutes_sb": sum(d for _, c2, d in choix[j] if c2 == c), "points_par_match": 1.0,
                        "pagerank_rel": pr.get(j), "betweenness_rel": bt.get(j),
                        **{t: sum(x.get(t, 0) for x in s) for t in [*TOTAUX, "passes_attempted"]}})
    return {d["sb_id"]: {m: d[m] for m in p.MESURES} for d in regrouper(entrees)}, len(reseaux)


def moities(joues, dates):
    """{joueur: (première moitié, seconde moitié)} de ses matchs joués, si 450 minutes dans chacune."""
    res = {}
    for j, matchs in joues.items():
        tri = sorted(matchs, key=lambda x: (dates[x[0]], x[0]))
        a, b = tri[:len(tri) // 2], tri[len(tri) // 2:]
        if min(sum(x[2] for x in a), sum(x[2] for x in b)) >= MINUTES_MOITIE:
            res[j] = (a, b)
    return res


def rangs(postes, a, b):
    """Rang du second profil de chaque joueur parmi ceux de son poste, et effectif du poste."""
    a, b = (x / np.linalg.norm(x, axis=1, keepdims=True) for x in (a, b))
    rang, effectif = np.zeros(len(a), int), np.zeros(len(a), int)
    for poste in np.unique(postes):
        g = np.flatnonzero(postes == poste)
        s = a[g] @ b[g].T
        rang[g] = (s > np.diag(s)[:, None]).sum(axis=1) + 1
        effectif[g] = len(g)
    return rang, effectif


def coequipiers_retrouves(postes, clubs, a, b, k=10):
    """Exploratoire : part des coéquipiers du même poste parmi les k premiers (hors le joueur), et hasard."""
    a, b = (x / np.linalg.norm(x, axis=1, keepdims=True) for x in (a, b))
    trouves, hasard = [], []
    for i in range(len(a)):
        g = np.flatnonzero((postes == postes[i]) & (np.arange(len(a)) != i))
        amis = np.array([bool(clubs[i] & clubs[j]) for j in g])
        if amis.any():
            premiers = np.argsort(-(b[g] @ a[i]), kind="stable")[:k]
            trouves.append(amis[premiers].sum() / amis.sum())
            hasard.append(min(k, len(g)) / len(g))
    t = np.random.default_rng(42).integers(0, len(trouves), (TIRAGES, len(trouves)))
    x, h = np.array(trouves), np.array(hasard)
    return {"joueurs": len(x), "part": [float(x.mean()), *map(float, np.percentile(x[t].mean(axis=1), [2.5, 97.5]))],
            "hasard": float(h.mean()),
            "rapport": [float(x.mean() / h.mean()), *map(float, np.percentile(x[t].mean(axis=1) / h[t].mean(axis=1), [2.5, 97.5]))]}


def bilan(rang, effectif, k=10):
    """Part retrouvée dans les k premiers, hasard, rapport, avec IC bootstrap sur les joueurs."""
    ok, hasard = (rang <= k).astype(float), np.minimum(k, effectif) / effectif
    t = np.random.default_rng(42).integers(0, len(ok), (TIRAGES, len(ok)))
    part, base = ok[t].mean(axis=1), hasard[t].mean(axis=1)
    ic = lambda x: [float(y) for y in np.percentile(x, [2.5, 97.5])]
    return {"joueurs": len(ok), "part": [float(ok.mean()), *ic(part)], "hasard": float(hasard.mean()),
            "rapport": [float(ok.mean() / hasard.mean()), *ic(part / base)]}


def ecart_apparie(rang_a, rang_b, k=10):
    """Exploratoire : part retrouvée avec a moins part retrouvée avec b, sur les mêmes joueurs."""
    d = (rang_a <= k).astype(float) - (rang_b <= k)
    t = np.random.default_rng(42).integers(0, len(d), (TIRAGES, len(d)))
    return {"ecart": [float(d.mean()), *map(float, np.percentile(d[t].mean(axis=1), [2.5, 97.5]))],
            "gagnes": int((d > 0).sum()), "perdus": int((d < 0).sum())}


def stabilite(db, driver, df):
    donnees = par_match(db)
    joues = {int(i): donnees[2][i] for i in df["sb_id"]}
    # contrôle : avec tous les matchs, on doit retrouver les statistiques de player_value
    tous = defaultdict(set)
    for c, m in donnees[1]:
        tous[c].add(m)
    saison, _ = profils_partiels(driver, donnees, joues, tous)
    ecarts = {m: max(abs((saison[int(i)][m] or 0) - (s[m] or 0)) for i, s in zip(df["sb_id"], df["stats"])) for m in p.MESURES}

    dates = {m["match_id"]: m["match_date"] for m in db.matches.find({"season": SAISON})}
    choix = moities(joues, dates)
    premier, n1 = profils_partiels(driver, donnees, {j: x[0] for j, x in choix.items()})
    second, n2 = profils_partiels(driver, donnees, {j: x[1] for j, x in choix.items()})
    d = df[df["sb_id"].isin(choix)].reset_index(drop=True)
    rep = p.reperes(df)
    a, b = (p.vecteurs(d.assign(stats=[x[int(i)] for i in d["sb_id"]]), rep) for x in (premier, second))
    postes = d["poste"].to_numpy()
    rang, effectif = rangs(postes, a, b)
    sans = [k for k, m in enumerate(p.MESURES) if not m.endswith("_rel")]
    rang_sans, _ = rangs(postes, a[:, sans], b[:, sans])
    return {"controle_ecart_max": ecarts, "reseaux_calcules": n1 + n2, "tous": bilan(rang, effectif),
            "premier_rang": bilan(rang, effectif, 1), "rang_median": float(np.median(rang)),
            "sans_graphe": bilan(rang_sans, effectif), "apport_graphe": ecart_apparie(rang, rang_sans),
            "coequipiers": coequipiers_retrouves(postes, [{c["club_sb_id"] for c in x if c["minutes"]} for x in d["clubs"]], a, b),
            "par_poste": {q: bilan(rang[postes == q], effectif[postes == q]) for q in sorted(set(postes))}}


# --- rapport

def pc(x, n=1):
    return f"{x * 100:.{n}f} %"


def ligne_bilan(nom, b):
    return (f"| {nom} | {b['joueurs']} | {pc(b['part'][0])} [{pc(b['part'][1])} ; {pc(b['part'][2])}] | {pc(b['hasard'])} | "
            f"× {b['rapport'][0]:.1f} [{b['rapport'][1]:.1f} ; {b['rapport'][2]:.1f}] |")


def exemples(df, v):
    lignes, d = [], df.set_index("sb_id")
    for nom, i in EXEMPLES.items():
        j = d.loc[i]
        forts = sorted(zip(p.MESURES, v[list(df["sb_id"]).index(i)]), key=lambda x: -abs(x[1]))[:4]
        lignes += [f"### {nom} ({j['poste']}, {texte_clubs(j['clubs'])}, {j['valeur_reelle_eur'] / 1e6:g} M€)", "",
                   "Mesures les plus marquées, en écarts-types du poste : "
                   + ", ".join(f"{p.STATS[m].split(' (')[0]} {z:+.1f}" for m, z in forts) + ".", "",
                   "| # | Joueur | Club(s) | Score | Valeur 2016 (M€) | Les plus proches | Les plus éloignées |",
                   "|---|---|---|---|---|---|---|"]
        for n, (q, score) in enumerate(p.exacte(df, v, i), 1):
            x, (pr, el) = d.loc[q], p.explication(df, v, i, q)
            lignes.append(f"| {n} | {x['nom']} | {texte_clubs(x['clubs'])} | {score:.3f} | {x['valeur_reelle_eur'] / 1e6:g} | "
                          f"{', '.join(pr)} | {', '.join(el)} |")
        lignes.append("")
    return lignes


def main():
    db, col = mongo_db(), p.collection()
    df = charger(db)
    v = p.vecteurs(df)
    if not p.service_pret(col, df):
        raise SystemExit("Service de recherche absent ou ancien : lancer python -m lot4.profils")
    exa, tps = exactitude(col, df, v), temps(col, df, v)
    with neo4j_driver() as driver:
        stab = stabilite(db, driver, df)
    texte = ["# Profils similaires : évaluation", "", f"{len(df)} profils, {len(p.MESURES)} mesures. Règles : `lot4/PROTOCOLE.md`.", "",
             "## Exactitude de $vectorSearch", "",
             "| Cas | Joueurs | Sans candidat | Vrais voisins retrouvés | Listes parfaites |", "|---|---|---|---|---|",
             *[f"| {n} | {r['joueurs']} | {r['sans_candidat']} | {pc(r['rappel'], 2)} | {pc(r['parfaits'], 2)} |" for n, r in exa.items()],
             "", f"Plus grand écart de score avec (1 + cosinus) / 2 : {max(r['ecart_score_max'] for r in exa.values()):.1e}.", "",
             "## Temps par requête (ms)", "", "| Cas | Méthode | Médiane | 95e percentile |", "|---|---|---|---|",
             *[f"| {n} | {m} | {t[0]:.2f} | {t[1]:.2f} |" for n, r in tps.items() for m, t in r.items()], "",
             "## Stabilité entre les deux moitiés de saison", "",
             "| Mesure | Joueurs | Part retrouvée [IC 95 %] | Hasard | Rapport au hasard [IC 95 %] |", "|---|---|---|---|---|",
             ligne_bilan("**10 premiers (principale)**", stab["tous"]), ligne_bilan("Premier rang", stab["premier_rang"]),
             ligne_bilan("10 premiers, sans scores de graphe", stab["sans_graphe"]),
             *[ligne_bilan(f"10 premiers, {q}", b) for q, b in stab["par_poste"].items()], "",
             "Exploratoire (ajouté après lecture) : même mesure pour les **coéquipiers** du même poste, au lieu du joueur lui-même.",
             "Un rapport supérieur à 1 montre la part de ressemblance due à l'équipe.", "",
             "| Mesure | Joueurs | Part retrouvée [IC 95 %] | Hasard | Rapport au hasard [IC 95 %] |", "|---|---|---|---|---|",
             ligne_bilan("Coéquipiers dans les 10 premiers", stab["coequipiers"]), "",
             "Exploratoire (ajouté avant la phase 5) : apport des scores de graphe, sur les mêmes joueurs : "
             "**{:+.1f} points [{:+.1f} ; {:+.1f}]**".format(*[x * 100 for x in stab["apport_graphe"]["ecart"]])
             + f" ; {stab['apport_graphe']['gagnes']} joueurs retrouvés en plus, {stab['apport_graphe']['perdus']} en moins.",
             "Ces scores sont calculés dans le réseau de l'équipe : ils peuvent aussi porter une signature de l'équipe.", "",
             f"Rang médian : {stab['rang_median']:.0f}. Contrôle du recalcul sur la saison entière, plus grand écart avec "
             f"`player_value` : {max(stab['controle_ecart_max'].values()):.1e}.", "",
             "## Cinq exemples (sans filtre)", "", "Entre parenthèses : valeur du joueur choisi / valeur du voisin.", "",
             *exemples(df, v)]
    (RESULTATS / "profils.md").write_text("\n".join(texte), encoding="utf-8")
    (RESULTATS / "profils.json").write_text(json.dumps({"exactitude": exa, "temps_ms": tps, "stabilite": stab},
                                                       indent=1, ensure_ascii=False), encoding="utf-8")
    print("\n".join(texte))
    print(json.dumps(stab["controle_ecart_max"], indent=1))


if __name__ == "__main__":
    main()
