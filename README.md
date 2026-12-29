# ScoutGraph

Aide au recrutement de joueurs de football, avec MongoDB et Neo4j. Projet noté du module Advanced BI, ENSI.

L'application réunit deux sources sur les quatre grands championnats (Premier League, La Liga, Serie A, Ligue 1) : les événements de
match de la saison 2015/2016 et les transferts, valeurs et apparitions de 2015 à 2018. Elle sert à classer les joueurs, suivre les
transferts, étudier le jeu de passes et repérer des joueurs à examiner.

| Page | Contenu | Lot |
|---|---|---|
| Performance | classement par poste et championnat, par 90 minutes | 1 |
| Transferts | flux entre clubs, chemins joueur-club, valeurs marchandes | 2 |
| Style de jeu | réseau de passes, joueurs centraux, simulation d'absence | 3 |
| Recrutement | valeur estimée, profils similaires, clubs compatibles, assistant en français | 4 |

## Architecture

```
StatsBomb (JSON) ──► MongoDB ──► pass_edges ──► Neo4j ──► scores GDS ──┐
                       ▲  ▲                      ▲                     │
Transfermarkt (CSV) ───┘  └── player_season ◄────┼─────────────────────┘
                              tm_transfers ──────┘

Streamlit lit MongoDB et Neo4j. Lot 4 : service de recherche vectorielle séparé, et modèle de langage local (Ollama).
```

| Service | Image | Port | Rôle |
|---|---|---|---|
| `mongodb` | `mongo:8.2` | 27017 | données et agrégations, replica set `rs0` |
| `neo4j` | `neo4j:5-community` + GDS | 7474, 7687 | transferts, coéquipiers, réseau de passes |
| `app` | `Dockerfile` | 8501 | Streamlit |
| `etl` | `Dockerfile` | - | chargement StatsBomb, puis arrêt |
| `search` | `mongodb-atlas-local` | 27018 | `$vectorSearch` ; fichier `docker-compose.search.yml` |

Les champs des collections sont décrits dans [docs/data_contracts.md](docs/data_contracts.md).

## Sources et licences

| Source | Usage | Conditions |
|---|---|---|
| [StatsBomb Open Data](https://github.com/hudl/open-data) (Hudl) | matchs, compositions, événements 2015/2016 | citer StatsBomb et afficher son logo ([kit média](https://statsbomb.com/media-pack/)) pour toute publication ; texte complet dans le `LICENSE.pdf` du dépôt |
| [transfermarkt-datasets](https://github.com/dcaribou/transfermarkt-datasets) | joueurs, clubs, valeurs, transferts, apparitions | dépôt sous CC0 1.0 ; les données viennent de Transfermarkt |
| Qwen2.5-Coder 7B Instruct | assistant | Apache 2.0 |

Aucune donnée n'est dans ce dépôt. Les transferts de la source sont incomplets : voir [docs/lot4.md](docs/lot4.md).

## Prérequis

- Docker avec Compose v2, Git, Python 3.12.
- 16 Go de mémoire conseillés, 25 Go de disque libre.
- [Ollama](https://ollama.com) et environ 6 Go de mémoire graphique, seulement pour l'assistant.

Le projet a été testé sous Windows 11 avec PowerShell. Les commandes Linux sont équivalentes mais n'ont pas été testées.

## Installation

Toutes les commandes se lancent depuis la racine du dépôt.

### 1. Récupérer le code

```powershell
git clone https://github.com/Annasss111/scoutgraph.git
cd scoutgraph
```

### 2. Créer le fichier `.env`

Il n'est jamais envoyé dans Git. Utiliser `127.0.0.1`, pas `localhost` (voir les pannes).

PowerShell :
```powershell
@'
MONGO_URI=mongodb://127.0.0.1:27017/?directConnection=true
MONGO_DB=scoutgraph
NEO4J_URI=bolt://127.0.0.1:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=scoutgraph123
SEARCH_URI=mongodb://127.0.0.1:27018/?directConnection=true
OLLAMA_URL=http://127.0.0.1:11434
OLLAMA_MODEL=qwen2.5-coder:7b-instruct-q4_K_M
'@ | Set-Content -Encoding ascii .env
```

Linux :
```bash
cat > .env <<'FIN'
MONGO_URI=mongodb://127.0.0.1:27017/?directConnection=true
MONGO_DB=scoutgraph
NEO4J_URI=bolt://127.0.0.1:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=scoutgraph123
SEARCH_URI=mongodb://127.0.0.1:27018/?directConnection=true
OLLAMA_URL=http://127.0.0.1:11434
OLLAMA_MODEL=qwen2.5-coder:7b-instruct-q4_K_M
FIN
```

### 3. Installer Python

PowerShell :
```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
$env:PYTHONUTF8 = "1"
```

Linux :
```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Garder ce terminal pour la suite. Dans un nouveau terminal, réactiver l'environnement (deuxième ligne) et, sous Windows, redonner
`PYTHONUTF8`.

### 4. Démarrer les bases et l'application

```powershell
docker compose up -d --build mongodb neo4j app
```

Ne pas lancer `docker compose up -d` sans nom de service : cela démarre aussi `etl`, qui charge la Liga seule.

Neo4j télécharge GDS au premier démarrage. Attendre que cette commande affiche une version :
```powershell
docker compose exec neo4j cypher-shell -u neo4j -p scoutgraph123 "RETURN gds.version()"
```

### 5. Télécharger les données Transfermarkt (241 Mo)

PowerShell :
```powershell
New-Item -ItemType Directory -Force data
curl.exe -L -o data/tm.zip https://pub-e682421888d945d684bcae8890b0ec20.r2.dev/data/transfermarkt-datasets.zip
```

Linux :
```bash
mkdir -p data
curl -L -o data/tm.zip https://pub-e682421888d945d684bcae8890b0ec20.r2.dev/data/transfermarkt-datasets.zip
```

Puis, dans les deux cas :
```powershell
python -c "import gzip,shutil,zipfile; z=zipfile.ZipFile('data/tm.zip'); [shutil.copyfileobj(gzip.open(z.open(n+'.csv.gz')), open('data/'+n+'.csv','wb')) for n in 'clubs players player_valuations transfers games appearances'.split()]"
```

L'archive est mise à jour par son auteur : une autre version donne d'autres chiffres. Les empreintes de la version utilisée sont dans
[docs/lot4.md](docs/lot4.md).

## Ordre de chargement

L'ordre compte. Chaque commande peut être relancée sans créer de doublon.

**Lot 1 : StatsBomb, quatre championnats (1 517 matchs, téléchargement compris)**
```powershell
docker compose run --rm -e SB_LEAGUE= etl python scripts/run_lot1_pipeline.py --force
```

**Lot 2 : Transfermarkt, rapprochement des joueurs, graphe des transferts**
```powershell
python scripts/load_transfermarkt.py
python scripts/compute_value_evolution.py
python scripts/match_clubs_games.py --matchs-coll matches
python scripts/build_player_map.py
python -m lot4.corrections
python scripts/load_neo4j_transfers.py
python scripts/link_neo4j_sb_ids.py
```

**Lot 3 : réseaux de passes et styles**
```powershell
python -m lot3.load_passes
python -m lot3.analyze
```

**Lot 4 : valeurs, contrôle, profils similaires**
```powershell
python -m lot4.model
python -m lot4.evaluate
docker compose -f docker-compose.search.yml up -d
python -m lot4.profils
```

**Assistant (facultatif, 4,7 Go)**
```powershell
ollama pull qwen2.5-coder:7b-instruct-q4_K_M
```

### Essai rapide avec 10 matchs

Pour vérifier l'installation sans tout charger, remplacer la commande du lot 1 par :
```powershell
docker compose run --rm -e SB_LEAGUE= -e SB_LIMIT=10 etl python scripts/run_lot1_pipeline.py --force
```
Puis suivre les lots 2 et 3 **sans** `python -m lot4.corrections`. Le lot 4 demande la saison entière : il étudie les joueurs à
900 minutes ou plus.

## Lancement

Ouvrir <http://localhost:8501>. Neo4j Browser : <http://localhost:7474>.

```powershell
docker compose stop                          # arrêter sans rien perdre
docker compose up -d mongodb neo4j app       # redémarrer
docker compose restart app                   # après une modification de lot3/ ou lot4/
```

`docker compose down -v` efface les bases : il faut ensuite tout recharger.

**Ne pas utiliser `docker-compose.lot3.yml` sur une machine où le projet est chargé.** Il partage les volumes de `docker-compose.yml` :
`down -v` avec ce fichier efface aussi la base principale.

**Synchronisation MongoDB vers Neo4j (change stream)**, dans un second terminal :
```powershell
python -m lot3.sync
```
Chaque ligne ajoutée ou modifiée dans `player_season` est copiée dans Neo4j (relation `SEASON_STATS`). L'existant et les suppressions
ne sont pas copiés. Mesure : [change_stream.txt](docs/preuves/change_stream.txt).

## Tests

```powershell
python -m pytest -q
python scripts/test_entity_resolution.py
python scripts/verifier_player_map.py
```

La dernière commande compare les liens entre joueurs aux matchs joués ([résultat](docs/preuves/verification_player_map.md)). Elle demande
`data/audit_player_map_200.csv`, créé par `python scripts/audit_player_map.py export`.

Les tests des pages demandent les bases chargées en entier.

## Pannes fréquentes

| Symptôme | Cause | Solution |
|---|---|---|
| Une vingtaine de secondes d'attente à chaque connexion à Neo4j | Windows essaie `localhost` en IPv6 d'abord | `127.0.0.1` dans `.env` |
| Port 27017 déjà utilisé, ou base vide alors que tout est chargé | un MongoDB installé sur la machine écoute déjà | `netstat -ano \| findstr :27017` (Linux : `ss -ltnp \| grep 27017`), arrêter ce MongoDB ou changer le port |
| Neo4j ou MongoDB s'arrête, machine très lente | mémoire insuffisante | créer `docker-compose.override.yml`, ci-dessous |
| « Lancer d'abord : python -m lot3.analyze » sur la page Style de jeu | étape du lot 3 oubliée | suivre l'ordre de chargement |
| Le port 27018 ou le service `search` ne répond pas | service arrêté | `docker compose -f docker-compose.search.yml up -d` ; la page fait le calcul exact en attendant |
| « Ollama ne répond pas » | Ollama arrêté ou modèle absent | démarrer Ollama, puis `ollama pull` ; les autres onglets fonctionnent |
| Linux : Ollama répond au terminal, mais pas à l'application | Ollama n'écoute que sur 127.0.0.1 | le lancer avec `OLLAMA_HOST=0.0.0.0`, derrière un pare-feu |
| Les pages gardent l'ancien code | modules gardés en mémoire | `docker compose restart app` |

Limiter la mémoire (`docker-compose.override.yml`, à ne pas envoyer dans Git) :
```yaml
services:
  mongodb:
    command: ["mongod", "--replSet", "rs0", "--bind_ip_all", "--wiredTigerCacheSizeGB", "3"]
  neo4j:
    mem_limit: 4g
    environment:
      NEO4J_server_memory_heap_initial__size: 1G
      NEO4J_server_memory_heap_max__size: 2G
      NEO4J_server_memory_pagecache_size: 1G
```

## Auteurs

| Lot | Sujet | Auteur | Documentation |
|---|---|---|---|
| 1 | Données et performance | Salma Sghaier | [explication_lot1_salma.md](docs/explication_lot1_salma.md) |
| 2 | Rapprochement et transferts | Ghaith Sayari | [data_contracts.md](docs/data_contracts.md) |
| 3 | Réseaux de passes | Sahar Elloumi | [lot3.md](docs/lot3.md) |
| 4 | Valeur et recrutement | Mohamed Anas Daoud | [lot4.md](docs/lot4.md) |

Qui a fait quoi :

- **Salma Sghaier** : chargement StatsBomb, validation et index, `player_season`, `pass_edges`, page Performance.
- **Ghaith Sayari** : chargement Transfermarkt, rapprochement des clubs, matchs et joueurs, graphe des transferts, page Transferts.
- **Sahar Elloumi** : réseaux de passes, scores GDS, simulation d'absence, styles, change stream, page Style de jeu.
- **Mohamed Anas Daoud** : lot 4 complet. Et en complément des autres lots : corrections de liens et d'affichage, mesures des index et du change stream,
  [sharding](docs/sharding.md), [trois cas de réseaux de passes](docs/lot3_cas.md), vérification automatique de `player_map`, documentation générale.

État de chaque exigence : [docs/conformite.md](docs/conformite.md).
