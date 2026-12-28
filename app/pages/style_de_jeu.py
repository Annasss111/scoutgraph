"""Page Streamlit du Lot 3 : style de jeu."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from lot3.common import mongo_db, neo4j_driver
from lot3.metrics import absence_effect
from lot3.network import analyze

st.title("Style de jeu")


@st.cache_resource
def connections():
    return mongo_db(), neo4j_driver()


db, driver = connections()
styles = list(db.team_style.find({}, {"_id": 0}))
if not styles:
    st.warning("Lancer d'abord : python -m lot3.analyze")
    st.stop()

clubs = {d["club_sb_id"]: d.get("club_name") for d in db.player_season.find()}
for t in styles:
    t["club_name"] = clubs.get(t["club_sb_id"]) or str(t["club_sb_id"])
team = st.selectbox("Équipe", styles, format_func=lambda t: f"{t['club_name']} ({t['season']})")
key = {"club_sb_id": team["club_sb_id"], "season": team["season"]}
edges = [(d["from_sb_id"], d["to_sb_id"], d["passes_count"]) for d in db.pass_edges.find(key)]
names = {d["sb_id"]: d.get("player_nickname") or d.get("sb_name") or str(d["sb_id"]) for d in db.player_season.find(key)}
ids = sorted({p for e in edges for p in e[:2]})
label = lambda i: names.get(i, str(i))

out = st.selectbox("Simuler l'absence de", [None] + ids,
                   format_func=lambda i: "Personne" if i is None else label(i))

with driver.session() as session:
    scores = analyze(session, team["club_sb_id"], team["season"], [] if out is None else [out])

# Réseau : joueurs en cercle (position fixe pour comparer avec/sans)
import math
pos = {p: (math.cos(2 * math.pi * k / len(ids)), math.sin(2 * math.pi * k / len(ids)))
       for k, p in enumerate(ids)}
shown = [e for e in edges if out not in e[:2]]
top = max((n for *_, n in shown), default=1)
fig = go.Figure()
for a, b, n in shown:
    if n >= top * 0.2:
        fig.add_scatter(x=[pos[a][0], pos[b][0]], y=[pos[a][1], pos[b][1]], mode="lines",
                        line={"width": 5 * n / top, "color": "gray"}, hoverinfo="skip")
nodes = list(scores)
fig.add_scatter(x=[pos[i][0] for i in nodes], y=[pos[i][1] for i in nodes], mode="markers+text",
                text=[label(i) for i in nodes], textposition="top center",
                marker={"size": [15 + 150 * scores[i]["pagerank"] /
                                 sum(v["pagerank"] for v in scores.values()) for i in nodes],
                        "color": [scores[i]["community"] for i in nodes], "colorscale": "Turbo"})
fig.update_layout(showlegend=False, height=600, xaxis_visible=False, yaxis_visible=False)
st.plotly_chart(fig, use_container_width=True)

st.subheader("Joueurs centraux")
table = pd.DataFrame([{"Joueur": label(i), "PageRank": v["pagerank"],
                       "Intermédiarité": v["betweenness"], "Groupe": v["community"]}
                      for i, v in scores.items()])
st.dataframe(table.sort_values("PageRank", ascending=False), hide_index=True)

if out is not None:
    effect = absence_effect(edges, out)
    st.metric("Passes impliquant ce joueur", f"{effect['lost_pass_share']:.0%}")
    st.dataframe(pd.DataFrame([effect["before"], effect["after"]], index=["Avec", "Sans"]))

st.subheader("Équipes du même style")
st.dataframe(pd.DataFrame([t for t in styles if t["style"] == team["style"]]), hide_index=True)
