# Modèles de valeur

1255 joueurs. Écart-type entre les 5 répétitions.

| Modèle | MAE (log) | écart-type | R² (log) | écart-type | MAE - MAE du meilleur [IC 95 %] |
|---|---|---|---|---|---|
| M0 | 0.842 | 0.000 | 0.229 | 0.001 | +0.389 [+0.355 ; +0.420] |
| M1 Ridge | 0.543 | 0.002 | 0.658 | 0.002 | +0.089 [+0.070 ; +0.110] |
| M2 Ridge | 0.530 | 0.002 | 0.673 | 0.003 | +0.076 [+0.057 ; +0.096] |
| M3 Ridge | 0.471 | 0.001 | 0.740 | 0.001 | +0.017 [+0.005 ; +0.030] |
| M1 boosting | 0.550 | 0.002 | 0.648 | 0.003 | +0.096 [+0.079 ; +0.115] |
| M2 boosting | 0.551 | 0.002 | 0.647 | 0.004 | +0.097 [+0.080 ; +0.116] |
| M3 boosting | 0.454 | 0.002 | 0.759 | 0.002 | meilleur |

Meilleur : **M3 boosting**. Modèle final (le plus simple des équivalents) : **M3 boosting**.

## Apport de chaque bloc (négatif = mieux)

| Comparaison | Variation de MAE [IC 95 %] |
|---|---|
| M1 Ridge face à M0 | -0.2995 [-0.3300 ; -0.2658] |
| M1 boosting face à M0 | -0.2923 [-0.3224 ; -0.2598] |
| M2 Ridge face à M1 Ridge | -0.0131 [-0.0211 ; -0.0049] |
| M2 boosting face à M1 boosting | +0.0010 [-0.0024 ; +0.0046] |
| M3 Ridge face à M2 Ridge | -0.0587 [-0.0732 ; -0.0449] |
| M3 boosting face à M2 boosting | -0.0973 [-0.1156 ; -0.0801] |

## M3 sans scores de graphe (exploratoire, ajouté le 29/12/2026)

Négatif = les scores de graphe aident.

| Modèle | MAE sans graphe | R² sans graphe | MAE avec graphe moins sans graphe [IC 95 %] |
|---|---|---|---|
| M3 Ridge | 0.471 | 0.740 | +0.0002 [-0.0014 ; +0.0019] |
| M3 boosting | 0.452 | 0.762 | +0.0023 [-0.0005 ; +0.0051] |

## Importance des variables (M3 boosting)

Hausse de la MAE hors échantillon quand la variable est mélangée.

| Variable | Hausse de MAE | écart-type entre groupes |
|---|---|---|
| points_par_match | 0.3053 | 0.0361 |
| âge | 0.2062 | 0.0266 |
| championnat | 0.1529 | 0.0217 |
| minutes | 0.0385 | 0.0114 |
| xg_hp_p90 | 0.0205 | 0.0079 |
| precision_passes | 0.0133 | 0.0062 |
| pagerank_rel | 0.0082 | 0.0058 |
| passes_completed_p90 | 0.0073 | 0.0055 |
| shots_p90 | 0.0068 | 0.0041 |
| dribbles_completed_p90 | 0.0065 | 0.0032 |
| assists_p90 | 0.0065 | 0.0029 |
| tackles_won_p90 | 0.0062 | 0.0047 |
| buts_hp_p90 | 0.0056 | 0.0053 |
| key_passes_p90 | 0.0055 | 0.0048 |
| poste | 0.0036 | 0.0030 |
| interceptions_p90 | -0.0001 | 0.0021 |
| betweenness_rel | -0.0002 | 0.0007 |
