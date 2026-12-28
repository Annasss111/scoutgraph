# Lot 3 : réseaux de passes

## Lancer avec les données d'essai
    pip install -r requirements.txt
    docker compose -f docker-compose.lot3.yml up -d
    export MONGO_DB=scoutgraph_sample
    python -m lot3.seed_sample
    python -m lot3.load_passes
    python -m lot3.analyze
    python -m lot3.sync            # dans un 2e terminal
    streamlit run app/pages/style_de_jeu.py

## Contrat attendu du Lot 1
- `pass_edges` : `from_sb_id, to_sb_id, club_sb_id, competition_id, season, passes`
  (une ligne par couple, équipe et saison)
- `player_season` : `sb_id, club_sb_id, season` ; `player_name` pour l'affichage

## Passage aux vraies données
Vider le volume Neo4j (`docker compose -f docker-compose.lot3.yml down -v`, qui vide
aussi MongoDB), charger le Lot 1 puis le Lot 2, puis `load_passes` et `analyze`.
