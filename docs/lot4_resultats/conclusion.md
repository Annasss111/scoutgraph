# Conclusion du modèle de valeur

Chiffres issus de `modeles.md` et `controle_2018.md`.

1. Le modèle explique environ 76 % des différences de valeur (en log) en 2016, contre 23 % avec l'âge et le poste seuls.
2. Il s'appuie surtout sur les résultats de l'équipe, l'âge et le championnat.
3. **Scores de graphe** : aucun gain détecté dans M3. Avec PageRank et intermédiarité, la MAE du boosting varie de
   +0,0023 [-0,0005 ; +0,0051] et celle de Ridge de +0,0002 [-0,0014 ; +0,0019]. Le petit gain vu en Ridge entre M1 et
   M2 n'est plus détecté quand la force de l'équipe est connue. Cette comparaison est exploratoire : elle a été ajoutée
   après le choix du modèle final, qui reste M3 boosting avec ces scores.
4. Les écarts annoncent un peu l'évolution jusqu'en 2018, mieux que la référence âge et poste, mais le lien est faible :
   Spearman 0,119 [0,061 ; 0,177] dans le contrôle principal.
5. Chez les 547 joueurs dont la valeur n'a pas changé à l'été 2016, ce signal **n'est plus détecté** :
   0,047 [-0,036 ; 0,129]. Cela ne prouve pas une absence de signal, car l'intervalle contient aussi des valeurs
   positives, et ce groupe est choisi d'après l'été 2016.
6. C'est un outil pour établir une première liste de joueurs à examiner, pas une preuve qu'un joueur est une bonne affaire.
