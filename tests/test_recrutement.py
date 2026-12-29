"""Page Recrutement : calculs, puis page complète (si les bases locales sont démarrées)."""
from datetime import datetime
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from lot3.common import mongo_db, neo4j_driver
from lot4 import recrutement as r

PAGE = str(Path(__file__).resolve().parent.parent / "app" / "pages" / "recrutement.py")
FERME = "localhost:1"           # port où rien n'écoute : simule un service arrêté


def club(i, nom, championnat="Ligue 1", minutes=1000.0, dernier="2016-05-01"):
    return {"club_sb_id": i, "club_name": nom, "competition": championnat, "minutes": minutes, "dernier_match": dernier}


def joueur(i, nom, clubs, **k):
    d = {"sb_id": i, "nom": nom, "clubs": clubs, "poste": "Ailier", "age_revolu": 25, "minutes": 1000.0,
         "valeur_reelle_eur": 2_000_000, "valeur_estimee_eur": 4_000_000, "estimee_basse_eur": 2_000_000,
         "estimee_haute_eur": 8_000_000, "ecart_log": 0.6931, "rang": i, "sous_evalue": True,
         "confirme_sans_equipe": False, "date_valeur": datetime(2016, 2, 1),
         "stats": {s: float(i) for s in r.STATS}}
    return {**d, **k}


@pytest.fixture
def df():
    return pd.DataFrame([
        joueur(1, "Mauro Zárate", [club(1, "West Ham", "Premier League", 818, "2016-01-02"),
                                   club(2, "Fiorentina", "Serie A", 750, "2016-05-15")]),
        joueur(2, "Ángel Di María", [club(3, "PSG")], age_revolu=30, valeur_reelle_eur=50_000_000),
        joueur(3, "Maxwell", [club(3, "PSG")], age_revolu=34, poste="Latéral", minutes=2000.0)])


def noms(d):
    return list(d["nom"])


def test_filtres(df):
    assert len(r.filtrer(df)) == 3
    assert noms(r.filtrer(df, championnat="Serie A")) == noms(r.filtrer(df, championnat="Premier League")) == ["Mauro Zárate"]
    assert noms(r.filtrer(df, poste="Latéral")) == ["Maxwell"]
    assert noms(r.filtrer(df, ages=(17, 30))) == ["Mauro Zárate", "Ángel Di María"]     # 30 ans inclus
    assert "Ángel Di María" not in noms(r.filtrer(df, valeur_max=2_000_000)) and len(r.filtrer(df, valeur_max=2e6)) == 2
    assert noms(r.filtrer(df, minutes_min=1500)) == ["Maxwell"]
    assert noms(r.filtrer(df, nom=" zarate ")) == ["Mauro Zárate"]
    assert noms(r.filtrer(df, nom="angel di")) == ["Ángel Di María"]
    assert r.filtrer(df, nom="(").empty                 # texte simple, pas une expression régulière


def test_tableau_plusieurs_clubs_et_vide(df):
    t = r.tableau(df)
    assert t["Club(s)"][0] == "West Ham (818 min), Fiorentina (750 min)" and t["Club(s)"][1] == "PSG"
    assert t["Écart (estimée / réelle)"][0] == 2
    assert r.tableau(df.iloc[:0]).empty
    df.at[1, "clubs"] = [club(3, "PSG"), club(4, "Lille", minutes=0)]
    a = r.affichage(df)
    assert list(a["Club(s)"][:2]) == ["West Ham, Fiorentina", "PSG, Lille (banc)"]
    assert a["Fourchette (M€)"][0] == "2,0 à 8,0"


def test_club_actuel_est_le_dernier(df):
    assert r.club_actuel(df["clubs"][0])["club_name"] == "Fiorentina"


def test_percentiles(df):
    d = pd.DataFrame([joueur(i, str(i), []) for i in range(1, 6)] + [joueur(9, "autre", [], poste="Latéral")])
    p = [r.percentiles(d, d.iloc[i])[0]["Percentile"][0] for i in range(5)]
    assert p == [0, 25, 50, 75, 100] and r.percentiles(d, d.iloc[0])[1] == 5
    sans = joueur(7, "x", [])
    sans["stats"]["pagerank_rel"] = None
    assert len(r.percentiles(d, sans)[0]) == len(r.STATS) - 1


def test_clubs_compatibles():
    styles = [{"club_sb_id": i, "passes": i, "density": i, "top3_share": i, "reciprocity": i} for i in range(1, 21)]
    proximite = r.proximite_style(styles, 1)
    assert proximite[2] == 1 and 1 not in proximite and len(proximite) == 19
    liens = [{"club_tm_id": 103, "coequipier": "A", "club_commun": "X"}, {"club_tm_id": 120, "coequipier": "B", "club_commun": "X"},
             {"club_tm_id": 102, "coequipier": "C", "club_commun": "X"}, {"club_tm_id": 999, "coequipier": "D", "club_commun": "X"}]
    t = r.clubs_compatibles(proximite, liens, {i: (f"c{i}", "L") for i in range(1, 21)}, [club(1, "c1"), club(2, "c2", minutes=0)],
                            {100 + i: i for i in range(1, 21)}, {3: 1.5})
    assert "c1" not in set(t["Club"]) and "c2" not in set(t["Club"])        # clubs du joueur, même avec 0 minute
    # les deux critères, puis un coéquipier, puis 5 styles proches au maximum
    assert list(t["Club"]) == ["c3", "c20", "c4", "c5", "c6", "c7", "c8"]
    assert t["Points par match"][0] == 1.5
    assert r.proximite_style(styles, 99) == {}
    assert r.clubs_compatibles({}, [], {1: ("c1", "L")}, [], {}, {}).empty
    assert r.points_par_match([{"home_team_id": 1, "away_team_id": 2, "home_score": 1, "away_score": 0},
                               {"home_team_id": 2, "away_team_id": 1, "home_score": 1, "away_score": 1}]) == {1: 2.0, 2: 0.5}


def test_fiabilite_sans_fichier(tmp_path, monkeypatch):
    monkeypatch.setattr(r, "RESULTATS", tmp_path)
    assert r.fiabilite() is None


# --- page complète

@pytest.fixture(scope="module")
def bases():
    try:
        db = mongo_db()
        if not db.player_value.count_documents({"clubs": {"$exists": True}}):
            pytest.skip("player_value absente")
        neo4j_driver().close()
    except Exception:
        pytest.skip("MongoDB ou Neo4j non démarré")
    return db


def ouvrir():
    import streamlit as st
    st.cache_data.clear()
    st.cache_resource.clear()
    page = AppTest.from_file(PAGE, default_timeout=60).run()
    assert not page.exception
    return page


def chercher(page, nom):
    page.sidebar.slider[0].set_value((page.sidebar.slider[0].min, page.sidebar.slider[0].max))
    page.sidebar.text_input[0].set_value(nom).run()
    assert not page.exception
    return page


def test_page_filtre_age_par_defaut(bases):
    t = ouvrir().dataframe[0].value
    assert t["Âge"].max() == 30 and len(t) == bases.player_value.count_documents({"age_revolu": {"$lte": 30}})


def test_page_joueur_deux_clubs(bases):
    page = chercher(ouvrir(), "zarate")
    assert page.dataframe[0].value["Club(s)"][0] == "West Ham United, Fiorentina"
    assert any("West Ham United (818 min), Fiorentina (751 min)" in m.value for m in page.markdown)
    clubs = set(page.dataframe[2].value["Club"])
    assert clubs and not clubs & {"West Ham United", "Fiorentina"}
    verif, = [e for e in page.expander if "a posteriori" in e.label]
    assert not verif.proto.expanded


def test_page_sans_surnom_et_sans_valeur_2018(bases):
    # sans surnom chez StatsBomb : le nom complet est affiché
    avec_none = {d["sb_id"]: d["sb_name"] for d in bases.player_season.find({"player_nickname": None})}
    sans = bases.player_value.find_one({"sb_id": {"$in": list(avec_none)}})
    assert avec_none[sans["sb_id"]] in chercher(ouvrir(), sans["nom"]).dataframe[0].value["Joueur"].tolist()
    page = chercher(ouvrir(), "maxwell")
    assert [m.value for m in page.metric if m.label == "Juin 2018"] == ["Inconnue"]


def test_page_aucun_resultat(bases):
    page = chercher(ouvrir(), "zzzzz")
    assert any("Aucun joueur" in i.value for i in page.info) and not page.dataframe


def test_page_mongodb_arrete(monkeypatch):
    monkeypatch.setenv("MONGO_URI", f"mongodb://{FERME}/?directConnection=true")
    page = ouvrir()
    assert len(page.error) == 1 and "MongoDB ne répond pas" in page.error[0].value


def test_page_neo4j_arrete(bases, monkeypatch):
    monkeypatch.setenv("NEO4J_URI", f"bolt://{FERME}")
    page = ouvrir()
    assert any("Neo4j ne répond pas" in w.value for w in page.warning)
    assert len(page.dataframe[2].value) > 0                 # les clubs au style proche restent affichés
