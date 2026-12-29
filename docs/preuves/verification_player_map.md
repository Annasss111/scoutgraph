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
