"""Profils similaires : calculs, puis onglet et service (si les bases locales sont démarrées)."""
import numpy as np
import pandas as pd
import pytest
from pymongo.errors import PyMongoError

from lot4 import evaluer_profils as e
from lot4 import profils as p
from lot4 import recrutement as r
from tests.test_recrutement import FERME, bases, club, joueur, ouvrir  # noqa: F401


@pytest.fixture
def df():
    rng = np.random.default_rng(0)
    lignes = [joueur(i, f"j{i}", [club(1, "A", "Serie A" if i % 2 else "Ligue 1")], poste="Ailier" if i <= 30 else "Latéral",
                     age_revolu=18 + i % 15, valeur_reelle_eur=i * 1_000_000,
                     stats=dict(zip(p.MESURES, rng.normal(size=len(p.MESURES))))) for i in range(1, 41)]
    return pd.DataFrame(lignes)


def test_vecteur_sans_information_interdite():
    interdits = ("valeur", "age", "minutes", "championnat", "competition", "club", "points")
    assert not [m for m in p.MESURES if any(m.startswith(i) for i in interdits)]
    assert len(p.MESURES) == 12


def test_standardisation_par_poste(df):
    v = p.vecteurs(df)
    for poste in ("Ailier", "Latéral"):
        g = v[(df["poste"] == poste).to_numpy()]
        assert g.mean(axis=0) == pytest.approx(0, abs=1e-9) and g.std(axis=0) == pytest.approx(1)


def test_score_de_graphe_absent(df):
    df.at[0, "stats"] = {**df.at[0, "stats"], "pagerank_rel": None}
    assert p.vecteurs(df)[0][p.MESURES.index("pagerank_rel")] == 0


def test_recherche_exacte_et_filtres(df):
    v, d = p.vecteurs(df), df.set_index("sb_id")
    tous = p.exacte(df, v, 5)
    ids = [i for i, _ in tous]
    assert len(ids) == 10 and 5 not in ids and set(d.loc[ids, "poste"]) == {"Ailier"}
    scores = [s for _, s in tous]
    assert scores == sorted(scores, reverse=True) and 0 <= min(scores) and max(scores) <= 1
    f = [i for i, _ in p.exacte(df, v, 5, valeur_max=20_000_000, age_max=25, championnat="Serie A")]
    assert f and all(i <= 20 and 18 + i % 15 <= 25 and i % 2 for i in f)


def test_joueur_sans_voisin_et_joueur_absent(df):
    v = p.vecteurs(df)
    assert p.exacte(df, v, 5, valeur_max=0) == []
    assert p.exacte(df, v, 999) is None and p.vectorielle(None, df, v, 999) is None


def test_explication(df):
    a = df.at[0, "stats"]
    df.at[1, "stats"] = {**a, "shots_p90": a["shots_p90"] + 5}
    proches, loin = p.explication(df, p.vecteurs(df), 1, 2)
    assert len(proches) == len(loin) == 3 and loin[0].startswith("Tirs (") and not any(x.startswith("Tirs") for x in proches)


def test_explication_sans_mesure_quasi_nulle(df):
    a = {m: 1.0 + k for k, m in enumerate(p.MESURES)}
    df.at[0, "stats"], df.at[1, "stats"] = {**a, "assists_p90": 0.0, "shots_p90": 0.0}, {**a, "assists_p90": 0.04, "shots_p90": 3.0}
    proches, loin = p.explication(df, p.vecteurs(df), 1, 2)
    assert not any(x.startswith("Passes décisives") for x in proches + loin)
    assert loin[0].startswith("Tirs (0,00 / 3,00)")                     # nul chez un seul : gardé


def test_ecart_apparie():
    r = e.ecart_apparie(np.array([1, 5, 20, 3]), np.array([1, 15, 20, 30]))
    assert r["ecart"][0] == 0.5 and (r["gagnes"], r["perdus"]) == (2, 0)


def test_empreinte_change_avec_les_profils(df):
    avant = p.empreinte(df)
    assert avant == p.empreinte(df.sample(frac=1, random_state=1))
    df.at[0, "stats"] = {**df.at[0, "stats"], "shots_p90": 9.0}
    assert p.empreinte(df) != avant


def test_moities_et_450_minutes():
    dates = {m: f"2016-01-{m:02d}" for m in range(1, 13)}
    joues = {1: [(m, 1, 90.0) for m in range(12, 0, -1)], 2: [(m, 1, 90.0) for m in range(1, 10)]}
    res = e.moities(joues, dates)
    assert set(res) == {1}                                              # le joueur 2 n'a que 360 min en première moitié
    assert [x[0] for x in res[1][0]] == [1, 2, 3, 4, 5, 6] and not {x[0] for x in res[1][0]} & {x[0] for x in res[1][1]}


def test_rangs_et_hasard():
    x = np.random.default_rng(0).normal(size=(200, 12))
    rang, effectif = e.rangs(np.array(["a"] * 200), x, x)
    assert (rang == 1).all() and e.bilan(rang, effectif)["part"][0] == 1
    rang, effectif = e.rangs(np.array(["a"] * 200), x, np.random.default_rng(1).normal(size=(200, 12)))
    b = e.bilan(rang, effectif)
    assert b["hasard"] == pytest.approx(0.05) and b["rapport"][1] < 1 < b["rapport"][2]


# --- service et onglet

@pytest.fixture(scope="module")
def service(bases):  # noqa: F811
    df = r.charger(bases)
    col = p.collection()
    try:
        if not p.service_pret(col, df):
            pytest.skip("profils non chargés : python -m lot4.profils")
    except PyMongoError:
        pytest.skip("service de recherche non démarré")
    return col, df, p.vecteurs(df)


def test_filtres_dans_le_service(service):
    col, df, v = service
    for f in ({}, {"valeur_max": 10_000_000}, {"age_max": 23}, {"championnat": "Serie A"},
              {"valeur_max": 5_000_000, "age_max": 25, "championnat": "Ligue 1"}):
        vrais, trouves = p.exacte(df, v, 3814, **f), p.vectorielle(col, df, v, 3814, exact=True, **f)
        assert [i for i, _ in vrais] == [i for i, _ in trouves]
        assert [s for _, s in vrais] == pytest.approx([s for _, s in trouves], abs=1e-5)
    assert p.vectorielle(col, df, v, 3814, valeur_max=0) == []


def test_service_perime_refuse(service):
    col, df, _ = service
    assert not p.service_pret(col, df.iloc[1:])


def choisir(page, sb_id):
    boite, = [s for s in page.selectbox if s.label == "Joueur de référence"]
    boite.set_value(sb_id).run()
    assert not page.exception
    return page


def resultats(page):
    return [d.value for d in page.dataframe if "Score" in d.value]


def test_onglet_moins_cher_par_defaut(service):
    page = ouvrir()
    assert not resultats(page)                                          # rien tant qu'aucun joueur n'est choisi
    t, = resultats(choisir(page, 3814))
    assert len(t) == 10 and "Riyad Mahrez" not in set(t["Joueur"]) and t["Valeur 2016 (M€)"].max() <= 20
    assert any("$vectorSearch" in c.value for c in page.caption) and not page.warning
    assert any("un style de jeu, pas un niveau" in m.value for m in page.markdown)


def test_onglet_aucun_voisin(service):
    page = choisir(ouvrir(), 3814)
    [n for n in page.number_input if n.label == "Valeur maximale (M€)"][0].set_value(0.0).run()
    assert not page.exception and not resultats(page) and any("Aucun profil" in i.value for i in page.info)


def test_onglet_service_arrete(service, monkeypatch):
    avec, = resultats(choisir(ouvrir(), 3814))
    monkeypatch.setenv("SEARCH_URI", f"mongodb://{FERME}/?directConnection=true")
    page = choisir(ouvrir(), 3814)
    sans, = resultats(page)
    assert any("calcul exact" in w.value for w in page.warning)
    assert list(sans["Joueur"]) == list(avec["Joueur"])
