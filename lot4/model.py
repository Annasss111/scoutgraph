"""Modèles de valeur, validation croisée imbriquée et collection player_value (règles : PROTOCOLE.md)."""
import json
import os
from datetime import datetime, time, timezone
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")   # le parallélisme se fait entre groupes de validation

import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from pymongo import UpdateOne
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import LinearRegression, Ridge
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.model_selection import GridSearchCV, KFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from lot3.common import mongo_db
from lot4.dataset import MOYENNES, SAISON, TOTAUX, construire

VERSION = "1"
GROUPES, REPETITIONS, TIRAGES = 5, 5, 2000
RESULTATS = Path(__file__).resolve().parent.parent / "docs" / "lot4_resultats"

BLOC_M0 = ["age", "age2", "poste"]
BLOC_M1 = BLOC_M0 + ["minutes", "precision_passes", "championnat"] + [f"{t}_p90" for t in TOTAUX]
BLOC_M2 = BLOC_M1 + ["pagerank_rel", "betweenness_rel"]
BLOC_M3 = BLOC_M2 + ["points_par_match"]
CATEGORIES = ["poste", "championnat"]

# ordre du plus simple au plus complexe : il sert à départager les modèles équivalents
MODELES = {
    "M0": ("lineaire", BLOC_M0),
    "M1 Ridge": ("ridge", BLOC_M1), "M2 Ridge": ("ridge", BLOC_M2), "M3 Ridge": ("ridge", BLOC_M3),
    "M1 boosting": ("boosting", BLOC_M1), "M2 boosting": ("boosting", BLOC_M2),
    "M3 boosting": ("boosting", BLOC_M3),
}
# ajout exploratoire (PROTOCOLE.md, 29/12/2026) : jamais candidat au choix du modèle final
SANS_GRAPHE = {"M3 Ridge sans graphe": ("ridge", BLOC_M1 + ["points_par_match"]),
               "M3 boosting sans graphe": ("boosting", BLOC_M1 + ["points_par_match"])}
TOUS = MODELES | SANS_GRAPHE
STATS = [f"{t}_p90" for t in TOTAUX] + ["precision_passes", "pagerank_rel", "betweenness_rel"]
GRILLES = {
    "ridge": {"modele__alpha": [0.1, 1, 3, 10, 30, 100, 300]},
    "boosting": {"modele__max_iter": [100, 250], "modele__max_leaf_nodes": [4, 8],
                 "modele__min_samples_leaf": [20, 40]},
}


def estimateur(nom, graine):
    """Modèle avec réglages choisis par validation interne (sauf M0, sans réglage)."""
    genre, variables = TOUS[nom]
    numeriques = [v for v in variables if v not in CATEGORIES]
    prepa = ColumnTransformer([
        ("num", StandardScaler(), numeriques),
        ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False),
         [v for v in variables if v in CATEGORIES])])
    modele = {"lineaire": LinearRegression(), "ridge": Ridge(),
              "boosting": HistGradientBoostingRegressor(learning_rate=0.05, l2_regularization=1.0,
                                                        early_stopping=False, random_state=0)}[genre]
    pipe = Pipeline([("prepa", prepa), ("modele", modele)])
    if genre == "lineaire":
        return pipe
    return GridSearchCV(pipe, GRILLES[genre], scoring="neg_mean_absolute_error",
                        cv=KFold(GROUPES, shuffle=True, random_state=100 + graine))


def decoupages(n):
    """[(répétition, entraînement, test)] : les mêmes pour tous les modèles."""
    return [(r, a, b) for r in range(REPETITIONS)
            for a, b in KFold(GROUPES, shuffle=True, random_state=r).split(np.zeros(n))]


def _un_groupe(nom, x, y, r, train, test):
    return r, test, estimateur(nom, r).fit(x.iloc[train], y[train]).predict(x.iloc[test])


def hors_echantillon(df, noms):
    """{modèle: tableau (répétitions, joueurs)} de log(valeur) prédits hors échantillon."""
    y = np.log(df["valeur_2016"].to_numpy())
    taches = [(nom, d) for nom in noms for d in decoupages(len(df))]
    sorties = Parallel(n_jobs=8)(
        delayed(_un_groupe)(nom, df[TOUS[nom][1]], y, *d) for nom, d in taches)
    pred = {nom: np.full((REPETITIONS, len(df)), np.nan) for nom in noms}
    for (nom, _), (r, test, p) in zip(taches, sorties):
        pred[nom][r, test] = p
    return pred


def difference_mae(err_a, err_b, graine=42):
    """Différence de MAE a - b et intervalle bootstrap apparié à 95 %."""
    d = err_a - err_b
    tirages = np.random.default_rng(graine).integers(0, len(d), (TIRAGES, len(d)))
    return d.mean(), *np.percentile(d[tirages].mean(axis=1), [2.5, 97.5])


def choisir(erreurs):
    """Le plus simple des modèles équivalents au meilleur (erreurs : modèle -> erreur absolue par joueur)."""
    meilleur = min(erreurs, key=lambda m: erreurs[m].mean())
    for nom in MODELES:
        if nom == meilleur or difference_mae(erreurs[nom], erreurs[meilleur])[1] <= 0:
            return nom, meilleur


def _importance(nom, x, y, r, train, test):
    modele = estimateur(nom, r).fit(x.iloc[train], y[train])
    base, rng = mean_absolute_error(y[test], modele.predict(x.iloc[test])), np.random.default_rng(r)
    groupes = {v: [v] for v in x.columns if v not in ("age", "age2")} | {"âge": ["age", "age2"]}
    res = {}
    for g, cols in groupes.items():
        hausses = []
        for _ in range(5):
            z = x.iloc[test].copy()
            z[cols] = z[cols].to_numpy()[rng.permutation(len(z))]
            hausses.append(mean_absolute_error(y[test], modele.predict(z)) - base)
        res[g] = np.mean(hausses)
    return res


def importances(df, nom):
    """Hausse de la MAE hors échantillon quand une variable est mélangée."""
    y = np.log(df["valeur_2016"].to_numpy())
    res = pd.DataFrame(Parallel(n_jobs=8)(
        delayed(_importance)(nom, df[MODELES[nom][1]].astype({v: object for v in CATEGORIES}), y, *d)
        for d in decoupages(len(df))))
    return pd.DataFrame({"hausse_mae": res.mean(), "ecart_type": res.std()}).sort_values(
        "hausse_mae", ascending=False)


def ajouter_ecarts(df, pred, final):
    """Écarts et rangs du modèle final, de M0 et, si elle est fournie, de la version sans effet équipe (M2)."""
    df, reel = df.copy(), np.log(df["valeur_2016"])
    for suffixe, nom in (("", final), ("_m0", "M0"), ("_m2", "M2 boosting")):
        if nom not in pred:
            continue
        estime = pred[nom].mean(axis=0)
        df[f"estimee{suffixe}"] = np.exp(estime)
        df[f"ecart{suffixe}"] = estime - reel
        rang = df[f"ecart{suffixe}"].rank(ascending=False, method="first").astype(int)
        df[f"rang{suffixe}"] = rang
        df[f"sous_evalue{suffixe}"] = rang <= round(0.2 * len(df))
    return df


def fourchette(ecart):
    """Percentiles 10 et 90 de valeur réelle / valeur estimée, d'après les erreurs hors échantillon."""
    bas, haut = np.exp(np.percentile(-np.asarray(ecart), [10, 90]))
    return float(bas), float(haut)


def jour(d):
    """Date en datetime pour MongoDB ; None si absente."""
    return None if pd.isna(d) else datetime.combine(d, time(), timezone.utc)


def montant(v):
    return None if pd.isna(v) else int(v)


def enregistrer(db, df, version):
    """Une ligne par joueur et saison ; les lignes d'une ancienne exécution devenues inutiles sont retirées."""
    db.player_value.create_index([("sb_id", 1), ("season", 1)], unique=True)
    db.player_value.create_index("rang")
    bas, haut = fourchette(df["ecart"])
    db.player_value.bulk_write([UpdateOne({"sb_id": int(j.sb_id), "season": SAISON}, {"$set": {
        "tm_id": int(j.tm_id), "nom": j.nom, "club_name": j.club, "competition": j.championnat,
        "poste": j.poste, "age": round(j.age, 2), "minutes": round(j.minutes, 1),
        "valeur_reelle_eur": int(j.valeur_2016),
        "date_valeur": jour(j.date_2016), "age_revolu": int(j.age_revolu), "clubs": j.clubs,
        "historique": [{"date": jour(d), "valeur_eur": v} for d, v in j.historique],
        "estimee_basse_eur": int(round(j.estimee * bas)), "estimee_haute_eur": int(round(j.estimee * haut)),
        "ecart_log_m2": float(j.ecart_m2), "rang_m2": int(j.rang_m2),
        "confirme_sans_equipe": bool(j.sous_evalue and j.sous_evalue_m2),
        "stats": {s: None if pd.isna(getattr(j, s)) else float(getattr(j, s)) for s in STATS},
        # inconnu en juin 2016 : à ne montrer que comme vérification a posteriori
        "a_posteriori": {"valeur_ete2016_eur": montant(j.valeur_ete2016), "date_ete2016": jour(j.date_ete2016),
                         "valeur_2018_eur": montant(j.valeur_2018), "date_2018": jour(j.date_2018)},
        "valeur_estimee_eur": int(round(j.estimee)), "ecart_log": float(j.ecart), "rang": int(j.rang),
        "sous_evalue": bool(j.sous_evalue), "ecart_log_m0": float(j.ecart_m0), "rang_m0": int(j.rang_m0),
        "version_modele": version}}, upsert=True) for j in df.itertuples()])
    retires = db.player_value.delete_many(
        {"season": SAISON, "sb_id": {"$nin": [int(i) for i in df["sb_id"]]}}).deleted_count
    print(f"player_value : {db.player_value.count_documents({})} joueurs ({retires} retirés)")


def main():
    db = mongo_db()
    print("Joueurs conservés à chaque étape :")
    df = construire(db)
    y = np.log(df["valeur_2016"].to_numpy())
    pred = hors_echantillon(df, list(TOUS))
    erreurs = {m: np.abs(p - y).mean(axis=0) for m, p in pred.items()}
    final, meilleur = choisir({m: erreurs[m] for m in MODELES})
    mesures = {m: {"mae": float(np.mean([mean_absolute_error(y, q) for q in p])),
                   "r2": float(np.mean([r2_score(y, q) for q in p]))} for m, p in pred.items()}

    lignes = ["| Modèle | MAE (log) | écart-type | R² (log) | écart-type | MAE - MAE du meilleur [IC 95 %] |",
              "|---|---|---|---|---|---|"]
    for m in MODELES:
        p = pred[m]
        mae = [mean_absolute_error(y, q) for q in p]
        r2 = [r2_score(y, q) for q in p]
        d = difference_mae(erreurs[m], erreurs[meilleur])
        lignes.append(f"| {m} | {np.mean(mae):.3f} | {np.std(mae, ddof=1):.3f} | {np.mean(r2):.3f} | "
                      f"{np.std(r2, ddof=1):.3f} | " + ("meilleur |" if m == meilleur else
                                                       f"{d[0]:+.3f} [{d[1]:+.3f} ; {d[2]:+.3f}] |"))
    apports = ["| Comparaison | Variation de MAE [IC 95 %] |", "|---|---|"]
    for a, b in (("M1", "M0"), ("M2", "M1"), ("M3", "M2")):
        for g in ("Ridge", "boosting"):
            nb = "M0" if b == "M0" else f"{b} {g}"
            d = difference_mae(erreurs[f"{a} {g}"], erreurs[nb])
            apports.append(f"| {a} {g} face à {nb} | {d[0]:+.4f} [{d[1]:+.4f} ; {d[2]:+.4f}] |")
    graphe, comparaison = {}, ["| Modèle | MAE sans graphe | R² sans graphe | MAE avec graphe moins sans graphe [IC 95 %] |",
                               "|---|---|---|---|"]
    for g in ("Ridge", "boosting"):
        sans = f"M3 {g} sans graphe"
        d = difference_mae(erreurs[f"M3 {g}"], erreurs[sans])
        graphe[g] = [float(v) for v in d]
        comparaison.append(f"| M3 {g} | {mesures[sans]['mae']:.3f} | {mesures[sans]['r2']:.3f} | "
                           f"{d[0]:+.4f} [{d[1]:+.4f} ; {d[2]:+.4f}] |")
    df = ajouter_ecarts(df, pred, final)
    bas, haut = fourchette(df["ecart"])
    imp = importances(df, final)
    texte = "\n".join([
        "# Modèles de valeur", "", f"{len(df)} joueurs. Écart-type entre les {REPETITIONS} répétitions.", "",
        *lignes, "", f"Meilleur : **{meilleur}**. Modèle final (le plus simple des équivalents) : **{final}**.",
        "", "## Apport de chaque bloc (négatif = mieux)", "", *apports, "",
        "## M3 sans scores de graphe (exploratoire, ajouté le 29/12/2026)", "", "Négatif = les scores de graphe aident.",
        "", *comparaison, "",
        f"## Importance des variables ({final})", "",
        "Hausse de la MAE hors échantillon quand la variable est mélangée.", "",
        "| Variable | Hausse de MAE | écart-type entre groupes |", "|---|---|---|",
        *[f"| {v} | {r.hausse_mae:.4f} | {r.ecart_type:.4f} |" for v, r in imp.iterrows()], ""])
    RESULTATS.mkdir(parents=True, exist_ok=True)
    (RESULTATS / "modeles.md").write_text(texte, encoding="utf-8")
    (RESULTATS / "modeles.json").write_text(json.dumps({
        "joueurs": len(df), "final": final, "modeles": mesures, "gain_graphe_m3": graphe,
        "fourchette": {"bas": bas, "haut": haut},
        "importances": {v: float(h) for v, h in imp["hausse_mae"].items()}}, indent=1, ensure_ascii=False),
        encoding="utf-8")
    print(texte)
    enregistrer(db, df, f"{final} v{VERSION}")


if __name__ == "__main__":
    main()
