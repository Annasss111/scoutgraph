"""Schéma lu dans la base, règles et exemples donnés au modèle."""
import re

from lot4.assistant.noms import lexique

VERSION = "v5"
REFUS = "PAS_DANS_LA_BASE"

REGLES = """Tu traduis une question en français en UNE requête Cypher pour Neo4j 5.
Réponds par la requête seule, sans explication.

Règles :
- Utilise uniquement les labels, relations et propriétés du schéma. Respecte le sens des flèches.
- N'utilise que les relations nécessaires à la question : une relation en trop multiplie les lignes et fausse les sommes.
- Utilise seulement les paramètres listés sous la question. Pas de saison ni de club listé : pas de filtre de saison ni de club.
- Une comparaison (>, >=, <) s'écrit dans WHERE, jamais entre accolades.
- Lecture seule : MATCH, WHERE, WITH, RETURN, ORDER BY, LIMIT.
- Un nom reconnu est fourni en paramètre ($joueur1, $club1...) : utilise le paramètre, n'écris jamais le nom.
- Si l'information demandée n'est pas dans le schéma, réponds exactement : PAS_DANS_LA_BASE

Pièges de cette base :
- PLAYED_FOR a une ligne par joueur, club et saison : pour un total par joueur, WITH p, sum(r.goals) AS buts, puis filtre avec WHERE.
- Buts, passes décisives, matchs et minutes sont dans PLAYED_FOR : r.goals, r.assists, r.appearances, r.minutes.
- PASSED_TO sert seulement aux passes entre deux joueurs. Il ne touche jamais un Club : filtre le club avec club_sb_id.
- TEAMMATE n'a pas de sens : écris -[:TEAMMATE]- sans flèche. Deux joueurs peuvent avoir un lien par club : utilise DISTINCT ou sum.
- PASSED_TO va du passeur vers le receveur : (passeur)-[r:PASSED_TO]->(receveur), nombre de passes : sum(r.passes).
- Transfer est un nœud : (t:Transfer)-[:OF]->(joueur), (t)-[:FROM]->(club vendeur), (t)-[:TO]->(club acheteur).
- transfer_fee est en euros : 40 millions = 40000000. 0 = gratuit ou prêt, null = montant inconnu.
- Transfer.date est un texte 'AAAA-MM-JJ' : compare avec des textes. Transfer.season est un texte court.
- Vendre = FROM le club, acheter = TO le club.
- Nombre minimum de liens : MATCH ch = shortestPath((a)-[:TEAMMATE*..6]-(b)) RETURN length(ch). Longueur toujours limitée à 6.
  Trouve d'abord a et b avec leur identifiant : MATCH (a:Player {...}), (b:Club {...}). Un joueur atteint un club par PLAYED_FOR :
  pour suivre plusieurs types de relations, écris [:TEAMMATE|PLAYED_FOR*..6], sans flèche.
- Trie seulement avec ORDER BY ... DESC, et ajoute LIMIT si la question demande un nombre de résultats."""

# Aucun exemple ne reprend une question de test ou de mise au point.
EXEMPLES = [
    ("Combien de matchs Xabi Alonso a-t-il joués en 2015/2016 ?",
     ["$joueur1 : Xabi Alonso -> (:Player {tm_id: $joueur1})", "$saison1 : saison 2015/2016 -> [:PLAYED_FOR {season: $saison1}]"],
     "MATCH (:Player {tm_id: $joueur1})-[r:PLAYED_FOR {season: $saison1}]->(:Club) RETURN sum(r.appearances) AS matchs"),
    ("Quels défenseurs espagnols ont joué au moins 3000 minutes en 2017/2018, et combien ?",
     ["$pays1 : Spain -> (:Player {country_of_citizenship: $pays1})", "$saison1 : saison 2017/2018 -> [:PLAYED_FOR {season: $saison1}]"],
     "MATCH (p:Player {position: 'Defender', country_of_citizenship: $pays1})-[r:PLAYED_FOR {season: $saison1}]->(:Club) "
     "WITH p, sum(r.minutes) AS minutes WHERE minutes >= 3000 RETURN p.name AS joueur, minutes"),
    ("Qui a donné le plus de passes à Toni Kroos au Real Madrid ?",
     ["$joueur1 : Toni Kroos -> (:Player {tm_id: $joueur1})", "$club1_passes : Real Madrid -> [:PASSED_TO {club_sb_id: $club1_passes}]"],
     "MATCH (a:Player)-[r:PASSED_TO {club_sb_id: $club1_passes}]->(:Player {tm_id: $joueur1}) "
     "WITH a, sum(r.passes) AS passes RETURN a.name AS joueur, passes ORDER BY passes DESC LIMIT 1"),
    ("Quel achat de l'Atlético en 2015/2016 a coûté le plus cher, et à quel club ?",
     ["$club1 : Atlético de Madrid -> (:Club {club_tm_id: $club1})",
      "$saison1_transfert : même saison -> (:Transfer {season: $saison1_transfert})"],
     "MATCH (p:Player)<-[:OF]-(t:Transfer {season: $saison1_transfert})-[:TO]->(:Club {club_tm_id: $club1}), (t)-[:FROM]->(v:Club) "
     "WHERE t.transfer_fee > 0 RETURN p.name AS joueur, v.name AS vendeur, t.transfer_fee AS montant ORDER BY montant DESC LIMIT 1"),
    ("Quels clubs ont vendu au moins 5 joueurs pour plus de 10 millions d'euros chacun en 2016/2017 ?",
     ["$saison1_transfert : même saison -> (:Transfer {season: $saison1_transfert})"],
     "MATCH (t:Transfer {season: $saison1_transfert})-[:FROM]->(c:Club) WHERE t.transfer_fee > 10000000 "
     "WITH c, count(t) AS ventes WHERE ventes >= 5 RETURN c.name AS club, ventes"),
    ("Combien de matchs Philipp Lahm et Manuel Neuer ont-ils joués ensemble ?",
     ["$joueur1 : Philipp Lahm -> (:Player {tm_id: $joueur1})", "$joueur2 : Manuel Neuer -> (:Player {tm_id: $joueur2})"],
     "MATCH (:Player {tm_id: $joueur1})-[r:TEAMMATE]-(:Player {tm_id: $joueur2}) RETURN sum(r.shared_games) AS matchs"),
    ("Par quels joueurs passe le plus court chemin de coéquipiers entre Gareth Bale et Marco Reus ?",
     ["$joueur1 : Gareth Bale -> (:Player {tm_id: $joueur1})", "$joueur2 : Marco Reus -> (:Player {tm_id: $joueur2})"],
     "MATCH (a:Player {tm_id: $joueur1}), (b:Player {tm_id: $joueur2}) MATCH ch = shortestPath((a)-[:TEAMMATE*..6]-(b)) "
     "RETURN [n IN nodes(ch) | n.name] AS joueurs"),
    ("Quel est le numéro de maillot de Gareth Bale ?", ["$joueur1 : Gareth Bale -> (:Player {tm_id: $joueur1})"], REFUS),
]


def lire_schema(session):
    """Description du graphe tirée de la base : nœuds, propriétés, types, valeurs, relations et leur sens."""
    def valeurs(motif, prop):
        v = [r[0] for r in session.run(
            f"MATCH {motif} WHERE x.`{prop}` IS NOT NULL RETURN DISTINCT x.`{prop}` AS v ORDER BY v LIMIT 16")]
        if len(v) > 15:             # beaucoup de valeurs : trois exemples suffisent
            v = [r[0] for r in session.run(
                f"MATCH {motif} WHERE x.`{prop}` IS NOT NULL WITH x.`{prop}` AS v, count(*) AS n RETURN v ORDER BY n DESC, v LIMIT 3")]
            return "ex. " + ", ".join(map(repr, v))
        return "valeurs " + ", ".join(map(repr, v))

    lignes, props = ["Nœuds :"], {}
    for r in session.run("MATCH (n) UNWIND labels(n) AS l UNWIND keys(n) AS k WITH DISTINCT l, k RETURN l, k ORDER BY l, k"):
        props.setdefault(r["l"], []).append(r["k"])
    for label, cles in props.items():
        lignes.append(f"(:{label})")
        lignes += [f"  {k} : {valeurs('(x:' + label + ')', k)}" for k in cles]
    lignes.append("Relations :")
    for r in session.run("MATCH (a)-[r]->(b) WITH type(r) AS t, labels(a)[0] AS a, labels(b)[0] AS b, collect(DISTINCT keys(r)) AS k "
                         "RETURN a, t, b, k ORDER BY t").fetch(100):
        lignes.append(f"(:{r['a']})-[:{r['t']}]->(:{r['b']})")
        motif = f"()-[x:{r['t']}]->()"
        lignes += [f"  {k} : {valeurs(motif, k)}" for k in sorted({k for cles in r["k"] for k in cles})]
    return "\n".join(lignes)


def lire_proprietes(schema):
    """{label ou relation: propriétés}, relu dans le texte du schéma"""
    props, cle = {}, None
    for ligne in schema.splitlines():
        if m := re.match(r"\(:\w+\)-\[:(\w+)\]|\(:(\w+)\)$", ligne):
            cle = m[1] or m[2]
            props[cle] = []
        elif cle and (m := re.match(r"  (\w+) :", ligne)):
            props[cle].append(m[1])
    return props


def demande(question, noms):
    return f"Question : {question}\nParamètres :\n" + ("\n".join(noms) or "aucun")


def consigne(schema, question, noms):
    messages = [{"role": "system", "content": f"{REGLES}\n\nSchéma lu dans la base :\n{schema}"}]
    for q, n, c in EXEMPLES:
        messages += [{"role": "user", "content": demande(q, n + lexique(q, any(x.startswith("$club1 ") for x in n)))}, {"role": "assistant", "content": c}]
    return messages + [{"role": "user", "content": demande(question, noms)}]
