"""Jeu de données du modèle : une ligne par joueur (règles dans lot4/PROTOCOLE.md)."""
import csv
from collections import defaultdict
from datetime import date
from pathlib import Path

import pandas as pd

from lot3.common import mongo_db
from lot4.corrections import dates_naissance

SAISON = "2015/2016"
VALEURS_CSV = Path(__file__).resolve().parent.parent / "data" / "player_valuations.csv"
JUIN_2016, JUIN_2018 = date(2016, 6, 30), date(2018, 6, 30)
ETE_2016 = (date(2016, 7, 1), date(2016, 8, 31))
MINUTES_MIN = 900

POSTES = {
    "Center Back": "Défenseur central", "Left Center Back": "Défenseur central",
    "Right Center Back": "Défenseur central",
    "Left Back": "Latéral", "Right Back": "Latéral", "Left Wing Back": "Latéral",
    "Right Wing Back": "Latéral",
    "Center Defensive Midfield": "Milieu défensif ou central",
    "Left Defensive Midfield": "Milieu défensif ou central",
    "Right Defensive Midfield": "Milieu défensif ou central",
    "Center Midfield": "Milieu défensif ou central",
    "Left Center Midfield": "Milieu défensif ou central",
    "Right Center Midfield": "Milieu défensif ou central",
    "Center Attacking Midfield": "Milieu offensif", "Left Attacking Midfield": "Milieu offensif",
    "Right Attacking Midfield": "Milieu offensif",
    "Left Midfield": "Ailier", "Right Midfield": "Ailier", "Left Wing": "Ailier", "Right Wing": "Ailier",
    "Center Forward": "Attaquant", "Left Center Forward": "Attaquant",
    "Right Center Forward": "Attaquant", "Secondary Striker": "Attaquant",
    "Goalkeeper": "Gardien",
}
TOTAUX = ["buts_hp", "xg_hp", "assists", "shots", "key_passes", "passes_completed", "tackles_won",
          "interceptions", "dribbles_completed"]
MOYENNES = ["pagerank_rel", "betweenness_rel", "points_par_match"]


def age(naissance, le=JUIN_2016):
    return (le - naissance).days / 365.25


def regrouper(lignes):
    """Lignes joueur-club -> un dict par joueur. Totaux additionnés, moyennes pondérées par les minutes."""
    par_joueur = defaultdict(list)
    for ligne in lignes:
        if ligne["minutes_sb"] > 0:
            par_joueur[ligne["sb_id"]].append(ligne)
    joueurs = []
    for sb_id, clubs in par_joueur.items():
        minutes = sum(c["minutes_sb"] for c in clubs)
        principal = max(clubs, key=lambda c: c["minutes_sb"])
        j = {"sb_id": sb_id, "nom": principal["nom"], "club": principal["club_name"],
             "championnat": principal["competition"], "poste": POSTES[principal["position"]],
             "minutes": minutes, "nb_clubs": len(clubs)}
        for t in TOTAUX:
            j[f"{t}_p90"] = sum(c[t] for c in clubs) * 90 / minutes
        tentees = sum(c["passes_attempted"] for c in clubs)
        j["precision_passes"] = sum(c["passes_completed"] for c in clubs) / tentees if tentees else 0.0
        for m in MOYENNES:
            connus = [c for c in clubs if c.get(m) is not None]
            poids = sum(c["minutes_sb"] for c in connus)
            j[m] = sum(c[m] * c["minutes_sb"] for c in connus) / poids if poids else None
        joueurs.append(j)
    return joueurs


def age_revolu(naissance, le=JUIN_2016):
    """Âge en années complètes."""
    return le.year - naissance.year - ((le.month, le.day) < (naissance.month, naissance.day))


def clubs_saison(lignes, derniers_matchs):
    """{joueur: ses clubs de la saison, du plus au moins de minutes}.

    Les clubs où il est resté sur le banc (0 minute) sont gardés. derniers_matchs : {(joueur, club): date}.
    """
    clubs = defaultdict(list)
    for d in lignes:
        clubs[d["sb_id"]].append({
            "club_sb_id": d["club_sb_id"], "club_name": d["club_name"], "competition": d["competition"],
            "minutes": round(d["minutes_sb"], 1),
            "dernier_match": derniers_matchs.get((d["sb_id"], d["club_sb_id"]))})
    return {j: sorted(c, key=lambda x: -x["minutes"]) for j, c in clubs.items()}


def derniers_matchs(db):
    """{(joueur, club): date du dernier match où il est sur la feuille de match}."""
    dates = {m["match_id"]: m["match_date"] for m in db.matches.find({"season": SAISON})}
    res = {}
    for f in db.lineups.find({"season": SAISON}, {"match_id": 1, "team_id": 1, "lineup.player_id": 1}):
        for p in f["lineup"]:
            cle = (p["player_id"], f["team_id"])
            res[cle] = max(res.get(cle, ""), dates[f["match_id"]])
    return res


def derniere_valeur(valeurs, le, jours_max=365):
    """Dernière (date, montant) connue à la date donnée, incluse."""
    ok = [v for v in valeurs if v[0] <= le and (le - v[0]).days <= jours_max]
    return max(ok) if ok else (None, None)


def premiere_valeur(valeurs, debut, fin):
    ok = [v for v in valeurs if debut <= v[0] <= fin]
    return min(ok) if ok else (None, None)


def lire_valeurs(tm_ids, chemin=VALEURS_CSV):
    """{tm_id: [(date, montant)]}, sans filtre de championnat."""
    valeurs = defaultdict(list)
    with open(chemin, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if int(r["player_id"]) in tm_ids and r["market_value_in_eur"]:
                montant = int(float(r["market_value_in_eur"]))
                if montant > 0:
                    valeurs[int(r["player_id"])].append((date.fromisoformat(r["date"][:10]), montant))
    return valeurs


def penaltys(db):
    """{(joueur, club): (buts, xG)} sur penalty."""
    pipeline = [
        {"$match": {"competition_id": {"$in": db.matches.distinct("competition_id")}, "type.name": "Shot",
                    "shot.type.name": "Penalty", "period": {"$lte": 4}, "season": SAISON}},
        {"$group": {"_id": {"j": "$player.id", "c": "$team.id"},
                    "buts": {"$sum": {"$cond": [{"$eq": ["$shot.outcome.name", "Goal"]}, 1, 0]}},
                    "xg": {"$sum": "$shot.statsbomb_xg"}}},
    ]
    return {(r["_id"]["j"], r["_id"]["c"]): (r["buts"], r["xg"]) for r in db.events.aggregate(pipeline)}


def points_par_match(matchs):
    points, joues = defaultdict(int), defaultdict(int)
    for m in matchs:
        ecart = m["home_score"] - m["away_score"]
        for club, e in ((m["home_team_id"], ecart), (m["away_team_id"], -ecart)):
            points[club] += 3 if e > 0 else 1 if e == 0 else 0
            joues[club] += 1
    return {c: points[c] / joues[c] for c in joues}


def lignes_joueur_club(db):
    """player_season enrichi : hors penalty, scores de graphe relatifs à l'équipe, points par match."""
    lignes = list(db.player_season.find({"season": SAISON, "minutes_sb": {"$gt": 0}}, {"_id": 0}))
    pen, ppm = penaltys(db), points_par_match(db.matches.find({"season": SAISON}))
    equipes = defaultdict(list)
    for d in lignes:
        if d.get("pagerank") is not None:
            equipes[d["club_sb_id"]].append(d)
    moyenne = {c: {s: sum(d[s] for d in ds) / len(ds) for s in ("pagerank", "betweenness")}
               for c, ds in equipes.items()}
    for d in lignes:
        buts_pen, xg_pen = pen.get((d["sb_id"], d["club_sb_id"]), (0, 0.0))
        d["nom"] = d.get("player_nickname") or d["sb_name"]
        d["buts_hp"] = d["goals"] - buts_pen
        d["xg_hp"] = max(0.0, d["xg"] - xg_pen)
        d["points_par_match"] = ppm[d["club_sb_id"]]
        for s in ("pagerank", "betweenness"):
            m = moyenne[d["club_sb_id"]][s]
            d[f"{s}_rel"] = d[s] / m if d.get(s) is not None and m else None
    return lignes


def construire(db, verbeux=True):
    """DataFrame du modèle. Les colonnes de valeur servent de cible ou de contrôle, jamais de variable."""
    etapes = []
    df = pd.DataFrame(regrouper(lignes_joueur_club(db)))
    etapes.append(("joueurs ayant joué", len(df)))
    df = df[df["minutes"] >= MINUTES_MIN]
    etapes.append((f"au moins {MINUTES_MIN} minutes", len(df)))
    df = df[df["poste"] != "Gardien"]
    etapes.append(("hors gardiens", len(df)))

    liens = {p["sb_id"]: p["tm_id"] for p in db.player_map.find(
        {"status": "matched", "minutes_sb": {"$gt": 0}, "season": SAISON})}
    df = df[df["sb_id"].isin(liens)].copy()
    df["tm_id"] = df["sb_id"].map(liens)
    etapes.append(("reliés à Transfermarkt", len(df)))

    naissances = {p["tm_id"]: p["date_of_birth"] for p in db.tm_players.find(
        {"date_of_birth": {"$ne": None}}, {"tm_id": 1, "date_of_birth": 1})}
    naissances.update(dates_naissance())
    df = df[df["tm_id"].isin(naissances)].copy()
    df["age_revolu"] = [age_revolu(naissances[i].date()) for i in df["tm_id"]]
    df["age"] = [age(naissances[i].date()) for i in df["tm_id"]]
    df["age2"] = df["age"] ** 2
    etapes.append(("avec date de naissance", len(df)))

    clubs = clubs_saison(db.player_season.find({"season": SAISON}), derniers_matchs(db))
    df["clubs"] = df["sb_id"].map(clubs)

    valeurs = lire_valeurs(set(df["tm_id"]))
    df["historique"] = [sorted(v for v in valeurs[i] if v[0] <= JUIN_2016) for i in df["tm_id"]]
    for nom, choix in (("2016", lambda v: derniere_valeur(v, JUIN_2016)),
                       ("ete2016", lambda v: premiere_valeur(v, *ETE_2016)),
                       ("2018", lambda v: derniere_valeur(v, JUIN_2018))):
        paires = [choix(valeurs[i]) for i in df["tm_id"]]
        df[f"date_{nom}"] = [p[0] for p in paires]
        df[f"valeur_{nom}"] = pd.array([p[1] for p in paires], dtype="Float64").astype(float)
    df = df[df["valeur_2016"].notna()]
    etapes.append(("avec valeur 2016", len(df)))
    if verbeux:
        avant = None
        for nom, n in etapes:
            print(f"  {nom:28s} {n:5d}" + (f"  (-{avant - n})" if avant is not None else ""))
            avant = n
        print(f"  dont valeur 2018 : {df['valeur_2018'].notna().sum()}, "
              f"valeur été 2016 : {df['valeur_ete2016'].notna().sum()}, "
              f"les deux : {(df['valeur_2018'].notna() & df['valeur_ete2016'].notna()).sum()}")
    # ordre fixe : les découpages de la validation en dépendent
    return df.sort_values("sb_id").reset_index(drop=True)


if __name__ == "__main__":
    donnees = construire(mongo_db())
    print(donnees.groupby("poste").size().to_string())
