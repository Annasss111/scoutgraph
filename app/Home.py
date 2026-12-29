"""ScoutGraph — Point d'entree principal de l'application Streamlit multi-pages.

Lancement :
  python -m streamlit run app/Home.py
"""

from __future__ import annotations

import os
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv
from pymongo import MongoClient

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

st.set_page_config(
    page_title="ScoutGraph — Accueil",
    page_icon="⚽",
    layout="wide",
)

st.title("⚽ ScoutGraph — Aide à la décision pour le recrutement")
st.markdown(
    "Identification de joueurs sous-évalués (saison **2015/2016**, "
    "La Liga, Premier League, Serie A, Ligue 1) à partir de **StatsBomb Open Data** "
    "et **Transfermarkt** sur **MongoDB** et **Neo4j**."
)

# Etat rapide de la base MongoDB
try:
    uri = os.environ.get("MONGO_URI", "mongodb://localhost:27017/?directConnection=true")
    db_name = os.environ.get("MONGO_DB", "scoutgraph")
    db = MongoClient(uri, serverSelectionTimeoutMS=3000)[db_name]
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Matchs (MongoDB)", f"{db.matches.count_documents({}):,}")
    c2.metric("Événements (MongoDB)", f"{db.events.count_documents({}):,}")
    c3.metric("Joueurs / saison", f"{db.player_season.count_documents({}):,}")
    c4.metric("Arêtes de passes", f"{db.pass_edges.count_documents({}):,}")
except Exception as exc:
    st.warning(f"MongoDB non accessible : {exc}")

st.markdown("---")
st.subheader("Modules de l'application")

col1, col2 = st.columns(2)

with col1:
    with st.container(border=True):
        st.markdown("### 📊 Lot 1 — Données & Performance")
        st.write(
            "Classement des joueurs par poste et championnat selon leurs "
            "statistiques par 90 minutes (MongoDB)."
        )
        if st.button("Ouvrir la page Performance", type="primary", use_container_width=True):
            st.switch_page("pages/performance.py")

with col2:
    with st.container(border=True):
        st.markdown("### 🔁 Lot 2 — Rapprochement & Transferts")
        st.write(
            "Flux de transferts, chemins entre joueurs et clubs via anciens "
            "coéquipiers, évolution des valeurs marchandes (Neo4j + MongoDB)."
        )
        if st.button("Ouvrir la page Transferts", type="primary", use_container_width=True):
            st.switch_page("pages/transferts.py")

with st.container(border=True):
    st.markdown("### 🕸️ Lot 3 — Style de jeu")
    st.write("Réseaux de passes, joueurs centraux et simulation d'absence.")
    if st.button("Ouvrir la page Style de jeu", type="primary", use_container_width=True):
        st.switch_page("pages/style_de_jeu.py")

with st.container(border=True):
    st.markdown("### 🎯 Lot 4 — Valeur & Recrutement")
    st.write(
        "Joueurs à examiner : valeur réelle et valeur estimée en juin 2016, "
        "fiche joueur, clubs compatibles et fiabilité du modèle."
    )
    if st.button("Ouvrir la page Recrutement", type="primary", use_container_width=True):
        st.switch_page("pages/recrutement.py")

st.markdown("---")
st.caption("Données événementielles : StatsBomb Open Data (Hudl) · Données marchandes : Transfermarkt")