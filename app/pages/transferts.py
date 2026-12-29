"""ScoutGraph — Page Streamlit « Transferts » (Lot de Ghaith Sayari).

Connecte :
  - Neo4j   : flux de transferts, plus chers transferts, anciens coéquipiers, plus court chemin
  - MongoDB : évolution des valeurs marchandes 2015-2018 ($setWindowFields -> tm_valuations_enriched & tm_value_summary)

Lancement :
  streamlit run app/pages/transferts.py
"""

from __future__ import annotations

import os
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from dotenv import load_dotenv
from neo4j import GraphDatabase
from pymongo import MongoClient

ROOT = Path(__file__).resolve().parent.parent.parent
load_dotenv(ROOT / ".env")

st.set_page_config(
    page_title="ScoutGraph — Transferts",
    page_icon="⚽",
    layout="wide",
)

LEAGUE_LABELS = {
    "Toutes": None,
    "La Liga (ES1)": "ES1",
    "Premier League (GB1)": "GB1",
    "Serie A (IT1)": "IT1",
    "Ligue 1 (FR1)": "FR1",
}


@st.cache_resource
def get_neo4j_driver():
    uri = os.environ.get("NEO4J_URI", "bolt://localhost:7687")
    user = os.environ.get("NEO4J_USER", "neo4j")
    password = os.environ.get("NEO4J_PASSWORD", "")
    return GraphDatabase.driver(uri, auth=(user, password))


@st.cache_resource
def get_mongo_db():
    uri = os.environ.get("MONGO_URI", "mongodb://localhost:27017")
    db_name = os.environ.get("MONGO_DB", "scoutgraph")
    return MongoClient(uri, serverSelectionTimeoutMS=5000)[db_name]


def neo4j_query(cypher: str, params: dict | None = None) -> list[dict]:
    driver = get_neo4j_driver()
    db_name = os.environ.get("NEO4J_DB", "neo4j")
    with driver.session(database=db_name) as session:
        result = session.run(cypher, params or {})
        return [record.data() for record in result]


@st.cache_data(ttl=300)
def fetch_kpis() -> dict:
    t_row = neo4j_query(
        """
        MATCH (t:Transfer)
        RETURN count(t) AS total_transfers,
               sum(CASE WHEN t.transfer_fee > 0 THEN 1 ELSE 0 END) AS paid_transfers,
               coalesce(sum(CASE WHEN t.transfer_fee > 0 THEN t.transfer_fee ELSE 0 END), 0) AS total_volume
        """
    )[0]
    db = get_mongo_db()
    players_both = db.tm_value_summary.count_documents(
        {"value_jun2016_eur": {"$ne": None}, "value_jun2018_eur": {"$ne": None}}
    )
    return {
        "total_transfers": int(t_row["total_transfers"]),
        "paid_transfers": int(t_row["paid_transfers"]),
        "total_volume_b": float(t_row["total_volume"]) / 1e9,
        "players_both": players_both,
    }


@st.cache_data(ttl=300)
def fetch_transfer_flows(league: str | None, season: str | None, min_fee_eur: float) -> pd.DataFrame:
    rows = neo4j_query(
        """
        MATCH (from:Club)<-[:FROM]-(t:Transfer)-[:TO]->(to:Club)
        WHERE from <> to
          AND t.transfer_fee >= $min_fee
          AND ($season IS NULL OR t.season = $season)
          AND ($league IS NULL OR from.domestic_competition_id = $league OR to.domestic_competition_id = $league)
        RETURN from.name AS club_vendeur,
               to.name AS club_acheteur,
               count(t) AS nb_transferts,
               round(sum(t.transfer_fee)) AS montant_total_eur
        ORDER BY montant_total_eur DESC
        LIMIT 20
        """,
        {"league": league, "season": season, "min_fee": min_fee_eur},
    )
    return pd.DataFrame(rows)


@st.cache_data(ttl=300)
def fetch_top_transfers(league: str | None, season: str | None, min_fee_eur: float) -> pd.DataFrame:
    rows = neo4j_query(
        """
        MATCH (from:Club)<-[:FROM]-(t:Transfer)-[:TO]->(to:Club),
              (t)-[:OF]->(p:Player)
        WHERE t.transfer_fee >= $min_fee
          AND ($season IS NULL OR t.season = $season)
          AND ($league IS NULL OR from.domestic_competition_id = $league OR to.domestic_competition_id = $league)
        RETURN p.name AS joueur,
               from.name AS de,
               to.name AS vers,
               t.date AS date,
               t.season AS saison,
               t.transfer_fee AS montant_eur
        ORDER BY montant_eur DESC
        LIMIT 25
        """,
        {"league": league, "season": season, "min_fee": min_fee_eur},
    )
    return pd.DataFrame(rows)


@st.cache_data(ttl=600)
def fetch_player_options() -> list[tuple[str, int]]:
    rows = neo4j_query(
        """
        MATCH (p:Player)-[:TEAMMATE]-()
        WHERE p.name IS NOT NULL
        WITH DISTINCT p
        RETURN p.name AS name, p.tm_id AS tm_id
        ORDER BY name
        """
    )
    return [(f"{r['name']} ({r['tm_id']})", int(r["tm_id"])) for r in rows]


@st.cache_data(ttl=600)
def fetch_club_options() -> list[tuple[str, int]]:
    rows = neo4j_query(
        """
        MATCH (c:Club)
        WHERE c.name IS NOT NULL AND c.domestic_competition_id IN ['ES1', 'GB1', 'IT1', 'FR1']
        RETURN c.name AS name, c.club_tm_id AS club_tm_id, c.domestic_competition_id AS lg
        ORDER BY name
        """
    )
    return [(f"{r['name']} [{r['lg']}]", int(r["club_tm_id"])) for r in rows]


@st.cache_data(ttl=300)
def fetch_teammate_bridges(player_tm_id: int, club_tm_id: int) -> pd.DataFrame:
    rows = neo4j_query(
        """
        MATCH (p:Player {tm_id: $player_tm_id})-[r:TEAMMATE]-(mate:Player)-[pf:PLAYED_FOR]->(c:Club {club_tm_id: $club_tm_id})
        WHERE p <> mate
        RETURN mate.name AS intermediaire,
               r.shared_games AS matchs_ensemble,
               collect(DISTINCT pf.season) AS saisons_au_club,
               sum(pf.minutes) AS minutes_au_club
        ORDER BY matchs_ensemble DESC, minutes_au_club DESC
        LIMIT 20
        """,
        {"player_tm_id": player_tm_id, "club_tm_id": club_tm_id},
    )
    df = pd.DataFrame(rows)
    if not df.empty and "saisons_au_club" in df.columns:
        df["saisons_au_club"] = df["saisons_au_club"].apply(
            lambda xs: ", ".join(str(x) for x in sorted(x for x in xs if x is not None))
        )
    return df


@st.cache_data(ttl=300)
def fetch_shortest_path(player_tm_id: int, club_tm_id: int) -> list[str]:
    rows = neo4j_query(
        """
        MATCH (p:Player {tm_id: $player_tm_id}), (c:Club {club_tm_id: $club_tm_id})
        MATCH path = shortestPath((p)-[:TEAMMATE|PLAYED_FOR|OF|FROM|TO*..6]-(c))
        RETURN [n IN nodes(path) | coalesce(n.name, n.transfer_key)] AS chemin
        """,
        {"player_tm_id": player_tm_id, "club_tm_id": club_tm_id},
    )
    return rows[0]["chemin"] if rows else []


@st.cache_data(ttl=300)
def fetch_value_summary_top(ascending: bool, limit: int = 15) -> pd.DataFrame:
    db = get_mongo_db()
    direction = 1 if ascending else -1
    docs = list(
        db.tm_value_summary.find(
            {"delta_2016_2018_eur": {"$ne": None}},
            {
                "_id": 0,
                "player_name": 1,
                "tm_id": 1,
                "competition_id_2018": 1,
                "value_jun2016_eur": 1,
                "value_jun2018_eur": 1,
                "delta_2016_2018_eur": 1,
                "pct_change_2016_2018": 1,
            },
        )
        .sort("delta_2016_2018_eur", direction)
        .limit(limit)
    )
    return pd.DataFrame(docs)


@st.cache_data(ttl=300)
def fetch_player_valuation_curve(tm_id: int) -> pd.DataFrame:
    db = get_mongo_db()
    docs = list(
        db.tm_valuations_enriched.find(
            {"tm_id": tm_id},
            {
                "_id": 0,
                "date": 1,
                "market_value_in_eur": 1,
                "rolling_avg_3": 1,
                "delta_eur": 1,
                "pct_change": 1,
            },
        ).sort("date", 1)
    )
    return pd.DataFrame(docs)


def render_sankey(df: pd.DataFrame) -> go.Figure:
    top_df = df.head(15)
    sources = top_df["club_vendeur"].tolist()
    targets = top_df["club_acheteur"].tolist()
    labels = list(dict.fromkeys(sources + targets))
    label_to_idx = {name: i for i, name in enumerate(labels)}

    fig = go.Figure(
        data=[
            go.Sankey(
                node=dict(pad=16, thickness=18, label=labels),
                link=dict(
                    source=[label_to_idx[s] for s in sources],
                    target=[label_to_idx[t] for t in targets],
                    value=(top_df["montant_total_eur"] / 1e6).tolist(),
                ),
            )
        ]
    )
    fig.update_layout(
        title="Flux financiers inter-clubs (Top 15, en M€)",
        height=460,
        margin=dict(l=10, r=10, t=40, b=10),
    )
    return fig


def main() -> None:
    st.title("⚽ ScoutGraph — Transferts & Réseau")
    st.caption("Transfermarkt 2015–2018 · La Liga, Premier League, Serie A, Ligue 1 · Neo4j + MongoDB")

    # Sidebar filters
    st.sidebar.header("Filtres transferts")
    league_label = st.sidebar.selectbox("Championnat", list(LEAGUE_LABELS.keys()))
    league_code = LEAGUE_LABELS[league_label]
    season_label = st.sidebar.selectbox("Saison", ["Toutes", "14/15", "15/16", "16/17", "17/18", "18/19"])
    season_val = None if season_label == "Toutes" else season_label
    min_fee_m = st.sidebar.slider("Montant minimum (M€)", min_value=0, max_value=100, value=1, step=1)
    min_fee_eur = float(min_fee_m) * 1e6

    # KPIs
    try:
        kpis = fetch_kpis()
    except Exception as exc:
        st.error(f"Impossible de se connecter à Neo4j ou MongoDB : {exc}")
        st.stop()

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Transferts (graphe)", f"{kpis['total_transfers']:,}")
    c2.metric("Transferts payants", f"{kpis['paid_transfers']:,}")
    c3.metric("Volume total", f"{kpis['total_volume_b']:.2f} Md€")
    c4.metric("Joueurs valorisés 2016 & 2018", f"{kpis['players_both']:,}")

    st.caption("Source incomplète : aucun transfert pour 61 % des joueurs ayant joué sur la période. Les totaux sont des minimums.")

    tab_flows, tab_paths, tab_values = st.tabs(
        ["Flux de transferts", "Chemins joueur → club", "Valeurs marchandes (2015–2018)"]
    )

    # TAB 1: Transfer flows
    with tab_flows:
        flows_df = fetch_transfer_flows(league_code, season_val, min_fee_eur)
        if flows_df.empty:
            st.info("Aucun transfert ne correspond à ces filtres.")
        else:
            col_sankey, col_bar = st.columns([1.2, 1])
            with col_sankey:
                st.plotly_chart(render_sankey(flows_df), use_container_width=True)
            with col_bar:
                bar_df = flows_df.head(10).copy()
                bar_df["paire"] = bar_df["club_vendeur"] + " → " + bar_df["club_acheteur"]
                bar_df["montant_M€"] = bar_df["montant_total_eur"] / 1e6
                fig_bar = px.bar(
                    bar_df.sort_values("montant_M€"),
                    x="montant_M€",
                    y="paire",
                    orientation="h",
                    title="Top 10 paires vendeur → acheteur (M€)",
                    labels={"montant_M€": "Montant (M€)", "paire": ""},
                )
                fig_bar.update_layout(height=460, margin=dict(l=10, r=10, t=40, b=10))
                st.plotly_chart(fig_bar, use_container_width=True)

            st.subheader("Plus gros transferts individuels")
            top_df = fetch_top_transfers(league_code, season_val, min_fee_eur)
            if not top_df.empty:
                show_df = top_df.copy()
                show_df["montant_M€"] = (show_df["montant_eur"] / 1e6).round(2)
                st.dataframe(
                    show_df[["joueur", "de", "vers", "date", "saison", "montant_M€"]],
                    use_container_width=True,
                    hide_index=True,
                )

    # TAB 2: Player -> Club paths
    with tab_paths:
        st.subheader("Anciens coéquipiers intermédiaires & plus court chemin")
        players = fetch_player_options()
        clubs = fetch_club_options()

        default_player_idx = next((i for i, (_, tid) in enumerate(players) if tid == 68290), 0)
        default_club_idx = next((i for i, (_, cid) in enumerate(clubs) if cid == 583), 0)

        col_p, col_c = st.columns(2)
        with col_p:
            player_choice = st.selectbox("Joueur", players, index=default_player_idx, format_func=lambda x: x[0])
        with col_c:
            club_choice = st.selectbox("Club cible", clubs, index=default_club_idx, format_func=lambda x: x[0])

        player_tm_id = player_choice[1]
        club_tm_id = club_choice[1]

        path_nodes = fetch_shortest_path(player_tm_id, club_tm_id)
        if path_nodes:
            st.success(f"Plus court chemin ({len(path_nodes) - 1} sauts) : " + "  →  ".join(path_nodes))
        else:
            st.warning("Aucun chemin trouvé en 6 sauts ou moins.")

        bridges_df = fetch_teammate_bridges(player_tm_id, club_tm_id)
        if bridges_df.empty:
            st.info("Aucun ancien coéquipier direct trouvé pour ce club.")
        else:
            st.dataframe(bridges_df, use_container_width=True, hide_index=True)

    # TAB 3: Market value evolution ($setWindowFields)
    with tab_values:
        st.subheader("Évolution des valeurs marchandes (juin 2016 → juin 2018)")
        col_gain, col_loss = st.columns(2)
        with col_gain:
            st.markdown("**Top 15 hausses**")
            gain_df = fetch_value_summary_top(ascending=False, limit=15)
            st.dataframe(gain_df, use_container_width=True, hide_index=True)
        with col_loss:
            st.markdown("**Top 15 baisses**")
            loss_df = fetch_value_summary_top(ascending=True, limit=15)
            st.dataframe(loss_df, use_container_width=True, hide_index=True)

        st.markdown("---")
        st.subheader("Courbe individuelle 2015–2018 (avec moyenne mobile 3 points)")
        curve_choice = st.selectbox(
            "Choisir un joueur pour sa courbe",
            players,
            index=next((i for i, (_, tid) in enumerate(players) if tid == 28003), 0),
            format_func=lambda x: x[0],
            key="curve_player",
        )
        curve_df = fetch_player_valuation_curve(curve_choice[1])
        if curve_df.empty:
            st.info("Aucune valorisation trouvée sur 2015–2018 pour ce joueur.")
        else:
            curve_df["valeur_M€"] = curve_df["market_value_in_eur"] / 1e6
            curve_df["moy_mobile_3_M€"] = curve_df["rolling_avg_3"] / 1e6
            fig_curve = px.line(
                curve_df,
                x="date",
                y=["valeur_M€", "moy_mobile_3_M€"],
                markers=True,
                title=f"Évolution de la valeur marchande — {curve_choice[0]}",
                labels={"value": "Valeur (M€)", "date": "Date", "variable": "Série"},
            )
            st.plotly_chart(fig_curve, use_container_width=True)


if __name__ == "__main__":
    main()
