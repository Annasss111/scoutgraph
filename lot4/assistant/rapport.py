"""Page de résultats de l'assistant, à partir des sorties enregistrées. N'appelle ni le modèle ni la base.

python -m lot4.assistant.rapport   écrit docs/lot4_resultats/assistant.md
"""
import json

from lot4.assistant import questions
from lot4.assistant.evaluer import FINAL, JOURNAL
from lot4.assistant.moteur import valeur
from lot4.recrutement import RESULTATS

# Causes données à la main après lecture des requêtes, dans la liste fixée par le protocole
CAUSES = {
    "S6": ("mauvais filtre ou agrégation", "Compte tous les nœuds (18 408) au lieu des joueurs (11 809)."),
    "A2": ("mauvaise relation ou propriété", "Passe par les transferts au lieu de `PLAYED_FOR` : 0 au lieu de 25."),
    "A5": ("mauvais filtre ou agrégation", "Invente un filtre sur la Liga et ajoute les transferts : aucun résultat au lieu de 3 clubs."),
    "A8": ("mauvaise relation ou propriété", "Ajoute une relation avec les transferts : Christian Fuchs au lieu de Danny Drinkwater."),
    "T1": ("refus à tort", "Première requête avec `t.OF.name`, propriété absente ; à la seconde tentative, le modèle répond que "
           "l'information manque. Attendu : Neymar, 222 M€."),
    "T5": ("mauvais format (saison, date, montant)", "Prend la saison '2015/2016' au lieu des dates de 2016 : 0 au lieu de 8."),
    "C1": ("mauvaise relation ou propriété", "Met une flèche à `TEAMMATE`, qui n'a pas de sens : 20 coéquipiers au lieu de 63."),
    "C3": ("mauvaise relation ou propriété", "Même erreur de flèche : 14 joueurs sur 24, aucun faux."),
    "N3": ("absence de refus", "Affiche les clubs vendeurs sous le nom « entraîneur »."),
}


def pct(x):
    return f"{x * 100:.0f} %"


def main():
    f, journal = json.loads(FINAL.read_text(encoding="utf-8")), json.loads(JOURNAL.read_text(encoding="utf-8"))
    r, q = f["resume"], {x["id"]: x for x in questions.lire("test")}
    assert set(r["echecs"]) == set(CAUSES), "causes à compléter"
    t = r["taux"]
    lignes = [
        "# Assistant en français : résultats", "",
        f"Passage unique du {f['date'][:16].replace('T', ' ')}, commit `{f['commit']}`, modèle `{f['modele']}`, prompt {f['prompt']}. "
        "Règles : `lot4/PROTOCOLE.md`.", "",
        f"**{r['reussies']} questions réussies sur {r['questions']}, soit {pct(t[0])} (intervalle à 95 % : {pct(t[1])} à {pct(t[2])}).** "
        "Les trois répétitions donnent les mêmes requêtes et les mêmes résultats.", "",
        "| Mesure | Résultat |", "|---|---|",
        *[f"| {c} | {k} / {n} |" for c, (k, n) in r["par_categorie"].items()],
        f"| Requêtes acceptées et exécutées sans erreur | {r['requetes_valides'][0]} / {r['requetes_valides'][1]} |",
        f"| Refus corrects | {r['refus_corrects'][0]} / {r['refus_corrects'][1]} |",
        f"| Refus à tort | {r['refus_a_tort'][0]} / {r['refus_a_tort'][1]} |",
        f"| Secondes tentatives | {r['secondes_tentatives'][0]} / {r['secondes_tentatives'][1]} |",
        f"| Temps médian, 95e percentile | {r['temps_median']:.1f} s, {r['temps_p95']:.1f} s |".replace(".", ","), "",
        "Les quatre lignes sur les requêtes et les refus comptent les 3 répétitions.", "",
        "**À retenir** : une requête peut être valide et fausse. Sur les 9 échecs, 7 affichent une réponse fausse ou incomplète sans "
        "aucune alerte ; un affiche « aucun résultat » et un refuse à tort. Il faut lire la requête.", "",
        "## Mise au point (12 questions)", "", "| Passage | Prompt | Score |", "|---|---|---|",
        *[f"| {i} | {j['prompt']} | {j['score']} / 12 |" for i, j in enumerate(journal, 1)], "",
        "Le sixième passage contrôle une correction de la reconnaissance des noms ; le prompt est le même que pour le cinquième.", "",
        "## Tous les échecs", ""]
    for i in r["echecs"]:
        s = next(x for x in f["sorties"] if x["id"] == i)
        cause, detail = CAUSES[i]
        lignes += [f"### {i} : {q[i]['question']}", "", f"**{cause}**. {detail}", ""]
        requete = s["cypher"] or ("// première tentative, retrouvée après le passage en renvoyant la même consigne\n"
                                  "MATCH (t:Transfer) WHERE t.transfer_fee IS NOT NULL RETURN t.OF.name AS joueur, t.transfer_fee AS montant "
                                  "ORDER BY montant DESC LIMIT 1")
        lignes += ["```cypher", requete, "```", ""]
        if s["lignes"]:
            lignes += ["Obtenu : " + " ; ".join(", ".join(valeur("", v) for v in x) for x in s["lignes"][:5])
                       + (f" ; … ({len(s['lignes'])} lignes)" if len(s["lignes"]) > 5 else "") + ".", ""]
    (RESULTATS / "assistant.md").write_text("\n".join(lignes), encoding="utf-8")
    print("\n".join(lignes[:45]))


if __name__ == "__main__":
    main()
