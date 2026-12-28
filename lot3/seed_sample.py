"""Données d'essai (inventées) pour avancer sans attendre le Lot 1.

Refuse d'écrire dans la base principale. Utiliser : MONGO_DB=scoutgraph_sample
Neo4j Community n'a qu'une base : vider le volume avant de passer aux vraies données.
"""
import random

from lot3.common import mongo_db

SEASON = "2015/2016"


def build(n_teams=6, n_players=11, seed=42):
    rng = random.Random(seed)
    edges, players = [], []
    for t in range(1, n_teams + 1):
        club = 900000 + t
        ids = [club * 100 + i for i in range(n_players)]
        hub = ids[rng.randrange(n_players)]
        for i, a in enumerate(ids):
            players.append({"sb_id": a, "club_sb_id": club, "season": SEASON,
                            "club_name": f"Équipe {t}", "sb_name": f"Joueur {t}-{i + 1}", "minutes": rng.randint(500, 3000)})
            for j, b in enumerate(ids):
                if a == b:
                    continue
                n = rng.randint(1, 30)
                if i // 4 == j // 4:        # petits groupes qui combinent souvent
                    n += 40
                if t % 2 and hub in (a, b): # une équipe sur deux dépend d'un meneur
                    n += 80
                edges.append({"from_sb_id": a, "to_sb_id": b, "club_sb_id": club,
                              "competition_id": "SAMPLE", "season": SEASON, "passes_count": n})
    return edges, players


if __name__ == "__main__":
    db = mongo_db()
    if db.name == "scoutgraph":
        raise SystemExit("Définir MONGO_DB=scoutgraph_sample pour les données d'essai.")
    edges, players = build()
    db.pass_edges.drop()
    db.player_season.drop()
    db.pass_edges.insert_many(edges)
    db.player_season.insert_many(players)
    print(f"{len(edges)} passes agrégées, {len(players)} joueurs dans {db.name}")
