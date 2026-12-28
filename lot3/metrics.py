"""Calculs purs (sans base) : indicateurs d'équipe et effet d'une absence."""
from collections import defaultdict


def team_metrics(edges):
    """edges : liste de (passeur, receveur, passes)."""
    total = sum(n for *_, n in edges)
    if not total:
        return {"passes": 0, "density": 0.0, "top3_share": 0.0, "reciprocity": 0.0}
    weights = defaultdict(int)
    involvement = defaultdict(int)
    for a, b, n in edges:
        weights[(a, b)] += n
        involvement[a] += n
        involvement[b] += n
    players = len(involvement)
    mutual = sum(min(n, weights.get((b, a), 0)) for (a, b), n in weights.items())
    return {
        "passes": total,
        "density": len(weights) / (players * (players - 1)) if players > 1 else 0.0,
        # part des participations des 3 joueurs les plus sollicités : jeu concentré ou réparti
        "top3_share": sum(sorted(involvement.values(), reverse=True)[:3]) / (2 * total),
        "reciprocity": mutual / total,
    }


def absence_effect(edges, player):
    """Effet brut du retrait d'un joueur (les passes ne sont pas redistribuées)."""
    before = team_metrics(edges)
    after = team_metrics([e for e in edges if player not in e[:2]])
    lost = 1 - after["passes"] / before["passes"] if before["passes"] else 0.0
    return {"before": before, "after": after, "lost_pass_share": lost}
