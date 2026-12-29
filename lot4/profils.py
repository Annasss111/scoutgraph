"""Profils similaires (EF7) : vecteurs standardisés par poste, recherche exacte ou par $vectorSearch.

Charger le service de recherche : python -m lot4.profils   (à relancer après python -m lot4.model)
"""
import os
import time

import numpy as np
import pandas as pd
from pymongo import MongoClient, UpdateOne
from pymongo.operations import SearchIndexModel

from lot3.common import mongo_db
from lot4.recrutement import SAISON, STATS, charger

MESURES = list(STATS)
QUASI_NUL = 0.05         # sous ce seuil chez les deux joueurs, une mesure n'explique rien
INDEX, VOISINS, CANDIDATS = "profil_cosinus", 10, 200
DEFINITION = {"fields": [
    {"type": "vector", "path": "vecteur", "numDimensions": len(MESURES), "similarity": "cosine"},
    *[{"type": "filter", "path": p} for p in ("sb_id", "poste", "valeur_2016_eur", "age_revolu", "championnats")]]}


def collection():
    uri = os.environ.get("SEARCH_URI", "mongodb://127.0.0.1:27018/?directConnection=true")
    return MongoClient(uri, serverSelectionTimeoutMS=2000)["scoutgraph_search"].player_profile


# --- vecteurs

def mesures(df):
    return pd.DataFrame(list(df["stats"]), index=df.index)[MESURES].astype(float)


def reperes(df):
    """{poste: (moyennes, écarts-types)}"""
    m = mesures(df)
    return {p: (m.loc[g.index].mean(), m.loc[g.index].std(ddof=0).replace(0, 1)) for p, g in df.groupby("poste")}


def vecteurs(df, rep=None):
    """Tableau (joueurs, mesures) centré et réduit par poste. Un score de graphe absent vaut la moyenne du poste."""
    m, rep = mesures(df), rep or reperes(df)
    z = pd.concat([(m.loc[g.index] - rep[p][0]) / rep[p][1] for p, g in df.groupby("poste")])
    return z.loc[df.index].fillna(0.0).to_numpy()


# --- recherche : les deux méthodes appliquent les mêmes filtres et renvoient [(sb_id, score)]

def exacte(df, v, sb_id, valeur_max=None, age_max=None, championnat=None, k=VOISINS):
    """Cosinus calculé sur tous les candidats. None si le joueur n'a pas de profil."""
    ids = df["sb_id"].to_numpy()
    if sb_id not in ids:
        return None
    i = int(np.flatnonzero(ids == sb_id)[0])
    ok = (df["poste"] == df["poste"].iloc[i]).to_numpy() & (ids != sb_id)
    if valeur_max is not None:
        ok &= (df["valeur_reelle_eur"] <= valeur_max).to_numpy()
    if age_max is not None:
        ok &= (df["age_revolu"] <= age_max).to_numpy()
    if championnat:
        ok &= np.array([any(c["competition"] == championnat for c in clubs) for clubs in df["clubs"]], dtype=bool)
    lignes = np.flatnonzero(ok)
    if not len(lignes):
        return []
    cosinus = v[lignes] @ v[i] / (np.linalg.norm(v[lignes], axis=1) * np.linalg.norm(v[i]))
    ordre = np.argsort(-cosinus, kind="stable")[:k]
    return [(int(ids[lignes[o]]), float((1 + cosinus[o]) / 2)) for o in ordre]


def filtre(poste, sb_id, valeur_max=None, age_max=None, championnat=None):
    f = {"poste": poste, "sb_id": {"$ne": int(sb_id)}}
    if valeur_max is not None:
        f["valeur_2016_eur"] = {"$lte": int(valeur_max)}
    if age_max is not None:
        f["age_revolu"] = {"$lte": int(age_max)}
    if championnat:
        f["championnats"] = championnat
    return f


def vectorielle(col, df, v, sb_id, valeur_max=None, age_max=None, championnat=None, k=VOISINS, exact=False):
    """Même recherche par $vectorSearch : les filtres sont appliqués par l'index, pas après."""
    ids = df["sb_id"].to_numpy()
    if sb_id not in ids:
        return None
    i = int(np.flatnonzero(ids == sb_id)[0])
    etape = {"index": INDEX, "path": "vecteur", "queryVector": v[i].tolist(), "limit": k,
             "filter": filtre(df["poste"].iloc[i], sb_id, valeur_max, age_max, championnat)}
    etape |= {"exact": True} if exact else {"numCandidates": CANDIDATS}
    return [(d["sb_id"], d["score"]) for d in col.aggregate([
        {"$vectorSearch": etape}, {"$project": {"_id": 0, "sb_id": 1, "score": {"$meta": "vectorSearchScore"}}}])]


def service_pret(col, df):
    """Index interrogeable et profils à jour. Sans index, $vectorSearch renvoie une liste vide sans erreur."""
    index = list(col.list_search_indexes(INDEX))
    return bool(index) and index[0].get("queryable") is True and col.count_documents(
        {"empreinte": empreinte(df)}) == len(df) == col.estimated_document_count()


def explication(df, v, sb_id, voisin, n=3):
    """Les n mesures les plus proches et les n plus éloignées, en écarts-types du poste.

    Une mesure nulle ou quasi nulle chez les deux joueurs n'est pas citée.
    """
    ids = df["sb_id"].to_numpy()
    a, b = (int(np.flatnonzero(ids == x)[0]) for x in (sb_id, voisin))
    s, t = df["stats"].iloc[a], df["stats"].iloc[b]
    ordre = [j for j in np.argsort(np.abs(v[a] - v[b]), kind="stable")
             if max(s[MESURES[j]] or 0, t[MESURES[j]] or 0) >= QUASI_NUL]

    def texte(j):
        cle = MESURES[j]
        f = 100 if cle == "precision_passes" else 1
        x, y = (df["stats"].iloc[i][cle] for i in (a, b))
        valeurs = " / ".join("–" if z is None else f"{z * f:.{0 if f == 100 else 2}f}".replace(".", ",") for z in (x, y))
        return f"{STATS[cle].split(' (')[0]} ({valeurs})"

    return [texte(j) for j in ordre[:n]], [texte(j) for j in ordre[::-1][:n]]


# --- chargement

def empreinte(df):
    """Change si les profils changent : évite d'utiliser un index resté sur un ancien calcul."""
    contenu = pd.DataFrame({"i": df["sb_id"], "p": df["poste"], "v": df["valeur_reelle_eur"], "a": df["age_revolu"]})
    contenu = pd.concat([contenu, mesures(df).round(6)], axis=1).sort_values("i")
    return f"{pd.util.hash_pandas_object(contenu, index=False).sum():016x}"


def main():
    df = charger(mongo_db())
    if df.empty:
        raise SystemExit("player_value absente : lancer d'abord python -m lot4.model")
    v, marque, col = vecteurs(df), empreinte(df), collection()
    col.create_index([("sb_id", 1), ("season", 1)], unique=True)
    r = col.bulk_write([UpdateOne({"sb_id": int(j.sb_id), "season": SAISON}, {"$set": {
        "nom": j.nom, "poste": j.poste, "valeur_2016_eur": int(j.valeur_reelle_eur), "age_revolu": int(j.age_revolu),
        "championnats": sorted({c["competition"] for c in j.clubs}), "vecteur": x.tolist(), "empreinte": marque}},
        upsert=True) for j, x in zip(df.itertuples(), v)])
    retires = col.delete_many({"empreinte": {"$ne": marque}}).deleted_count
    print(f"player_profile : {col.count_documents({})} profils ({r.upserted_count} ajoutés, {retires} retirés)")

    if not list(col.list_search_indexes(INDEX)):
        col.create_search_index(SearchIndexModel(definition=DEFINITION, name=INDEX, type="vectorSearch"))
        print("index créé")
    # l'index est mis à jour avec un léger retard : attendre qu'il voie tous les profils
    for _ in range(60):
        if service_pret(col, df):
            vus = len(list(col.aggregate([{"$vectorSearch": {
                "index": INDEX, "path": "vecteur", "queryVector": v[0].tolist(), "exact": True, "limit": len(df)}}])))
            if vus == len(df):
                print(f"index prêt : {vus} profils")
                return
        time.sleep(2)
    raise SystemExit("L'index n'est pas prêt après 2 minutes : relancer la commande.")


if __name__ == "__main__":
    main()
