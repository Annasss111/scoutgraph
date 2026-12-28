from datetime import date, datetime

import numpy as np
import pandas as pd
import pytest

from lot4 import dataset, model
from lot4.corrections import dates_naissance, lire


def ligne(sb_id, club, minutes, **k):
    d = {"sb_id": sb_id, "nom": "X", "club_name": club, "competition": "Ligue 1", "position": "Left Back",
         "minutes_sb": minutes, "passes_attempted": 100, "points_par_match": 1.0,
         "pagerank_rel": 1.0, "betweenness_rel": 1.0, **{t: 0 for t in dataset.TOTAUX}}
    return {**d, **k}


def test_regrouper_deux_clubs():
    lignes = [ligne(1, "A", 300, buts_hp=1, passes_completed=50, pagerank_rel=2.0),
              ligne(1, "B", 600, buts_hp=2, passes_completed=80, position="Left Wing"),
              ligne(2, "A", 900), ligne(3, "A", 0)]
    joueurs = {j["sb_id"]: j for j in dataset.regrouper(lignes)}
    assert set(joueurs) == {1, 2}                       # une ligne par joueur, 0 minute ignorée
    j = joueurs[1]
    assert j["minutes"] == 900 and j["nb_clubs"] == 2
    assert j["club"] == "B" and j["poste"] == "Ailier"  # club ayant le plus de minutes
    assert j["buts_hp_p90"] == pytest.approx(0.3)       # total recalculé, pas moyenne des taux
    assert j["precision_passes"] == pytest.approx(0.65)
    assert j["pagerank_rel"] == pytest.approx((2 * 300 + 1 * 600) / 900)


def test_score_absent_ignore():
    j, = dataset.regrouper([ligne(1, "A", 100, pagerank_rel=None), ligne(1, "B", 800, pagerank_rel=3.0)])
    assert j["pagerank_rel"] == 3.0


def test_age():
    assert dataset.age(date(1990, 6, 30)) == pytest.approx(26, abs=0.01)
    assert dataset.age(date(1990, 7, 1)) < 26


def test_valeurs_sans_futur():
    v = [(date(2015, 6, 1), 1), (date(2016, 2, 1), 2), (date(2016, 7, 1), 3), (date(2016, 8, 20), 4)]
    assert dataset.derniere_valeur(v, date(2016, 6, 30)) == (date(2016, 2, 1), 2)
    assert dataset.derniere_valeur(v, date(2016, 7, 1))[1] == 3         # date incluse
    assert dataset.derniere_valeur(v[:1], date(2016, 6, 30)) == (None, None)   # plus de 365 jours
    assert dataset.premiere_valeur(v, *dataset.ETE_2016)[1] == 3


def test_points_par_match():
    m = [{"home_team_id": 1, "away_team_id": 2, "home_score": 2, "away_score": 0},
         {"home_team_id": 2, "away_team_id": 1, "home_score": 1, "away_score": 1}]
    assert dataset.points_par_match(m) == {1: 2.0, 2: 0.5}


def test_corrections():
    assert {c["sb_id"]: c["tm_id"] for c in lire()["joueurs"]} == {6802: 175446, 6559: 126625}
    assert dates_naissance()[79642] == datetime(1986, 4, 16)


INTERDITS = ("valeur", "value", "transf", "fee", "2018", "2016", "tm_", "current", "highest", "community", "club")


def test_aucune_variable_interdite():
    for nom, (_, variables) in model.MODELES.items():
        assert not [v for v in variables if any(i in v.lower() for i in INTERDITS)], nom


def test_decoupages_hors_echantillon():
    d = model.decoupages(50)
    assert len(d) == 25
    for r in range(5):
        assert sorted(i for rep, _, test in d if rep == r for i in test) == list(range(50))
    assert all(not set(a) & set(b) for _, a, b in d)


def test_choix_du_plus_simple_si_equivalent():
    e = np.random.default_rng(0).uniform(0, 1, 500)
    erreurs = {m: e + 0.5 for m in model.MODELES}
    erreurs["M2 Ridge"] = e + np.tile([0.01, -0.01], 250)     # équivalent au meilleur
    erreurs["M3 boosting"] = e - 0.0001
    assert model.choisir(erreurs) == ("M2 Ridge", "M3 boosting")


def test_ecart_positif_si_sous_evalue():
    df = pd.DataFrame({"valeur_2016": [1.0, 10.0, 10.0, 10.0, 10.0]})
    p = np.log(np.full((5, 5), 10.0))
    res = model.ajouter_ecarts(df, {"M0": p, "M1 Ridge": p}, "M1 Ridge")
    assert res["ecart"][0] == pytest.approx(np.log(10)) and res["rang"][0] == 1
    assert res["sous_evalue"].tolist() == [True, False, False, False, False]
