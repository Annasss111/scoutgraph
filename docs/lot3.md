# Lot 3 : réseaux de passes

Responsable : Sahar Elloumi. Page Style de jeu (EF4, EF5) et synchronisation MongoDB vers Neo4j (ET5).

## Lancer

Installation et démarrage : [README](../README.md). Les lots 1 et 2 doivent être chargés, avec `link_neo4j_sb_ids.py` avant `load_passes`.

    python -m lot3.load_passes     # pass_edges -> relations PASSED_TO
    python -m lot3.analyze         # scores des joueurs et styles des équipes
    streamlit run app/Home.py      # page Style de jeu

Mêmes commandes sous PowerShell et Linux.

## Champs lus

- `pass_edges` : `from_sb_id`, `to_sb_id`, `club_sb_id`, `competition_id`, `season`, `passes_count`
- `player_season` : `sb_id`, `club_sb_id`, `season` ; `player_nickname`, sinon `sb_name`, pour l'affichage

## Résultats écrits

- `player_season` : `pagerank`, `betweenness`, `community`
- `team_style` : 80 équipes, `passes`, `density`, `top3_share`, `reciprocity`, `style` (4 groupes de 27, 22, 19 et 12 équipes)

## Synchronisation

    python -m lot3.sync            # dans un 2e terminal, Ctrl+C pour arrêter

Chaque ligne ajoutée ou modifiée dans `player_season` est copiée dans la relation `SEASON_STATS` entre `Player` et `Team`.
Mesure : [change_stream.txt](preuves/change_stream.txt), délai médian de 20 ms, reprise après un arrêt.

Limites : les lignes déjà présentes au premier lancement et les suppressions ne sont pas copiées. Aucune page ne lit `SEASON_STATS`.

## Données d'essai

`lot3.seed_sample` et `docker-compose.lot3.yml` ne servent que sur une machine sans données du projet.

**Ne jamais lancer `docker compose -f docker-compose.lot3.yml down -v` sur une machine où le projet est chargé** : ce fichier partage les
volumes de `docker-compose.yml`, la base principale serait effacée. Ne pas lancer non plus `seed_sample` puis `load_passes` avec le Neo4j principal :
les passes d'essai s'y ajouteraient.

## Limite de la simulation d'absence

Les passes du joueur retiré disparaissent ; elles ne sont pas redistribuées à ses coéquipiers.
