"""Assistant : question en français -> requête Cypher -> contrôle -> tableau.

Le modèle écrit seulement la requête. Les identifiants viennent de noms.py, la phrase de réponse est écrite par ce code.
Réglages : OLLAMA_URL et OLLAMA_MODEL dans .env
"""
import os
import re
import time

import requests
from neo4j.exceptions import ClientError, Neo4jError

from lot4.assistant import noms, securite
from lot4.assistant.prompt import REFUS, consigne, lire_proprietes

GRAINE = 42


class ModeleAbsent(Exception):
    """Ollama arrêté, ou modèle non téléchargé"""


def modele():
    return os.environ.get("OLLAMA_MODEL", "qwen2.5-coder:7b-instruct-q4_K_M")


def adresse():
    return os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")


def demander(messages):
    try:
        r = requests.post(f"{adresse()}/api/chat", timeout=(3, 120), json={
            "model": modele(), "messages": messages, "stream": False, "keep_alive": "10m",
            "options": {"temperature": 0, "seed": GRAINE, "num_ctx": 8192, "num_predict": 400}})
        r.raise_for_status()
        return r.json()["message"]["content"]
    except (requests.RequestException, KeyError, ValueError) as e:
        raise ModeleAbsent(str(e)) from e


def extraire(texte):
    """Requête seule, sans les balises de code"""
    m = re.search(r"```(?:cypher|sql)?\s*(.*?)(?:```|$)", texte, re.S | re.I)
    return (m[1] if m else texte).strip()


def repondre(session, index, schema, question, choix=None):
    """Dict : statut, message, cypher, parametres, colonnes, lignes, coupe, tentatives, secondes, erreurs.

    statut : ok, choix (nom ambigu), inconnu (nom absent), refus (information absente de la base),
    bloque (contrôle de sécurité), delai, erreur (requête invalide après deux essais)"""
    debut = time.perf_counter()
    rep = {"question": question, "statut": None, "message": "", "cypher": None, "parametres": {}, "colonnes": [], "lignes": [],
           "coupe": False, "tentatives": 0, "erreurs": [], "noms": []}

    def fin(statut, message):
        return {**rep, "statut": statut, "message": message, "secondes": time.perf_counter() - debut}

    r = noms.reconnaitre(index, question, choix)
    if r["inconnus"]:
        return fin("inconnu", f"Je ne trouve pas « {' », « '.join(r['inconnus'])} » parmi les joueurs, clubs et championnats de la base.")
    if r["ambigus"]:
        rep["ambigus"] = r["ambigus"]
        return fin("choix", "Plusieurs possibilités pour ce nom : choisis la bonne.")
    rep["noms"] = [f"{e['mention']} = {noms.libelle(index, e['type'], e['id'])}" for e in r["entites"]]
    rep["parametres"], lignes = noms.parametres(index, r, question)
    proprietes = lire_proprietes(schema)

    messages = consigne(schema, question, lignes)
    for essai in (1, 2):
        rep["tentatives"] = essai
        texte = demander(messages)
        if REFUS in texte:
            rep["cypher"] = None
            return fin("refus", "Cette information n'est pas dans la base.")
        rep["cypher"] = extraire(texte)
        try:
            rep["colonnes"], rep["lignes"], rep["coupe"] = securite.executer(session, rep["cypher"], rep["parametres"], proprietes)
            return fin("ok", phrase(rep))
        except securite.Refus as e:
            return fin("bloque", f"Requête refusée par le contrôle de sécurité : {e}.")
        except securite.Inconnu as e:
            erreur, statut, message = str(e), "refus", "Cette information n'est pas dans la base."
            suite = f"Si l'information demandée n'est pas dans le schéma, réponds {REFUS}."
        except Neo4jError as e:
            if securite.arretee(e):
                return fin("delai", f"La requête a dépassé {securite.DELAI} secondes ou la mémoire autorisée : elle a été arrêtée.")
            if not isinstance(e, ClientError):
                raise
            erreur, statut = e.message or str(e), "erreur"
            message = "Le modèle n'a pas réussi à écrire une requête valide. Essaie de reformuler la question."
            suite = "Corrige la requête."
        rep["erreurs"].append(erreur)
        messages = messages + [{"role": "assistant", "content": rep["cypher"]},
                               {"role": "user", "content": f"Neo4j signale : {erreur[:600]}\n{suite}\n"
                f"Paramètres disponibles, aucun autre : {', '.join('$' + p for p in rep['parametres']) or 'aucun'}. Réponds par la requête seule."}]
    return fin(statut, message)


# ---------------------------------------------------------------- phrase de réponse (écrite par le code, pas par le modèle)
def est_montant(colonne, cypher=""):
    """Montant en euros, d'après le nom de la colonne ou la propriété qu'elle affiche"""
    if re.search(rf"(transfer_fee|market_value_in_eur)\)*\s+AS\s+{re.escape(colonne)}\b", cypher):
        return True
    return bool(re.search(r"montant|prix|depens|fee|valeur|market|recette|cout", noms.norme(colonne).replace(" ", "")))


def valeur(colonne, v, cypher=""):
    if v is None:
        return "inconnu"
    if est_montant(colonne, cypher) and isinstance(v, (int, float)):
        return f"{v / 1e6:,.2f}".replace(",", " ").rstrip("0").rstrip(".").replace(".", ",") + " M€"
    if isinstance(v, float):
        return f"{v:,.2f}".replace(",", " ").rstrip("0").rstrip(".").replace(".", ",")
    return f"{v:,}".replace(",", " ") if isinstance(v, int) and abs(v) >= 10000 else str(v)


def phrase(rep):
    lignes, colonnes, cypher = rep["lignes"], rep["colonnes"], rep.get("cypher") or ""
    if not lignes:
        return "Aucun résultat dans la base pour cette requête."
    if len(lignes) == 1:
        return "Résultat : " + " ; ".join(f"{c.replace('_', ' ')} = {valeur(c, v, cypher)}" for c, v in zip(colonnes, lignes[0])) + "."
    if rep["coupe"]:
        return f"Plus de {securite.LIGNES_MAX} résultats : seuls les {securite.LIGNES_MAX} premiers sont affichés."
    return f"{len(lignes)} résultats. Le premier : " + ", ".join(valeur(c, v, cypher) for c, v in zip(colonnes, lignes[0])) + "."
