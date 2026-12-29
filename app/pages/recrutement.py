"""Page Streamlit du Lot 4 : joueurs à examiner en juin 2016."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from neo4j.exceptions import DriverError, Neo4jError
from pymongo.errors import PyMongoError

from lot3.common import mongo_db, neo4j_driver
from lot4 import profils
from lot4 import recrutement as r
from lot4.assistant import evaluer, moteur, noms

BLEU, GRIS, GRILLE = "#257de0", "#8a8a8a", "rgba(128,128,128,0.25)"
SOURCES = ("Source des données de match : [StatsBomb Open Data](https://github.com/statsbomb/open-data) (Hudl), "
           "saison 2015/2016 · Valeurs marchandes : Transfermarkt, via transfermarkt-datasets")

st.set_page_config(page_title="ScoutGraph — Recrutement", page_icon="🎯", layout="wide")


@st.cache_resource
def base():
    return mongo_db()


@st.cache_resource
def graphe():
    return neo4j_driver()


@st.cache_data(ttl=300, show_spinner="Lecture du classement…")
def lire_donnees():
    db = base()
    clubs = {d["_id"]: (d["nom"], d["championnat"]) for d in db.player_season.aggregate([
        {"$match": {"season": r.SAISON}},
        {"$group": {"_id": "$club_sb_id", "nom": {"$first": "$club_name"}, "championnat": {"$first": "$competition"}}}])}
    styles = list(db.team_style.find({"season": r.SAISON}, {"_id": 0}))
    liens = {c["club_tm_id"]: c["club_sb_id"] for c in db.club_map.find({"status": "matched"})}
    points = r.points_par_match(db.matches.find({"season": r.SAISON}))
    return r.charger(db), clubs, styles, liens, points


@st.cache_data(ttl=300)
def lire_coequipiers(tm_id):
    return r.coequipiers(graphe(), tm_id)


@st.cache_resource
def recherche():
    return profils.collection()


@st.cache_data(ttl=60, show_spinner="Connexion au service de recherche…")
def service_pret(_df, marque):
    """Vérifié une fois par minute : sans service, la page n'attend pas à chaque clic."""
    try:
        return profils.service_pret(recherche(), _df)
    except PyMongoError:
        return False


def nombre(v, decimales=1):
    return f"{v:,.{decimales}f}".replace(",", " ").replace(".", ",")


def millions(v):
    return f"{nombre(v / 1e6, 2 if v < 1e6 else 1)} M€"


def intervalle(t):
    return f"{nombre(t[0], 3)} [{nombre(t[1], 3)} ; {nombre(t[2], 3)}]"


def filtres(df):
    s = st.sidebar
    s.header("Filtres Recrutement")
    championnat = s.selectbox("Championnat", [None] + sorted({c["competition"] for l in df["clubs"] for c in l}),
                              format_func=lambda c: c or "Tous")
    poste = s.selectbox("Poste", [None] + sorted(df["poste"].unique()), format_func=lambda p: p or "Tous")
    bas, haut = int(df["age_revolu"].min()), int(df["age_revolu"].max())
    ages = s.slider("Âge au 30/06/2016", bas, haut, (bas, 30))
    plafond = float(np.ceil(df["valeur_reelle_eur"].max() / 1e6))
    valeur = s.number_input("Valeur 2016 maximale (M€)", 0.0, plafond, plafond, step=1.0)
    minutes = s.slider("Minutes minimales", 900, int(df["minutes"].max()), 900, step=50)
    nom = s.text_input("Nom du joueur", placeholder="Ex. : Zárate")
    return r.filtrer(df, championnat, poste, ages, valeur * 1e6, minutes, nom)


def classement(choix, total):
    st.caption(f"{len(choix)} joueurs sur {total}. Le rang est celui du classement complet, avant filtres. "
               "Sur un petit écran, faire défiler le tableau vers la droite.")
    st.dataframe(r.affichage(choix), hide_index=True, width="stretch", height=560, column_config={
        "Joueur": st.column_config.TextColumn(pinned=True, width=120),
        "Rang": st.column_config.NumberColumn(width=45), "Âge": st.column_config.NumberColumn(width=40),
        "Poste": st.column_config.TextColumn(width=145), "Club(s)": st.column_config.TextColumn(width=190),
        "2016 (M€)": st.column_config.NumberColumn(format="%.2f", width=75, help="Dernière valeur connue au 30/06/2016."),
        "Date 2016": st.column_config.DateColumn(format="DD/MM/YYYY", width=85, help="Date de la valeur 2016."),
        "Estimée (M€)": st.column_config.NumberColumn(format="%.2f", width=90),
        "Fourchette (M€)": st.column_config.TextColumn(width=105),
        "Écart": st.column_config.NumberColumn(
            format="× %.2f", width=65, help="× 2 : le modèle estime une valeur deux fois plus élevée que la valeur de 2016."),
        "À examiner": st.column_config.CheckboxColumn(width=80, help="Parmi les 20 % d'écarts les plus élevés."),
        "Confirmé sans l'effet équipe": st.column_config.CheckboxColumn(
            help="Aussi dans les 20 % les plus élevés d'un modèle qui ignore les résultats de l'équipe. "
                 "C'est une information : rien ne montre que ces joueurs progressent davantage."),
    })
    st.download_button("Exporter en CSV", r.tableau(choix).to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig"),
                       "joueurs_a_examiner.csv", "text/csv")
    st.caption("Fourchette : 80 % des joueurs du modèle ont une valeur réelle dans la leur, "
               "d'après les erreurs hors échantillon. « Banc » : le joueur était sur la feuille de match mais n'a pas joué. "
               "L'export contient aussi les minutes, au total et par club.")


def graphique_percentiles(p):
    p = p.iloc[::-1]
    fig = go.Figure(go.Bar(
        x=p["Percentile"], y=p["Statistique"], orientation="h", marker_color=BLEU, width=0.55,
        text=p["Percentile"], textposition="outside", cliponaxis=False,
        customdata=p[["Joueur", "Médiane du poste"]],
        hovertemplate="%{y}<br>Joueur : %{customdata[0]:.2f}<br>Médiane du poste : %{customdata[1]:.2f}"
                      "<br>Percentile : %{x}<extra></extra>"))
    fig.add_vline(x=50, line={"color": GRIS, "width": 1, "dash": "dash"})
    fig.update_layout(height=430, margin={"l": 0, "r": 30, "t": 10, "b": 0}, bargap=0.4, separators=", ")
    fig.update_xaxes(range=[0, 104], title="Percentile (tirets : milieu du poste)", gridcolor=GRILLE)
    return fig


def graphique_valeurs(historique):
    h = pd.DataFrame(historique)
    fig = go.Figure(go.Scatter(
        x=h["date"], y=h["valeur_eur"] / 1e6, mode="lines+markers", line={"color": BLEU, "width": 2, "shape": "hv"},
        marker={"size": 8}, hovertemplate="%{x|%d/%m/%Y} : %{y:.2f} M€<extra></extra>"))
    fig.update_layout(height=430, margin={"l": 0, "r": 10, "t": 10, "b": 0}, separators=", ")
    fig.update_xaxes(range=[h["date"].min() - pd.Timedelta(days=60), "2016-06-30"], tickformat="%m/%Y", showgrid=False)
    fig.update_yaxes(rangemode="tozero", title="Valeur (M€)", gridcolor=GRILLE)
    return fig


def compatibles(j, clubs, styles, liens, points):
    st.subheader("Clubs compatibles : une piste, pas une prévision")
    actuel = r.club_actuel(j["clubs"])
    st.markdown(
        f"Un club est proposé s'il remplit au moins un critère :\n"
        f"- **style proche** : parmi les {r.NB_STYLES_PROCHES} équipes dont le réseau de passes ressemble le plus à celui "
        f"de {actuel['club_name']}, dernier club de la saison (nombre de passes, densité, poids des trois joueurs "
        f"principaux, réciprocité) ;\n"
        f"- **coéquipier 2015/2016** : un joueur ayant porté le même maillot cette saison a aussi joué dans ce club la "
        f"même saison. Les deux joueurs n'étaient pas forcément présents en même temps.\n\n"
        f"Ordre : les deux critères, puis un coéquipier, puis {r.NB_STYLES_AFFICHES} clubs au style proche au maximum. "
        f"Les points par match situent le niveau du club : {actuel['club_name']} en a pris "
        f"{nombre(points[actuel['club_sb_id']], 2)}.\n\n"
        f"Les clubs du joueur cette saison sont exclus. Le budget et les besoins des clubs ne sont pas pris en compte.")
    amis = []
    try:
        amis = lire_coequipiers(j["tm_id"])
    except (DriverError, Neo4jError, OSError):
        st.warning("Neo4j ne répond pas : seuls les clubs au style proche sont affichés. "
                   "Pour le démarrer : `docker compose up -d neo4j`.")
    if not styles:
        st.info("Styles de jeu absents : lancer `python -m lot3.analyze`.")
    proximite = r.proximite_style(styles, actuel["club_sb_id"]) if styles else {}
    table = r.clubs_compatibles(proximite, amis, clubs, j["clubs"], liens, points)
    if table.empty:
        st.info("Aucun club ne remplit ces critères.")
    else:
        st.dataframe(table, hide_index=True, width="stretch", height="content", column_config={
            "Points par match": st.column_config.NumberColumn(format="%.2f", help="Saison 2015/2016, en championnat."),
            "Rang de style": st.column_config.NumberColumn(help="1 = le club au style le plus proche.")})


def fiche(df, choix, clubs, styles, liens, points):
    noms = {i: f"{n} — {r.texte_clubs(c)}" for i, n, c in zip(choix["sb_id"], choix["nom"], choix["clubs"])}
    sb_id = st.selectbox("Joueur (selon les filtres, par rang)", list(noms), format_func=noms.get)
    j = df[df["sb_id"] == sb_id].iloc[0]

    st.subheader(j["nom"])
    etiquettes = [f"{j['age_revolu']} ans", j["poste"], r.texte_clubs(j["clubs"]), f"{j['minutes']:.0f} minutes"]
    st.markdown(" · ".join(etiquettes))
    if j["sous_evalue"]:
        st.markdown(":blue-badge[À examiner]" + (
            " :gray-badge[Confirmé sans l'effet équipe]" if j["confirme_sans_equipe"] else ""))

    c1, c2, c3 = st.columns(3)
    c1.metric("Valeur 2016", millions(j["valeur_reelle_eur"]))
    c1.caption(f"Date de cette valeur : {j['date_valeur']:%d/%m/%Y}")
    c2.metric("Valeur estimée (fourchette)", f"{nombre(j['estimee_basse_eur'] / 1e6)} à {millions(j['estimee_haute_eur'])}")
    c2.caption(f"Estimation centrale : {millions(j['valeur_estimee_eur'])}")
    c3.metric("Rang de l'écart", f"{j['rang']} / {len(df)}")
    c3.caption(f"Estimée / réelle : × {nombre(np.exp(j['ecart_log']), 2)}")

    gauche, droite = st.columns(2)
    p, n = r.percentiles(df, j)
    with gauche:
        st.markdown(f"**Statistiques par 90 minutes, face aux {n} joueurs du même poste**")
        st.plotly_chart(graphique_percentiles(p), width="stretch")
    with droite:
        st.markdown("**Valeur marchande jusqu'au 30/06/2016**")
        st.plotly_chart(graphique_valeurs(j["historique"]), width="stretch")
    with st.expander("Voir les chiffres"):
        st.dataframe(p.round(2), hide_index=True, width="stretch")
        st.caption("PageRank et intermédiarité mesurent la place du joueur dans le réseau de passes de son équipe. "
                   "Un percentile décrit un volume de jeu, pas une qualité.")

    compatibles(j, clubs, styles, liens, points)

    with st.expander("Vérification a posteriori (inconnue d'un recruteur en juin 2016)", expanded=False):
        a = j["a_posteriori"]
        c1, c2 = st.columns(2)
        for col, titre, v, d in ((c1, "Été 2016", a["valeur_ete2016_eur"], a["date_ete2016"]),
                                 (c2, "Juin 2018", a["valeur_2018_eur"], a["date_2018"])):
            col.metric(titre, "Inconnue" if v is None else millions(v))
            col.caption("Aucune valeur connue sur la période." if v is None else f"Date de cette valeur : {d:%d/%m/%Y}")
        st.caption("Ces valeurs n'ont servi ni au modèle ni au classement.")


def similaires(df):
    st.subheader("Profils similaires")
    st.markdown("**Le profil décrit un style de jeu, pas un niveau.** Deux joueurs proches font des choses semblables par "
                "90 minutes, par rapport aux joueurs de leur poste. Cela ne dit pas qu'ils se valent. La valeur, l'âge, les "
                "minutes, le championnat et l'équipe ne comptent pas dans la comparaison.")
    noms = df.sort_values("nom").set_index("sb_id")
    sb_id = st.selectbox("Joueur de référence", list(noms.index), index=None, placeholder="Taper un nom",
                         format_func=lambda i: f"{noms.at[i, 'nom']} — {r.texte_clubs(noms.at[i, 'clubs'])}",
                         help="Un joueur absent de la liste est un gardien ou a joué moins de 900 minutes.")
    if sb_id is None:
        st.info("Choisir un joueur pour voir les 10 profils les plus proches à son poste.")
        return
    j = noms.loc[sb_id]
    st.caption(f"{j['nom']} : {j['poste']}, {j['age_revolu']} ans, {millions(j['valeur_reelle_eur'])} au {j['date_valeur']:%d/%m/%Y}. "
               "Par défaut, seuls les joueurs de valeur égale ou inférieure sont proposés. "
               "Les filtres de la barre latérale ne s'appliquent pas ici.")
    c1, c2, c3 = st.columns(3)
    # la clé contient le joueur : la valeur par défaut suit le joueur choisi
    plafond = c1.number_input("Valeur maximale (M€)", 0.0, float(np.ceil(df["valeur_reelle_eur"].max() / 1e6)),
                              j["valeur_reelle_eur"] / 1e6, step=0.5, key=f"plafond_{sb_id}")
    age_max = c2.number_input("Âge maximal", int(df["age_revolu"].min()), int(df["age_revolu"].max()),
                              int(df["age_revolu"].max()), key="age_max_profils")
    championnat = c3.selectbox("Championnat des profils", [None] + sorted({c["competition"] for l in df["clubs"] for c in l}),
                               format_func=lambda c: c or "Tous")
    filtres_profils = {"valeur_max": round(plafond * 1e6), "age_max": age_max, "championnat": championnat}

    v, voisins = profils.vecteurs(df), None
    if service_pret(df, profils.empreinte(df)):
        try:
            voisins = profils.vectorielle(recherche(), df, v, sb_id, **filtres_profils)
        except PyMongoError:
            service_pret.clear()
    if voisins is None:
        st.warning("Service de recherche vectorielle absent ou pas à jour : calcul exact du cosinus, avec les mêmes filtres. "
                   "Pour le démarrer : `docker compose -f docker-compose.search.yml up -d`, puis `python -m lot4.profils`.")
        voisins = profils.exacte(df, v, sb_id, **filtres_profils)
    else:
        st.caption("Recherche : `$vectorSearch` (MongoDB). Les filtres sont appliqués pendant la recherche.")
    if not voisins:
        st.info("Aucun profil ne correspond à ces filtres. Essaie d'augmenter la valeur ou l'âge maximal.")
        return

    d = df.set_index("sb_id").loc[[i for i, _ in voisins]]
    st.dataframe(pd.DataFrame({
        "Joueur": d["nom"], "Score": [s for _, s in voisins], "Âge": d["age_revolu"],
        "Club(s)": r.affichage(d)["Club(s)"].to_numpy(), "Valeur 2016 (M€)": d["valeur_reelle_eur"] / 1e6,
        "Date de la valeur": d["date_valeur"].dt.date}), hide_index=True, width="stretch", height="content", column_config={
        "Score": st.column_config.NumberColumn(format="%.3f", help="(1 + cosinus) / 2 : 1 = même profil, 0,5 = aucun rapport, "
                                                                   "0 = profil opposé. Ce n'est pas un pourcentage."),
        "Valeur 2016 (M€)": st.column_config.NumberColumn(format="%.2f"),
        "Date de la valeur": st.column_config.DateColumn(format="DD/MM/YYYY")})
    st.markdown("**Pourquoi ces profils ?** Les trois mesures les plus proches et les trois plus éloignées. "
                f"Entre parenthèses : {j['nom']} / l'autre joueur, par 90 minutes.")
    detail = [profils.explication(df, v, sb_id, i) for i, _ in voisins]
    st.table(pd.DataFrame({"Joueur": d["nom"].to_numpy(), "Les plus proches": [" · ".join(p) for p, _ in detail],
                           "Les plus éloignées": [" · ".join(e) for _, e in detail]}).set_index("Joueur"))


def bloc_fiabilite(df, f):
    st.subheader("Fiabilité du modèle")
    if f is None:
        st.info("Résultats absents : lancer `python -m lot4.model` puis `python -m lot4.evaluate`.")
        return
    m, b, e = f["modeles"][f["final"]], f["controle"]["B"], f["controle"]["sans_mise_a_jour_ete"]
    c1, c2, c3 = st.columns(3)
    c1.metric("R² (log de la valeur)", nombre(m["r2"], 2))
    c1.caption(f"Âge et poste seuls : {nombre(f['modeles']['M0']['r2'], 2)}")
    c2.metric("MAE (log de la valeur)", nombre(m["mae"], 2))
    c2.caption(f"Soit une erreur d'un facteur {nombre(np.exp(m['mae']))} environ")
    c3.metric("Lien avec l'évolution jusqu'en 2018", nombre(b["spearman"][0], 2))
    c3.caption(f"Spearman, contrôle B : {intervalle(b['spearman'])}, {b['joueurs']} joueurs")
    anciennes = (df["date_valeur"] < "2016-05-01").mean()
    a_examiner = df["sous_evalue"].sum()
    st.markdown(
        f"**Comment lire ces chiffres.** Modèle : {f['final']}, {f['joueurs']} joueurs, mesures hors échantillon. "
        "Le modèle estime bien le niveau des valeurs de 2016, mais ses écarts n'annoncent que faiblement la suite : "
        "0 voudrait dire aucun lien, 1 un lien parfait.\n\n"
        "**Limites**\n"
        f"- **Valeurs anciennes** : {anciennes * 100:.0f} % des valeurs 2016 datent d'avant le 1er mai. Une partie de l'écart vient "
        f"de ce retard. Chez les {e['joueurs']} joueurs dont la valeur n'a pas changé à l'été 2016, le signal n'est plus "
        f"détecté : {intervalle(e['spearman'])}.\n"
        f"- **Dépendance à l'équipe** : le modèle utilise les points par match du club. Sans cette information, "
        f"{df['confirme_sans_equipe'].sum()} des {a_examiner} joueurs à examiner le restent.\n"
        "- **Une seule saison** : ni les saisons passées, ni les blessures, ni le contrat ne sont pris en compte.\n"
        "- **Valeur n'est pas prix** : Transfermarkt publie des estimations, pas des montants de vente. "
        "Les gardiens et les joueurs à moins de 900 minutes sont absents.")


EXEMPLES = ["Combien de passes décisives Eden Hazard a-t-il données en 2016/2017 ?",
            "Quels joueurs argentins ont marqué au moins 10 buts en 2015/2016, et combien ?",
            "Quels joueurs Liverpool a-t-il achetés pour plus de 40 millions d'euros, et à quel prix ?",
            "Quels joueurs ont joué au moins 100 matchs avec Harry Kane ?",
            "Combien de clubs de Serie A y a-t-il dans la base ?"]


@st.cache_resource(ttl=3600, show_spinner="Lecture du schéma et des noms…")
def lire_assistant():
    with graphe().session(default_access_mode="READ") as s:
        return evaluer.ouvrir(s, base())


def demander(question, choix=None):
    """La réponse reste affichée quand la page se recharge."""
    etat = st.session_state
    etat.pop("assistant", None)
    try:
        index, schema = lire_assistant()
        with graphe().session(default_access_mode="READ") as s, st.spinner("Écriture et contrôle de la requête…"):
            etat["assistant"] = moteur.repondre(s, index, schema, question, choix)
    except moteur.ModeleAbsent:
        st.error("L'assistant n'est pas disponible : Ollama ne répond pas ou le modèle est absent. Démarrer Ollama, puis "
                 f"`ollama pull {moteur.modele()}`. Les autres onglets fonctionnent sans lui.")
    except (DriverError, Neo4jError):
        graphe.clear()
        st.error("Neo4j ne répond pas. Pour le démarrer : `docker compose up -d neo4j`.")


def choisir_nom(rep):
    index, _ = lire_assistant()
    with st.form("choix_nom"):
        choix = {a["mention"]: st.selectbox(f"« {a['mention']} » désigne", a["options"],
                                            format_func=lambda i, t=a["type"]: noms.libelle(index, t, i)) for a in rep["ambigus"]}
        if st.form_submit_button("Valider"):
            demander(rep["question"], choix)
            st.rerun()


def reponse(rep):
    st.markdown(f"**{rep['question']}**")
    if rep["statut"] == "choix":
        st.info(rep["message"])
        choisir_nom(rep)
        return
    (st.success if rep["statut"] == "ok" and rep["lignes"] else st.warning)(rep["message"])
    if rep["noms"]:
        st.caption("Noms reconnus : " + " · ".join(rep["noms"]))
    if rep["lignes"]:
        t = pd.DataFrame(rep["lignes"], columns=rep["colonnes"])
        st.dataframe(t, hide_index=True, width="stretch", column_config={
            c: st.column_config.NumberColumn(f"{c} (€)", format="localized") for c in t if moteur.est_montant(c)})
    if rep["cypher"]:
        st.markdown("**Requête exécutée**" if rep["statut"] == "ok" else "**Requête non exécutée**")
        st.code(rep["cypher"], language="cypher", wrap_lines=True)
        if rep["parametres"]:
            st.caption("Paramètres : " + " · ".join(f"${k} = {v}" for k, v in rep["parametres"].items() if f"${k}" in rep["cypher"]))
        st.warning("Vérifiez la requête : l'assistant peut se tromper.")
        if "Transfer" in rep["cypher"]:
            st.caption("Transferts : la source ne contient que les joueurs encore actifs en 2023 ou après. Totaux et classements "
                       "sont donc des minimums.")


def assistant():
    st.caption("Pose une question en français. Un modèle local écrit une requête Neo4j ; elle est contrôlée, puis exécutée en lecture seule.")
    f = evaluer.lire_final()
    if f:
        t, x = f["taux"], f["par_repetition"]
        st.markdown(f"**Fiabilité mesurée** : {f['reussies']} questions réussies sur {f['questions']}, soit {t[0] * 100:.0f} % "
                    f"(intervalle à 95 % : {t[1] * 100:.0f} à {t[2] * 100:.0f} %), chacune posée {len(x)} fois.")
    else:
        st.markdown("**Fiabilité** : pas encore mesurée.")
    with st.form("question_assistant"):
        question = st.text_input("Question", max_chars=300, placeholder="Ex. : Quand est né Harry Kane ?")
        if st.form_submit_button("Demander") and question.strip():
            demander(question.strip())
    st.caption("Exemples")
    for i, (c, q) in enumerate(zip(st.columns(len(EXEMPLES)), EXEMPLES)):
        if c.button(q, key=f"exemple{i}", width="stretch"):
            demander(q)
    if rep := st.session_state.get("assistant"):
        reponse(rep)
    st.markdown(
        "**Ce que contient la base**\n"
        "- **Championnats** : Premier League, La Liga, Serie A et Ligue 1. Un club est rattaché à un championnat dans la base, "
        "même s'il n'y a pas joué chaque saison.\n"
        "- **Période** : matchs et transferts de janvier 2015 à décembre 2018. Les saisons 2014/2015 et 2018/2019 sont donc "
        "incomplètes. Passes entre joueurs : 2015/2016 seulement.\n"
        "- **Coéquipiers** : au moins 3 matchs joués ensemble dans le même club, sur toute la période.\n"
        "- **Transferts** : la source ne contient que les joueurs encore actifs en 2023 ou après (par exemple, Higuaín est absent). "
        "Totaux et classements sont des minimums. Un montant de 0 veut dire gratuit ou prêt.\n"
        "- **Absents** : salaires, contrats, blessures, cartons, entraîneurs, tailles.")


def main():
    st.title("🎯 Recrutement — joueurs à examiner")
    st.caption("Lot 4 · MongoDB (`player_value`, `team_style`) et Neo4j (`PLAYED_FOR`) · Situation au 30 juin 2016")
    try:
        df, clubs, styles, liens, points = lire_donnees()
    except PyMongoError:
        st.error("MongoDB ne répond pas. Pour le démarrer : `docker compose up -d mongodb`, puis recharger la page.")
        return
    if df.empty:
        st.warning("Le classement est absent ou ancien. Lancer d'abord : `python -m lot4.model`")
        return

    f = r.fiabilite()
    signal = f" (corrélation de {nombre(f['controle']['B']['spearman'][0], 2)} avec l'évolution jusqu'en 2018)" if f else ""
    st.info(f"**Une liste à examiner, pas une liste d'achats.** L'écart entre valeur estimée et valeur réelle est un signal "
            f"faible{signal}. Certaines valeurs 2016 datent de plusieurs mois : leur date est affichée.")

    choix = filtres(df)
    onglets = st.tabs(["Classement", "Fiche joueur", "Profils similaires", "Assistant", "Fiabilité"])
    with onglets[2]:
        similaires(df)
    with onglets[3]:
        assistant()
    with onglets[4]:
        bloc_fiabilite(df, f)
    if choix.empty:
        for o in onglets[:2]:
            o.info("Aucun joueur ne correspond à ces filtres. Essaie d'élargir l'âge ou la valeur maximale.")
    else:
        with onglets[0]:
            classement(choix, len(df))
        with onglets[1]:
            fiche(df, choix, clubs, styles, liens, points)


main()
st.markdown("---")
st.caption(SOURCES)
