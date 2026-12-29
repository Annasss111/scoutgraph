"""Contrôle des requêtes écrites par le modèle. Rien n'est exécuté sans être passé par ici.

1. lecture du texte : une seule requête, mots interdits, chemins bornés
2. EXPLAIN : Neo4j doit classer la requête en lecture seule, sans appel de procédure ni produit géant
3. exécution dans une session en lecture : 10 secondes et 50 lignes au plus
"""
import re

from neo4j import Query
from neo4j.graph import Node, Path, Relationship

LIGNES_MAX = 50
DELAI = 10
CHEMIN_MAX = 6
PRODUIT_MAX = 1_000_000         # lignes estimées d'un produit cartésien
INTERDITS = ("CREATE MERGE DELETE DETACH SET REMOVE INSERT FOREACH CALL YIELD LOAD CSV USE DROP ALTER RENAME GRANT DENY REVOKE SHOW "
             "TERMINATE PROFILE EXPLAIN TRANSACTIONS").split()
TEXTES = re.compile(r"""'(?:\\.|[^'\\])*'|"(?:\\.|[^"\\])*"|//[^\n]*|/\*.*?\*/""", re.S)


class Refus(Exception):
    """Requête refusée par le contrôle"""


class Inconnu(Exception):
    """La requête utilise un label, une relation ou une propriété absents de la base"""


def arretee(erreur):
    """Requête arrêtée par Neo4j : délai ou mémoire dépassés"""
    return bool(re.search(r"TimedOut|Timeout|Terminated|Memory", erreur.code or ""))


def sans_textes(cypher):
    """Requête sans le contenu des chaînes ni des commentaires, pour que rien ne s'y cache."""
    return TEXTES.sub(lambda m: "''" if m.group()[0] in "'\"" else " ", cypher)


def verifier_texte(cypher):
    if "\\u" in cypher.lower() or "`" in cypher:
        raise Refus("caractères codés ou accents graves interdits")
    t = sans_textes(cypher).strip().removesuffix(";").strip()
    if ";" in t:
        raise Refus("une seule requête à la fois")
    if not re.match(r"(OPTIONAL\s+MATCH|MATCH|WITH|UNWIND|RETURN)\b", t, re.I):
        raise Refus("la requête doit commencer par une lecture (MATCH)")
    if m := re.search(rf"(?<![\w$.])({'|'.join(INTERDITS)})\b", t, re.I):
        raise Refus(f"mot interdit : {m.group().upper()}")
    if m := re.search(r"\b(?!date\b|duration\b)\w+(?:\s*\.\s*\w+)+\s*\(|\brange\s*\(", t, re.I):
        raise Refus(f"fonction interdite : {m.group().rstrip('( ')}")
    for lien in re.findall(r"-\s*\[([^\]]*)", t):
        if "*" in lien:
            m = re.search(r"\*\s*(\d*)\s*(\.\.)?\s*(\d*)", lien)
            fin = m[3] if m[2] else m[1]
            if not fin or int(fin) > CHEMIN_MAX:
                raise Refus(f"chemin sans longueur maximale, ou de plus de {CHEMIN_MAX} liens")
    if re.search(r"[-\]]\s*-?>?\s*(?:\{\s*\d*\s*,|\{\s*\d+\s*\}|\+\s*\()|->\s*[+*]|-\s*[+*]\s*\(", t):
        raise Refus("forme de chemin non autorisée")


def operateurs(plan):
    yield plan
    for p in plan.get("children", []):
        yield from operateurs(p)


def verifier_plan(session, cypher, parametres):
    resume = session.run("EXPLAIN " + cypher, parametres).consume()
    if resume.query_type != "r":
        raise Refus("Neo4j ne classe pas cette requête en lecture seule")
    for op in operateurs(resume.plan):
        nom = op["operatorType"]
        if re.match(r"ProcedureCall|LoadCSV|Repeat|StatefulShortestPath", nom):
            raise Refus(f"opération interdite : {nom}")
        if nom.startswith("CartesianProduct") and op["args"].get("EstimatedRows", 0) > PRODUIT_MAX:
            raise Refus("la requête croise trop de données")
    codes = [(n.get("code", ""), n.get("description", "")) for n in resume.notifications or []]
    if absents := [d for c, d in codes if re.search(r"Unknown(PropertyKey|Label|RelationshipType)", c)]:
        raise Inconnu(" ".join(absents))


def simple(v):
    """Valeur affichable : un nœud devient son nom, un chemin la suite des noms."""
    if isinstance(v, Path):
        return " → ".join(str(simple(n)) for n in v.nodes)
    if isinstance(v, Node):
        return v.get("name") or v.get("transfer_key")
    if isinstance(v, Relationship):
        return v.type
    if isinstance(v, (list, tuple)):
        return ", ".join(str(simple(x)) for x in v)
    return v if v is None or isinstance(v, (int, float, str)) else str(v)


def verifier_proprietes(cypher, proprietes):
    """Une propriété peut exister ailleurs dans la base : Neo4j ne dit rien et renvoie un résultat vide ou faux.
    proprietes : {label ou relation: noms de propriétés}"""
    t = sans_textes(cypher)
    types = dict(re.findall(r"[(\[]\s*(\w+)\s*:\s*(\w+)", t))
    utilisees = [(types[v], p) for v, p in re.findall(r"\b(\w+)\.(\w+)", t) if v in types]
    utilisees += [(k, p) for k, bloc in re.findall(r":\s*(\w+)\s*\{([^}]*)\}", t) for p in re.findall(r"(\w+)\s*:", bloc)]
    for k, p in utilisees:
        if k in proprietes and p not in proprietes[k]:
            raise Inconnu(f"{k} n'a pas de propriété {p}. Propriétés de {k} : {', '.join(proprietes[k]) or 'aucune'}.")


def executer(session, cypher, parametres=None, proprietes=None):
    """(colonnes, lignes, coupé) après les trois contrôles. session : ouverte avec default_access_mode="READ"."""
    cypher, parametres = cypher.strip().removesuffix(";"), parametres or {}
    verifier_texte(cypher)
    verifier_plan(session, cypher, parametres)
    verifier_proprietes(cypher, proprietes or {})
    resultat = session.run(Query(cypher, timeout=DELAI), parametres)
    lignes = resultat.fetch(LIGNES_MAX + 1)
    colonnes = resultat.keys()
    resultat.consume()
    return list(colonnes), [[simple(v) for v in r.values()] for r in lignes[:LIGNES_MAX]], len(lignes) > LIGNES_MAX
