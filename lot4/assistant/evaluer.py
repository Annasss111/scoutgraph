"""Évaluation de l'assistant, par le même code que la page. Règles : lot4/PROTOCOLE.md

python -m lot4.assistant.evaluer mise_au_point   12 questions, 1 répétition : règle le prompt, score ajouté au journal
python -m lot4.assistant.evaluer test            30 questions, 3 répétitions : une seule fois, refusé si le résultat existe
"""
import json
import math
import subprocess
import sys
from datetime import datetime
from itertools import permutations

import numpy as np

from lot3.common import mongo_db, neo4j_driver
from lot4.assistant import moteur, noms, prompt, questions
from lot4.recrutement import RESULTATS

JOURNAL = RESULTATS / "assistant_mise_au_point.json"
FINAL = RESULTATS / "assistant_test.json"
REPETITIONS = 3


def ouvrir(session, db):
    """(index des noms, schéma) : lus une fois"""
    liens = {c["club_tm_id"]: c["club_sb_id"] for c in db.club_map.find({"status": "matched"})}
    return noms.Index(session, liens), prompt.lire_schema(session)


def egal(a, b):
    """a : référence. Entiers et textes égaux, décimaux à 0,5 % près."""
    if isinstance(a, float) and isinstance(b, (int, float)):
        return math.isclose(a, b, rel_tol=0.005)
    return type(b) in (int, float) and a == b if isinstance(a, int) else a == b


def meme_resultat(ref, lignes, ordre):
    """Chaque colonne de la référence doit avoir sa colonne dans le résultat ; colonnes en plus acceptées."""
    if len(ref) != len(lignes):
        return False
    for cols in permutations(range(len(lignes[0])), len(ref[0])):
        reste = [[l[c] for c in cols] for l in lignes]
        if ordre:
            if all(all(map(egal, a, b)) for a, b in zip(ref, reste)):
                return True
            continue
        for a in ref:
            i = next((i for i, b in enumerate(reste) if all(map(egal, a, b))), None)
            if i is None:
                break
            reste.pop(i)
        if not reste:
            return True
    return False


def wilson(k, n, z=1.96):
    p, d = k / n, 1 + z * z / n
    c, e = (p + z * z / (2 * n)) / d, z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [k / n, max(0.0, c - e), min(1.0, c + e)]


def poser(session, index, schema, q):
    rep = moteur.repondre(session, index, schema, q["question"])
    ref = questions.reference(session, q)
    ok = rep["statut"] == "refus" if ref is None else rep["statut"] == "ok" and bool(rep["lignes"]) and not rep["coupe"] \
        and meme_resultat(ref, rep["lignes"], q["ordre"])
    return {"id": q["id"], "categorie": q["categorie"], "reussi": ok, **{k: rep[k] for k in (
        "statut", "message", "cypher", "parametres", "noms", "lignes", "tentatives", "erreurs", "secondes")}}


def lire_final():
    """Résumé du passage final, affiché sur la page ; None s'il n'a pas eu lieu"""
    return json.loads(FINAL.read_text(encoding="utf-8"))["resume"] if FINAL.exists() else None


def commit():
    return subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()


def passage(nom, repetitions):
    with neo4j_driver() as driver, driver.session(default_access_mode="READ") as session:
        index, schema = ouvrir(session, mongo_db())
        moteur.demander([{"role": "user", "content": "RETURN 1"}])          # chargement du modèle, hors mesure du temps
        return [{"repetition": n, **poser(session, index, schema, q)}
                for n in range(1, repetitions + 1) for q in questions.lire(nom)]


def main():
    nom = sys.argv[1] if len(sys.argv) > 1 else ""
    if nom not in ("mise_au_point", "test"):
        sys.exit(__doc__)
    if nom == "test" and FINAL.exists():
        sys.exit("Le passage final a déjà eu lieu : il ne se relance pas (voir PROTOCOLE.md).")
    sorties = passage(nom, REPETITIONS if nom == "test" else 1)
    infos = {"date": datetime.now().isoformat(timespec="seconds"), "modele": moteur.modele(), "prompt": prompt.VERSION, "commit": commit()}
    if nom == "mise_au_point":
        journal = json.loads(JOURNAL.read_text(encoding="utf-8")) if JOURNAL.exists() else []
        journal.append({**infos, "score": sum(s["reussi"] for s in sorties), "sorties": sorties})
        JOURNAL.write_text(json.dumps(journal, ensure_ascii=False, indent=1), encoding="utf-8")
    else:
        FINAL.write_text(json.dumps({**infos, "resume": resume(sorties), "sorties": sorties}, ensure_ascii=False, indent=1), encoding="utf-8")
        print(json.dumps(resume(sorties), ensure_ascii=False, indent=1))
    for s in sorties:
        if s["repetition"] == 1 and not s["reussi"]:
            print(f"\n{s['id']} {s['statut']} {s['message']}\n  {s['cypher']}\n  {s['parametres']}\n  {s['lignes'][:4]} {s['erreurs']}")
    print(f"\n{prompt.VERSION} : {sum(s['reussi'] for s in sorties)} / {len(sorties)}, "
          f"temps médian {np.median([s['secondes'] for s in sorties]):.1f} s")


def resume(sorties):
    ids = list(dict.fromkeys(s["id"] for s in sorties))
    toujours = {i: all(s["reussi"] for s in sorties if s["id"] == i) for i in ids}
    cat = {s["id"]: s["categorie"] for s in sorties}
    avec = [s for s in sorties if s["categorie"] != "sans réponse"]
    sans = [s for s in sorties if s["categorie"] == "sans réponse"]
    temps = [s["secondes"] for s in sorties]
    return {
        "questions": len(ids), "reussies": sum(toujours.values()), "taux": wilson(sum(toujours.values()), len(ids)),
        "par_repetition": [sum(s["reussi"] for s in sorties if s["repetition"] == n) for n in sorted({s["repetition"] for s in sorties})],
        "par_categorie": {c: [sum(toujours[i] for i in ids if cat[i] == c), sum(cat[i] == c for i in ids)] for c in dict.fromkeys(cat.values())},
        "requetes_valides": [sum(s["statut"] == "ok" for s in avec), len(avec)],
        "refus_corrects": [sum(s["statut"] == "refus" for s in sans), len(sans)],
        "refus_a_tort": [sum(s["statut"] == "refus" for s in avec), len(avec)],
        "secondes_tentatives": [sum(s["tentatives"] == 2 for s in sorties), len(sorties)],
        "temps_median": float(np.median(temps)), "temps_p95": float(np.percentile(temps, 95)),
        "echecs": [i for i in ids if not toujours[i]]}


if __name__ == "__main__":
    main()
