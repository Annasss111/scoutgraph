"""Calculs de la page Recrutement, sans Streamlit : filtres, fiche joueur et clubs compatibles."""
import json
from pathlib import Path

import numpy as np
import pandas as pd
from unidecode import unidecode

SAISON = "2015/2016"
RESULTATS = Path(__file__).resolve().parent.parent / "docs" / "lot4_resultats"
NB_STYLES_PROCHES = 10       # seuil du critère « style proche »
NB_STYLES_AFFICHES = 5       # clubs affichés pour leur seul style
CRITERES_STYLE = ["passes", "density", "top3_share", "reciprocity"]     # les mêmes que lot3.analyze

STATS = {
    "buts_hp_p90": "Buts hors penalty", "xg_hp_p90": "xG hors penalty", "assists_p90": "Passes décisives",
    "shots_p90": "Tirs", "key_passes_p90": "Passes clés", "passes_completed_p90": "Passes réussies",
    "precision_passes": "Précision des passes (%)", "dribbles_completed_p90": "Dribbles réussis",
    "tackles_won_p90": "Tacles réussis", "interceptions_p90": "Interceptions",
    "pagerank_rel": "PageRank (1 = moyenne de l'équipe)",
    "betweenness_rel": "Intermédiarité (1 = moyenne de l'équipe)",
}


def charger(db):
    """Classement complet. DataFrame vide si player_value est absente ou d'une ancienne version."""
    df = pd.DataFrame(db.player_value.find({"season": SAISON}, {"_id": 0}).sort("rang", 1))
    return df if "clubs" in df else pd.DataFrame()


def filtrer(df, championnat=None, poste=None, ages=None, valeur_max=None, minutes_min=0, nom=""):
    ok = df["minutes"] >= minutes_min
    if championnat:         # un joueur passé par deux championnats apparaît dans les deux
        ok &= np.array([any(c["competition"] == championnat for c in clubs) for clubs in df["clubs"]], dtype=bool)
    if poste:
        ok &= df["poste"] == poste
    if ages:
        ok &= df["age_revolu"].between(*ages)
    if valeur_max is not None:
        ok &= df["valeur_reelle_eur"] <= valeur_max
    cherche = unidecode(nom).lower().strip()
    if cherche:
        ok &= np.array([cherche in unidecode(n).lower() for n in df["nom"]], dtype=bool)
    return df[ok]


def texte_clubs(clubs):
    if len(clubs) == 1:
        return clubs[0]["club_name"]
    return ", ".join(f"{c['club_name']} ({c['minutes']:.0f} min)" for c in clubs)


def tableau(df):
    """Colonnes affichées et exportées. Valeurs en M€."""
    return pd.DataFrame({
        "Rang": df["rang"], "Joueur": df["nom"], "Âge": df["age_revolu"], "Poste": df["poste"],
        "Club(s)": [texte_clubs(c) for c in df["clubs"]], "Minutes": df["minutes"].round().astype(int),
        "Valeur 2016 (M€)": df["valeur_reelle_eur"] / 1e6, "Date de la valeur": df["date_valeur"].dt.date,
        "Estimée (M€)": (df["valeur_estimee_eur"] / 1e6).round(2),
        "Fourchette basse (M€)": (df["estimee_basse_eur"] / 1e6).round(2),
        "Fourchette haute (M€)": (df["estimee_haute_eur"] / 1e6).round(2),
        "Écart (estimée / réelle)": np.exp(df["ecart_log"]).round(2),
        "À examiner": df["sous_evalue"], "Confirmé sans l'effet équipe": df["confirme_sans_equipe"],
    }).reset_index(drop=True)


def affichage(df):
    """Version courte du tableau, pour que tout tienne à l'écran. Le détail est dans l'export et la fiche."""
    t = tableau(df)
    clubs = [", ".join(c["club_name"] + ("" if c["minutes"] else " (banc)") for c in l) for l in df["clubs"]]
    bornes = [f"{b:.1f} à {h:.1f}".replace(".", ",")
              for b, h in zip(t["Fourchette basse (M€)"], t["Fourchette haute (M€)"])]
    return pd.DataFrame({
        "Joueur": t["Joueur"], "Rang": t["Rang"], "Âge": t["Âge"],
        "Poste": t["Poste"].str.replace("défensif", "déf."), "Club(s)": clubs,
        "2016 (M€)": t["Valeur 2016 (M€)"], "Date 2016": t["Date de la valeur"], "Estimée (M€)": t["Estimée (M€)"],
        "Fourchette (M€)": bornes, "Écart": t["Écart (estimée / réelle)"], "À examiner": t["À examiner"],
        "Confirmé sans l'effet équipe": t["Confirmé sans l'effet équipe"]})


def percentiles(df, joueur):
    """Place du joueur parmi ceux du même poste : 80 = il fait mieux que 80 % d'entre eux."""
    pairs = pd.DataFrame(list(df.loc[df["poste"] == joueur["poste"], "stats"]))
    lignes = []
    for cle, libelle in STATS.items():
        v, x = joueur["stats"][cle], pairs[cle].dropna()
        if v is None:
            continue
        rang = ((x < v).sum() + ((x == v).sum() - 1) / 2) / max(len(x) - 1, 1) * 100
        f = 100 if cle == "precision_passes" else 1
        lignes.append({"Statistique": libelle, "Joueur": v * f, "Médiane du poste": x.median() * f,
                       "Percentile": round(rang)})
    return pd.DataFrame(lignes), len(pairs)


def club_actuel(clubs):
    """Dernier club de la saison, d'après sa dernière feuille de match."""
    return max(clubs, key=lambda c: c["dernier_match"] or "")


def proximite_style(styles, club_sb_id):
    """{club: rang de proximité de style} avec le club donné (1 = le plus proche)."""
    x = pd.DataFrame(styles).set_index("club_sb_id")[CRITERES_STYLE].astype(float)
    if club_sb_id not in x.index:
        return {}
    x = (x - x.mean()) / x.std(ddof=0)
    distance = np.sqrt(((x - x.loc[club_sb_id]) ** 2).sum(axis=1)).drop(club_sb_id)
    return {int(c): r for r, c in enumerate(distance.sort_values(kind="stable").index, 1)}


# TEAMMATE n'est pas daté : les liens sont recalculés sur la seule saison 2015/2016
COEQUIPIERS = """
MATCH (p:Player {tm_id: $tm_id})-[:PLAYED_FOR {season: 2015}]->(commun:Club)
      <-[:PLAYED_FOR {season: 2015}]-(ami:Player)-[:PLAYED_FOR {season: 2015}]->(club:Club)
WHERE ami <> p AND club <> commun AND NOT EXISTS { (p)-[:PLAYED_FOR {season: 2015}]->(club) }
RETURN club.club_tm_id AS club_tm_id, ami.name AS coequipier, commun.name AS club_commun
ORDER BY coequipier
"""


def coequipiers(driver, tm_id):
    with driver.session(default_access_mode="READ") as session:
        return session.run(COEQUIPIERS, tm_id=int(tm_id)).data()


def points_par_match(matchs):
    """{club: points par match de la saison}"""
    points, joues = {}, {}
    for m in matchs:
        ecart = m["home_score"] - m["away_score"]
        for club, e in ((m["home_team_id"], ecart), (m["away_team_id"], -ecart)):
            points[club] = points.get(club, 0) + (3 if e > 0 else 1 if e == 0 else 0)
            joues[club] = joues.get(club, 0) + 1
    return {c: points[c] / joues[c] for c in joues}


def clubs_compatibles(proximite, liens, noms, clubs_joueur, tm_vers_sb, points):
    """D'abord les clubs remplissant les deux critères, puis ceux avec un coéquipier, puis 5 au style proche."""
    exclus = {c["club_sb_id"] for c in clubs_joueur}
    amis = {}
    for lien in liens:
        club = tm_vers_sb.get(lien["club_tm_id"])
        if club is not None:
            amis.setdefault(club, []).append(f"{lien['coequipier']} (via {lien['club_commun']})")
    lignes = []
    for club, (nom, championnat) in noms.items():
        rang, connus = proximite.get(club), amis.get(club, [])
        proche = rang is not None and rang <= NB_STYLES_PROCHES
        if club in exclus or not (proche or connus):
            continue
        lignes.append({"Club": nom, "Championnat": championnat, "Points par match": points.get(club), "Style proche": proche, "Rang de style": rang,
                       "Coéquipiers 2015/2016": ", ".join(connus) or "–", "_ordre": 0 if proche and connus else 1 if connus else 2})
    if not lignes:
        return pd.DataFrame()
    t = pd.DataFrame(lignes).sort_values(["_ordre", "Rang de style"])
    t = pd.concat([t[t["_ordre"] < 2], t[t["_ordre"] == 2].head(NB_STYLES_AFFICHES)])
    return t.drop(columns="_ordre").reset_index(drop=True)


def fiabilite():
    """Résultats écrits par lot4.model et lot4.evaluate. None si un fichier manque."""
    try:
        modeles, controle = [json.loads((RESULTATS / f).read_text(encoding="utf-8"))
                             for f in ("modeles.json", "controle_2018.json")]
    except (OSError, ValueError):
        return None
    return {**modeles, "controle": controle}
