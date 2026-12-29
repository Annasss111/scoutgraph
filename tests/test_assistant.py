"""Assistant : questions d'évaluation."""
from collections import Counter

import pytest

from lot3.common import neo4j_driver
from lot4.assistant import questions


def test_repartition_des_questions():
    test, dev = questions.lire("test"), questions.lire("mise_au_point")
    assert Counter(q["categorie"] for q in test) == {
        "simple": 8, "filtre ou agrégation": 8, "transferts": 6, "coéquipiers ou chemins": 5, "sans réponse": 3}
    assert len(dev) == 12 and len({q["id"] for q in test + dev}) == 42
    assert not {q["question"] for q in test} & {q["question"] for q in dev}
    assert all((q["cypher"] is None) == (q["categorie"] == "sans réponse") for q in test + dev)


def test_references_en_lecture_et_non_vides():
    try:
        driver = neo4j_driver()
    except Exception:
        pytest.skip("Neo4j non démarré")
    with driver, driver.session(default_access_mode="READ") as s:
        for q in questions.lire("test") + questions.lire("mise_au_point"):
            if q["cypher"]:
                assert s.run("EXPLAIN " + q["cypher"]).consume().query_type == "r", q["id"]
                assert 0 < len(questions.reference(s, q)) <= questions.LIGNES_MAX, q["id"]
