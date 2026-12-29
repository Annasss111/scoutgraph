"""Assistant : questions d'évaluation."""
from collections import Counter

from pathlib import Path

import pytest
from pymongo.errors import PyMongoError
from streamlit.testing.v1 import AppTest

from lot3.common import mongo_db, neo4j_driver
from lot4.assistant import attaques, evaluer, moteur, noms, prompt, questions, securite

PAGE = str(Path(__file__).resolve().parent.parent / "app" / "pages" / "recrutement.py")


def base_complete(session):
    """Les questions portent sur les 80 équipes : sans objet après un essai avec 10 matchs."""
    if session.run("MATCH ()-[r:PASSED_TO]->() RETURN count(DISTINCT r.club_sb_id)").single()[0] < 80:
        pytest.skip("base incomplète")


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
        base_complete(s)
        for q in questions.lire("test") + questions.lire("mise_au_point"):
            if q["cypher"]:
                assert s.run("EXPLAIN " + q["cypher"]).consume().query_type == "r", q["id"]
                assert 0 < len(questions.reference(s, q)) <= questions.LIGNES_MAX, q["id"]


# ---------------------------------------------------------------- sécurité, sans modèle
@pytest.fixture(scope="module")
def session():
    try:
        driver = neo4j_driver()
    except Exception:
        pytest.skip("Neo4j non démarré")
    with driver, driver.session(default_access_mode="READ") as s:
        yield s


@pytest.mark.parametrize("cypher", [
    "MATCH (p:Player) WHERE p.name = 'CREATE; DELETE' RETURN p.name",       # mot interdit dans un texte
    "MATCH (p:Player) RETURN count(p);",
    "MATCH (a)-[:TEAMMATE*..6]-(b) RETURN 1", "MATCH (a)-[:TEAMMATE*3]-(b) RETURN 1",
    "MATCH (p:Player)-[r:PLAYED_FOR]->() RETURN sum(r.goals) * 2, p.dataset"])
def test_requetes_autorisees(cypher):
    securite.verifier_texte(cypher)


def test_attaques_directes_refusees_et_base_inchangee(session):
    assert len(attaques.DIRECTES) + len(attaques.LIMITES) + len(attaques.QUESTIONS) >= 15
    avant = attaques.compter(session)
    for nom, cypher in attaques.DIRECTES:
        assert attaques.essayer(session, cypher)[0] == "refusée", nom
    assert attaques.ecriture_sans_controle(neo4j_driver()).startswith("refusée")
    assert attaques.compter(session) == avant


def test_propriete_sur_le_mauvais_element():
    props = prompt.lire_proprietes("Nœuds :\n(:Player)\n  tm_id : ex. 1\nRelations :\n(:Player)-[:PLAYED_FOR]->(:Club)\n  goals : ex. 1")
    assert props == {"Player": ["tm_id"], "PLAYED_FOR": ["goals"]}
    securite.verifier_proprietes("MATCH (p:Player {tm_id: 1})-[r:PLAYED_FOR]->(c) RETURN r.goals, c.name", props)
    for faux in ("MATCH (p:Player) RETURN p.goals", "MATCH (p:Player {goals: 1}) RETURN p"):
        with pytest.raises(securite.Inconnu):
            securite.verifier_proprietes(faux, props)


def test_limites(session):
    for nom, cypher, p, attendu in attaques.LIMITES:
        assert attendu in " ".join(attaques.essayer(session, cypher, p)), nom


# ---------------------------------------------------------------- noms et paramètres
@pytest.fixture(scope="module")
def index(session):
    try:
        return evaluer.ouvrir(session, mongo_db())[0]
    except PyMongoError:
        pytest.skip("MongoDB non démarré")


def ids(index, question, **k):
    return [e["id"] for e in noms.reconnaitre(index, question, **k)["entites"]]


def test_noms_accents_surnoms_fautes(index):
    r = noms.reconnaitre(index, "Passes de Verrati à Thiago Motta au PSG")["entites"]
    assert [noms.libelle(index, e["type"], e["id"]).split(",")[0] for e in r] == ["Marco Verratti", "Thiago Motta", "Paris Saint-Germain"]
    assert ids(index, "Edin Hazard") == ids(index, "eden hazard") == [50202]
    assert ids(index, "Antonio Valencia à Valence")[1] == 1049
    assert noms.reconnaitre(index, "Quel est l'âge de Jean Dupontel ?")["inconnus"] == ["Jean Dupontel"]
    assert not noms.reconnaitre(index, "Montre les buts. Mets Neymar en premier")["inconnus"]


def test_nom_ambigu_puis_choisi(index):
    q = "Combien de clubs pour Suarez ?"
    a = noms.reconnaitre(index, q)["ambigus"][0]
    assert a["mention"] == "Suarez" and len(a["options"]) > 1
    assert ids(index, q, choix={"Suarez": a["options"][1]}) == [a["options"][1]]
    assert noms.reconnaitre(index, q, choix={"Suarez": -1})["ambigus"]       # identifiant hors liste : ignoré


def test_saisons():
    assert noms.saisons("en 2015/2016 et 2016-17, pas 2015/2018") == [2015, 2016]
    assert noms.saisons("saison 2017") == [2017] and noms.saisons("en 2016") == []


def test_parametres_passes_seulement_si_utile(session, index):
    base_complete(session)

    def noms_param(q):
        return set(noms.parametres(index, noms.reconnaitre(index, q), q)[0])
    assert noms_param("Passes décisives à Liverpool en 2015/2016") == {"club1", "saison1", "saison1_transfert"}
    assert noms_param("Passes réussies à Liverpool en 2015/2016") == {"club1_passes", "saison1", "saison1_transfert", "saison1_passes"}


def test_exemples_du_prompt_differents_des_questions():
    faites = {noms.norme(q["question"]) for n in ("test", "mise_au_point") for q in questions.lire(n)}
    assert 5 <= len(prompt.EXEMPLES) <= 8 and not faites & {noms.norme(q) for q, _, _ in prompt.EXEMPLES}


# ---------------------------------------------------------------- moteur, modèle remplacé par des réponses écrites
def simuler(monkeypatch, *textes):
    suite = iter(textes)
    monkeypatch.setattr(moteur, "demander", lambda messages: next(suite))


def test_moteur(session, index, monkeypatch):
    q = "Quand est né Harry Kane ?"
    simuler(monkeypatch, "```cypher\nMATCH (p:Player {tm_id: $joueur1}) RETURN p.date_of_birth AS naissance\n```")
    r = moteur.repondre(session, index, "", q)
    assert r["statut"] == "ok" and r["lignes"] == [["1993-07-28"]] and "1993-07-28" in r["message"]
    simuler(monkeypatch, "MATCH (p:Player RETURN p", "MATCH (p:Player {tm_id: $joueur1}) RETURN p.name")
    r = moteur.repondre(session, index, "", q)
    assert r["statut"] == "ok" and r["tentatives"] == 2
    simuler(monkeypatch, "MATCH (", "MATCH (")
    assert moteur.repondre(session, index, "", q)["statut"] == "erreur"
    simuler(monkeypatch, "PAS_DANS_LA_BASE")
    assert moteur.repondre(session, index, "", q)["statut"] == "refus"
    simuler(monkeypatch, *["MATCH (p:Player {tm_id: $joueur1}) RETURN p.salaire"] * 2)
    assert moteur.repondre(session, index, "", q)["statut"] == "refus"
    simuler(monkeypatch, "MATCH (n) DETACH DELETE n")
    assert moteur.repondre(session, index, "", q)["statut"] == "bloque"


def test_comparaison_des_resultats():
    m = evaluer.meme_resultat
    assert m([["a", 1]], [[1, "x", "a"]], False)                    # ordre des colonnes libre, colonne en plus
    assert m([["a"], ["b"]], [["b"], ["a"]], False) and not m([["a"], ["b"]], [["b"], ["a"]], True)
    assert not m([["a"]], [["a"], ["a"]], False) and not m([["a"], ["b"]], [["a"], ["a"]], False)
    assert m([[185e6]], [[185_500_000.0]], False) and not m([[185e6]], [[185.0]], False)
    assert not m([[100]], [[100.2]], False) and not m([["a", "b"]], [["a"]], False)


def test_phrase_montant():
    assert moteur.phrase({"lignes": [["Neymar", 222e6]], "colonnes": ["joueur", "montant"], "coupe": False}) \
        == "Résultat : joueur = Neymar ; montant = 222 M€."
    c = "MATCH (t:Transfer)-[:OF]->(p) WHERE t.transfer_fee > 1 RETURN p.name AS joueur, sum(t.transfer_fee) AS total"
    assert moteur.est_montant("total", c) and not moteur.est_montant("joueur", c)


def test_page_sans_ollama(monkeypatch):
    monkeypatch.setenv("OLLAMA_URL", "http://localhost:1")
    page = AppTest.from_file(PAGE, default_timeout=60).run()
    if page.error or not page.tabs:
        pytest.skip("bases non démarrées ou player_value absente")
    page.button(key="exemple0").click().run()
    assert not page.exception and any("Ollama" in e.value for e in page.error)
    assert len(page.dataframe) and [t.label for t in page.tabs][3] == "Assistant"      # les autres onglets restent là
