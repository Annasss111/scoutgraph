"""Algorithmes Graph Data Science sur le réseau de passes d'une équipe."""
import uuid

PROJECT = """
MATCH (a:Player)-[r:PASSED_TO {club_sb_id: $club, season: $season}]->(b:Player)
WHERE NOT a.sb_id IN $excluded AND NOT b.sb_id IN $excluded
WITH gds.graph.project($name, a, b,
  {relationshipProperties: {passes: toFloat(r.passes), distance: 1.0 / r.passes}},
  {undirectedRelationshipTypes: $undirected}) AS g
RETURN g.nodeCount AS nodes
"""


def teams(session):
    return [(r["club"], r["season"]) for r in session.run(
        "MATCH ()-[r:PASSED_TO]->() RETURN DISTINCT r.club_sb_id AS club, "
        "r.season AS season ORDER BY club, season")]


def _run(session, club, season, excluded, undirected, queries):
    name = f"tmp_{uuid.uuid4().hex}"
    try:
        session.run(PROJECT, name=name, club=club, season=season,
                    excluded=list(excluded), undirected=undirected).consume()
        return [{r["id"]: r["value"] for r in session.run(q, name=name)} for q in queries]
    finally:
        session.run("CALL gds.graph.drop($name, false) YIELD graphName RETURN graphName",
                    name=name).consume()


def analyze(session, club, season, excluded=()):
    """{sb_id: {pagerank, betweenness, community}}"""
    pagerank, betweenness = _run(session, club, season, excluded, [], [
        "CALL gds.pageRank.stream($name, {relationshipWeightProperty: 'passes'}) "
        "YIELD nodeId, score RETURN gds.util.asNode(nodeId).sb_id AS id, score AS value",
        # intermédiarité : beaucoup de passes = distance courte
        "CALL gds.betweenness.stream($name, {relationshipWeightProperty: 'distance'}) "
        "YIELD nodeId, score RETURN gds.util.asNode(nodeId).sb_id AS id, score AS value",
    ])
    community, = _run(session, club, season, excluded, ["*"], [
        "CALL gds.leiden.stream($name, {relationshipWeightProperty: 'passes', "
        "randomSeed: 42, concurrency: 1}) YIELD nodeId, communityId "
        "RETURN gds.util.asNode(nodeId).sb_id AS id, communityId AS value",
    ])
    return {i: {"pagerank": pagerank[i], "betweenness": betweenness.get(i, 0.0),
                "community": community.get(i)} for i in pagerank}
