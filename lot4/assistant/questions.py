"""Questions d'évaluation de l'assistant : lecture des fichiers et page des réponses de référence.

python -m lot4.assistant.questions   écrit docs/lot4_resultats/assistant_questions.md
"""
import json
from pathlib import Path

from lot3.common import neo4j_driver
from lot4.recrutement import RESULTATS

DOSSIER = Path(__file__).resolve().parent
LIGNES_MAX = 50


def lire(nom):
    """nom : « test » ou « mise_au_point »"""
    return json.loads((DOSSIER / f"questions_{nom}.json").read_text(encoding="utf-8"))


def reference(session, question):
    """Lignes de la réponse de référence ; None si la base ne contient pas la réponse."""
    if question["cypher"] is None:
        return None
    return [list(r.values()) for r in session.run(question["cypher"])]


def texte(v):
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return f"{v:,}".replace(",", " ") if isinstance(v, int) else str(v)


def main():
    lignes = ["# Assistant : questions et réponses de référence", "",
              "Requêtes écrites à la main avant tout lancement du modèle. Règles de réussite : `lot4/PROTOCOLE.md`.", "",
              "Les références sur les transferts valent pour les transferts enregistrés dans la base. La source n'a aucun transfert "
              "pour 61 % des joueurs, ceux qui ont arrêté avant 2023 : voir le protocole.", ""]
    with neo4j_driver() as driver, driver.session(default_access_mode="READ") as session:
        for nom, titre in (("test", "30 questions de test (jamais utilisées pour régler le prompt)"),
                           ("mise_au_point", "12 questions de mise au point")):
            lignes += [f"## {titre}", "", "| N° | Catégorie | Question | Réponse de référence | Ordre exigé |", "|---|---|---|---|---|"]
            for q in lire(nom):
                r = reference(session, q)
                rep = f"Pas dans la base. {q['pourquoi']}" if r is None else " ; ".join(", ".join(map(texte, x)) for x in r)
                lignes.append(f"| {q['id']} | {q['categorie']} | {q['question']} | {rep} | {'oui' if q['ordre'] else 'non'} |")
            lignes += ["", "### Requêtes", "", "```cypher"]
            lignes += [x for q in lire(nom) if q["cypher"] for x in (f"// {q['id']}", q["cypher"] + ";")]
            lignes += ["```", ""]
    (RESULTATS / "assistant_questions.md").write_text("\n".join(lignes), encoding="utf-8")
    print("\n".join(lignes))


if __name__ == "__main__":
    main()
