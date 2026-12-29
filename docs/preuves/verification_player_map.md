# Vérification automatique de `player_map`

Le contrôle prévu au départ (200 joueurs contrôlés manuellement) n'a pas été suivi. Il est remplacé par la vérification automatique décrite ici.

## 1. Règles, fixées avant le calcul

**Idée.** Deux fiches désignent le même joueur si elles ont joué les mêmes matchs, le même nombre de minutes.

**Lignes vérifiées.** Toutes les lignes joueur-club de `player_season` ayant joué. Les lignes à 0 minute sont exclues : sans participation, il n'y a rien à comparer.

**Candidats.** Tous les joueurs Transfermarkt apparus pour le même club dans les matchs déjà reliés (`match_map`, `tm_appearances`).

**Informations interdites pour choisir le candidat.** Nom, surnom, nationalité et `player_map`. `player_map` est lu seulement après le calcul de tous les scores.

**Score**, entre 0 et 1 : moyenne de deux parts communes.

- Matchs : matchs joués des deux côtés, divisés par matchs joués d'au moins un côté.
- Minutes : somme par match de la plus petite durée, divisée par la somme de la plus grande. Les durées sont limitées à 90 minutes, car StatsBomb
  compte le temps additionnel et Transfermarkt non.

**Décision.** Le meilleur candidat est retenu si son score atteint **0,80** et dépasse le deuxième d'au moins **0,10**.

| Issue | Condition |
|---|---|
| Confirmé | candidat retenu, identique au lien de `player_map` |
| Contredit | candidat retenu, différent du lien |
| Lien manquant | candidat retenu, alors que `player_map` n'a pas de lien |
| Ambigu | score suffisant, mais deuxième candidat trop proche |
| Impossible à vérifier | aucun candidat n'atteint 0,80, par exemple un joueur absent de la source |

**Mesures**, avec intervalle de Wilson à 95 %, sur les cas décidables :

- précision = confirmés / (confirmés + contredits) ;
- rappel = confirmés / (confirmés + contredits + liens manquants) ;
- part de cas ambigus ou impossibles sur toutes les lignes.

Elles sont données au total, à 900 minutes ou plus, et sur l'échantillon de 200 (graine 42). Les résultats avec d'autres réglages (0,70 et 0,90 ; 0,05 et 0,20) sont
donnés pour information. Ils ne changent pas la décision.

**Cas douteux à lister** : ambigus ou impossibles dont le lien a un score sous 0,50, ou au moins 0,10 sous le meilleur candidat.

**Arrêt** : un cas contredit à 900 minutes ou plus arrête le travail, car il toucherait le modèle de valeur. Aucune correction n'est appliquée automatiquement.

**Indépendance incomplète.** `build_player_map.py` utilise un peu les minutes totales : un petit bonus dans la comparaison approchée, et un départage entre homonymes.
Les deux corrections du lot 4 (Jonny Otto, Juankar) ont aussi été choisies avec les matchs joués. Pour ces lignes, la vérification n'est pas une preuve séparée.

## 2. Résultats

Commande : `python scripts/verifier_player_map.py`. Sortie complète : [verification_player_map.txt](verification_player_map.txt).

2 681 lignes joueur-club, dont 402 à 0 minute exclues : 2 279 lignes vérifiées.

| | Toutes | 900 minutes ou plus | Échantillon de 200 |
|---|---|---|---|
| Lignes ayant joué | 2 279 | 1 347 | 174 |
| Confirmé | 2 170 | 1 268 | 166 |
| Contredit | **0** | **0** | **0** |
| Lien manquant | 9 | 0 | 0 |
| Ambigu | 84 | 78 | 7 |
| Impossible à vérifier | 16 | 1 | 1 |
| Précision, cas décidables | 100 % [99,82 ; 100] | 100 % [99,70 ; 100] | 100 % [97,74 ; 100] |
| Rappel, cas décidables | 99,59 % [99,22 ; 99,78] | 100 % [99,70 ; 100] | 100 % [97,74 ; 100] |
| Ambigus ou impossibles | 4,39 % [3,62 ; 5,31] | 5,86 % [4,73 ; 7,25] | 4,60 % [2,35 ; 8,81] |

- **Ces 100 % ne concernent que les cas décidables.** 100 lignes sur 2 279 restent sans réponse.
- **Ambigus** : surtout des titulaires réguliers, dont les matchs se ressemblent. Le lien de `player_map` est le meilleur candidat dans 80 cas sur 84, et à moins de
  0,10 du meilleur dans les 4 autres.
- **Autres réglages** : aucun cas contredit non plus.
- **Contrôle ajouté après le premier calcul** : chaque lien a été remplacé par un autre joueur du même club. Les 2 170 liens faux des cas décidables ont tous été
  contredits. La méthode sait donc voir une erreur.

## 3. Joueurs ayant joué sans lien

La preuve est nette pour les neuf. Ces candidats sont **proposés, pas appliqués**. Aucun n'atteint 900 minutes dans ce club.

| Joueur StatsBomb | Club | Minutes | Candidat Transfermarkt | Score |
|---|---|---|---|---|
| Rafael Márquez Álvarez | Hellas Verona | 807 | Rafa Márquez (2904) | 0,99 |
| Samuel García Sánchez | Villarreal | 806 | Samu García (208890) | 1,00 |
| Timothy Michael Krul | Newcastle United | 754 | Tim Krul (33027) | 1,00 |
| Alexandre Dimitri Song-Billong | West Ham United | 686 | Alex Song (27394) | 1,00 |
| Bradley Shaun Smith | Liverpool | 312 | Brad Smith (175745) | 0,98 |
| Guangtai Jiang | Everton | 312 | Tyias Browning (156934) | 1,00 |
| Samuel Mark Byram | West Ham United | 303 | Sam Byram (236953) | 1,00 |
| Assane Demoya Gnoukouri | Inter Milan | 60 | Alassane Traoré (336704) | 1,00 |
| Javier Hernández Balcázar | Manchester United | 27 | Chicharito (50935) | 1,00 |

## 4. Cas douteux

Deux lignes : le joueur relié n'a aucune apparition pour ce club dans les matchs reliés. Le lien repose donc seulement sur le nom ou le surnom.

| Joueur | Club | Minutes | Lien | Conséquence |
|---|---|---|---|---|
| Markel Susaeta | Athletic Club | 1 958 | 54245 | Au-dessus de 900 minutes : à garder en tête pour le modèle de valeur |
| Rushian Hepburn-Murphy | Aston Villa | 6 | 314237 | Aucune |

## 5. Limites

- Aucune personne n'a contrôlé les lignes une par une. C'est un accord entre deux sources, pas une vérité indépendante.
- L'indépendance n'est pas complète : voir la fin de la partie 1.
- Les lignes à 0 minute, dont 128 des 137 lignes sans lien, ne sont pas vérifiées. Le rappel ne parle que des joueurs ayant joué.
- L'échantillon de 200 contient 26 lignes à 0 minute : 174 sont vérifiées.
