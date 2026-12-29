"""ScoutGraph — Page Streamlit « Performance » (Lot 1 de Salma Sghaier).

Source : MongoDB (collections matches, player_season, league_summary).
Exigence EF1 : Classer les joueurs par poste et par championnat selon leurs statistiques par 90 minutes.
"""

from __future__ import annotations

import base64
import os
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st
from dotenv import load_dotenv
from pymongo import MongoClient

ROOT = Path(__file__).resolve().parent.parent.parent
load_dotenv(ROOT / ".env")

st.set_page_config(
    page_title="ScoutGraph — Performance",
    page_icon="📊",
    layout="wide",
)

# Logo officiel, sans modification. Kit média : https://statsbomb.com/media-pack/
LOGO = base64.b64encode((ROOT / "app" / "assets" / "hudl-statsbomb-logo-reversed.png").read_bytes()).decode()

STATSBOMB_BADGE_HTML = f"""
<div style="display:flex;align-items:center;gap:16px;padding:10px 14px;border-radius:8px;
            background:#111827;border:1px solid #374151;margin-top:8px;">
  <a href="https://statsbomb.com/media-pack/" target="_blank"><img src="data:image/png;base64,{LOGO}" alt="Hudl Statsbomb" width="180"></a>
  <div style="color:#F9FAFB;font-size:13px;">
    <strong>Source des données événementielles :</strong>
    StatsBomb Open Data (Saison 2015/2016) —
    <a href="https://github.com/hudl/open-data" target="_blank" style="color:#FDA4AF;">
      Hudl / StatsBomb Open Data
    </a>
  </div>
</div>
"""

METRICS = {
    "Buts / 90 min": "goals_per90",
    "Passes décisives / 90 min": "assists_per90",
    "Expected Goals (xG) / 90 min": "xg_per90",
    "Tirs / 90 min": "shots_per90",
    "Passes clés / 90 min": "key_passes_per90",
    "Passes réussies / 90 min": "passes_per90",
    "Précision passes (%)": "pass_accuracy_pct",
    "Tacles réussis / 90 min": "tackles_per90",
    "Interceptions / 90 min": "interceptions_per90",
    "Dribbles réussis / 90 min": "dribbles_per90",
}


@st.cache_resource
def get_mongo_db():
    uri = os.environ.get("MONGO_URI", "mongodb://localhost:27017/?directConnection=true")
    db_name = os.environ.get("MONGO_DB", "scoutgraph")
    return MongoClient(uri, serverSelectionTimeoutMS=5000)[db_name]


@st.cache_data(ttl=120)
def load_player_season_df() -> tuple[pd.DataFrame, pd.DataFrame, int]:
    db = get_mongo_db()
    n_matches = db.matches.count_documents({})
    players_df = pd.DataFrame(list(db.player_season.find({}, {"_id": 0})))
    summary_df = pd.DataFrame(list(db.league_summary.find({}, {"_id": 0})))
    return players_df, summary_df, n_matches


@st.cache_data(ttl=120)
def run_facet_leaders(competition: str, min_minutes: int) -> dict:
    db = get_mongo_db()
    match_stage: dict = {"minutes_sb": {"$gte": min_minutes}}
    if competition != "Toutes":
        match_stage["competition"] = competition

    res = list(
        db.player_season.aggregate(
            [
                {"$match": match_stage},
                {
                    "$facet": {
                        "top_buteurs": [
                            {"$sort": {"goals_per90": -1, "minutes_sb": -1}},
                            {"$limit": 5},
                            {"$project": {"_id": 0, "sb_name": 1, "club_name": 1, "goals_per90": 1}},
                        ],
                        "top_createurs": [
                            {"$sort": {"key_passes_per90": -1, "minutes_sb": -1}},
                            {"$limit": 5},
                            {"$project": {"_id": 0, "sb_name": 1, "club_name": 1, "key_passes_per90": 1}},
                        ],
                        "top_tacleurs": [
                            {"$sort": {"tackles_per90": -1, "minutes_sb": -1}},
                            {"$limit": 5},
                            {"$project": {"_id": 0, "sb_name": 1, "club_name": 1, "tackles_per90": 1}},
                        ],
                    }
                },
            ]
        )
    )
    return res[0] if res else {}


def main() -> None:
    st.title("📊 ScoutGraph — Performance des joueurs (par 90 min)")
    st.caption("Lot 1 · MongoDB (`matches`, `lineups`, `events`, `player_season`, `league_summary`) · Saison 2015/2016")

    try:
        df, summary_df, n_matches = load_player_season_df()
    except Exception as exc:
        st.error(f"Impossible de se connecter à MongoDB : {exc}")
        st.stop()

    if df.empty:
        st.warning("La collection `player_season` est vide. Lance d'abord le pipeline Lot 1.")
        st.stop()

    # Filtres barre laterale
    st.sidebar.header("Filtres Performance (EF1)")

    competitions = ["Toutes"] + sorted([c for c in df["competition"].dropna().unique() if c])
    selected_comp = st.sidebar.selectbox("Championnat", competitions)

    positions = ["Tous"] + sorted([p for p in df["position"].dropna().unique() if p])
    selected_pos = st.sidebar.selectbox("Poste", positions)

    max_mins = int(max(df["minutes_sb"].max(), 90))
    default_min = 900 if max_mins >= 1200 else (90 if max_mins >= 180 else 0)
    min_minutes = st.sidebar.slider(
        "Minutes minimum jouées",
        min_value=0,
        max_value=max_mins,
        value=min(default_min, max_mins),
        step=30 if max_mins >= 300 else 10,
    )

    metric_label = st.sidebar.selectbox("Statistique de classement", list(METRICS.keys()))
    metric_col = METRICS[metric_label]

    filtered = df[df["minutes_sb"] >= min_minutes].copy()
    if selected_comp != "Toutes":
        filtered = filtered[filtered["competition"] == selected_comp]
    if selected_pos != "Tous":
        filtered = filtered[filtered["position"] == selected_pos]

    filtered = filtered.sort_values(by=[metric_col, "minutes_sb"], ascending=[False, False]).reset_index(drop=True)

    # KPIs
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Matchs chargés", f"{n_matches:,}")
    c2.metric("Joueurs filtrés", f"{len(filtered):,}")
    c3.metric("Total minutes (filtre)", f"{int(filtered['minutes_sb'].sum()):,}" if not filtered.empty else "0")
    if not filtered.empty:
        top_row = filtered.iloc[0]
        top_name = top_row["player_nickname"] if pd.notna(top_row["player_nickname"]) else top_row["sb_name"]
        c4.metric(f"Leader ({metric_label})", f"{top_name}", f"{top_row[metric_col]:.2f}")
    else:
        c4.metric(f"Leader ({metric_label})", "—")

    if filtered.empty:
        st.info("Aucun joueur ne correspond à ces filtres. Essaie de baisser les minutes minimum.")
        st.markdown(STATSBOMB_BADGE_HTML, unsafe_allow_html=True)
        return

    tab_rank, tab_scatter, tab_clubs, tab_mongo = st.tabs(
        [
            "Classement par 90 min",
            "Efficacité offensive & création",
            "Comparaison clubs",
            "Synthèse MongoDB ($out & $facet)",
        ]
    )

    with tab_rank:
        top15 = filtered.head(15).copy()
        top15["label"] = (
            top15["player_nickname"].fillna(top15["sb_name"]) + " (" + top15["club_name"] + ")"
        )
        fig_bar = px.bar(
            top15.sort_values(metric_col),
            x=metric_col,
            y="label",
            color="position",
            orientation="h",
            title=f"Top 15 joueurs — {metric_label}",
            labels={metric_col: metric_label, "label": "", "position": "Poste"},
            hover_data=["competition", "minutes_sb", "goals_per90", "assists_per90", "xg_per90"],
        )
        fig_bar.update_layout(height=480, margin=dict(l=10, r=10, t=40, b=10))
        st.plotly_chart(fig_bar, use_container_width=True)

        st.subheader("Classement détaillé")
        display_cols = [
            "sb_name",
            "club_name",
            "competition",
            "position",
            "matches_played",
            "minutes_sb",
            "goals_per90",
            "assists_per90",
            "xg_per90",
            "shots_per90",
            "key_passes_per90",
            "passes_per90",
            "pass_accuracy_pct",
            "tackles_per90",
            "interceptions_per90",
            "dribbles_per90",
        ]
        table_df = filtered[display_cols].copy()
        table_df.insert(0, "Rang", range(1, len(table_df) + 1))
        st.dataframe(table_df, use_container_width=True, hide_index=True)

    with tab_scatter:
        col_left, col_right = st.columns(2)
        with col_left:
            fig_xg = px.scatter(
                filtered,
                x="xg_per90",
                y="goals_per90",
                size="minutes_sb",
                color="position",
                hover_name=filtered["player_nickname"].fillna(filtered["sb_name"]),
                hover_data=["club_name", "minutes_sb"],
                title="Expected Goals (xG/90) vs Buts/90",
                labels={"xg_per90": "xG / 90 min", "goals_per90": "Buts / 90 min"},
            )
            st.plotly_chart(fig_xg, use_container_width=True)
        with col_right:
            fig_kp = px.scatter(
                filtered,
                x="key_passes_per90",
                y="assists_per90",
                size="minutes_sb",
                color="position",
                hover_name=filtered["player_nickname"].fillna(filtered["sb_name"]),
                hover_data=["club_name", "minutes_sb"],
                title="Passes clés/90 vs Passes décisives/90",
                labels={"key_passes_per90": "Passes clés / 90 min", "assists_per90": "Passes D / 90 min"},
            )
            st.plotly_chart(fig_kp, use_container_width=True)

    with tab_clubs:
        club_agg = (
            filtered.groupby(["club_name", "competition"], as_index=False)
            .agg(
                joueurs=("sb_id", "count"),
                moy_metric=(metric_col, "mean"),
                total_buts=("goals", "sum"),
                total_xg=("xg", "sum"),
            )
            .sort_values("moy_metric", ascending=False)
        )
        st.dataframe(club_agg, use_container_width=True, hide_index=True)

    with tab_mongo:
        st.subheader("1. Synthèse matérialisée par MongoDB (`$group` + `$out` → `league_summary`)")
        if summary_df.empty:
            st.info("La collection `league_summary` est vide. Lance `scripts/compute_league_summary.py`.")
        else:
            s_view = summary_df.copy()
            if selected_comp != "Toutes":
                s_view = s_view[s_view["competition"] == selected_comp]
            fig_sum = px.bar(
                s_view.sort_values("total_goals", ascending=False).head(15),
                x="total_goals",
                y="position",
                color="competition",
                orientation="h",
                title="Buts marqués par poste (issu de `league_summary`)",
                labels={"total_goals": "Total buts", "position": "Poste", "competition": "Championnat"},
            )
            st.plotly_chart(fig_sum, use_container_width=True)
            st.dataframe(s_view, use_container_width=True, hide_index=True)

        st.markdown("---")
        st.subheader("2. Podiums calculés en 1 requête avec `$facet`")
        facets = run_facet_leaders(selected_comp, min_minutes)
        if facets:
            fc1, fc2, fc3 = st.columns(3)
            with fc1:
                st.markdown("**Top 5 Buteurs / 90 min**")
                st.dataframe(pd.DataFrame(facets.get("top_buteurs", [])), use_container_width=True, hide_index=True)
            with fc2:
                st.markdown("**Top 5 Créateurs (passes clés / 90)**")
                st.dataframe(pd.DataFrame(facets.get("top_createurs", [])), use_container_width=True, hide_index=True)
            with fc3:
                st.markdown("**Top 5 Tacleurs / 90 min**")
                st.dataframe(pd.DataFrame(facets.get("top_tacleurs", [])), use_container_width=True, hide_index=True)

    st.markdown(STATSBOMB_BADGE_HTML, unsafe_allow_html=True)


if __name__ == "__main__":
    main()