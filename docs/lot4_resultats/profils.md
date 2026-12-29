# Profils similaires : évaluation

1255 profils, 12 mesures. Règles : `lot4/PROTOCOLE.md`.

## Exactitude de $vectorSearch

| Cas | Joueurs | Sans candidat | Vrais voisins retrouvés | Listes parfaites |
|---|---|---|---|---|
| sans filtre | 1255 | 0 | 100.00 % | 100.00 % |
| moins cher | 1148 | 107 | 100.00 % | 100.00 % |
| moins cher, même championnat | 1018 | 237 | 100.00 % | 100.00 % |

Plus grand écart de score avec (1 + cosinus) / 2 : 1.2e-07.

## Temps par requête (ms)

| Cas | Méthode | Médiane | 95e percentile |
|---|---|---|---|
| sans filtre | exact numpy | 0.52 | 0.86 |
| sans filtre | $vectorSearch approché | 3.05 | 4.21 |
| sans filtre | $vectorSearch exact | 2.98 | 3.98 |
| moins cher | exact numpy | 0.74 | 1.21 |
| moins cher | $vectorSearch approché | 3.10 | 4.49 |
| moins cher | $vectorSearch exact | 2.90 | 3.99 |

## Stabilité entre les deux moitiés de saison

| Mesure | Joueurs | Part retrouvée [IC 95 %] | Hasard | Rapport au hasard [IC 95 %] |
|---|---|---|---|---|
| **10 premiers (principale)** | 1175 | 38.0 % [35.2 % ; 40.9 %] | 5.1 % | × 7.5 [6.9 ; 8.0] |
| Premier rang | 1175 | 9.5 % [7.8 % ; 11.1 %] | 0.5 % | × 18.7 [15.3 ; 22.0] |
| 10 premiers, sans scores de graphe | 1175 | 34.6 % [32.0 % ; 37.3 %] | 5.1 % | × 6.8 [6.3 ; 7.3] |
| 10 premiers, Ailier | 196 | 46.9 % [39.8 % ; 53.6 %] | 5.1 % | × 9.2 [7.8 ; 10.5] |
| 10 premiers, Attaquant | 153 | 44.4 % [36.6 % ; 52.9 %] | 6.5 % | × 6.8 [5.6 ; 8.1] |
| 10 premiers, Défenseur central | 249 | 20.1 % [15.3 % ; 24.9 %] | 4.0 % | × 5.0 [3.8 ; 6.2] |
| 10 premiers, Latéral | 246 | 37.0 % [30.9 % ; 43.1 %] | 4.1 % | × 9.1 [7.6 ; 10.6] |
| 10 premiers, Milieu défensif ou central | 276 | 38.4 % [32.6 % ; 44.2 %] | 3.6 % | × 10.6 [9.0 ; 12.2] |
| 10 premiers, Milieu offensif | 55 | 72.7 % [60.0 % ; 83.6 %] | 18.2 % | × 4.0 [3.3 ; 4.6] |

Exploratoire (ajouté après lecture) : même mesure pour les **coéquipiers** du même poste, au lieu du joueur lui-même.
Un rapport supérieur à 1 montre la part de ressemblance due à l'équipe.

| Mesure | Joueurs | Part retrouvée [IC 95 %] | Hasard | Rapport au hasard [IC 95 %] |
|---|---|---|---|---|
| Coéquipiers dans les 10 premiers | 1120 | 7.5 % [6.5 % ; 8.6 %] | 4.8 % | × 1.6 [1.3 ; 1.8] |

Exploratoire (ajouté avant la phase 5) : apport des scores de graphe, sur les mêmes joueurs : **+3.4 points [+1.6 ; +5.4]** ; 80 joueurs retrouvés en plus, 40 en moins.
Ces scores sont calculés dans le réseau de l'équipe : ils peuvent aussi porter une signature de l'équipe.

Rang médian : 19. Contrôle du recalcul sur la saison entière, plus grand écart avec `player_value` : 3.9e-04.

## Cinq exemples (sans filtre)

Entre parenthèses : valeur du joueur choisi / valeur du voisin.

### Mesut Özil (Milieu offensif, Arsenal, 50 M€)

Mesures les plus marquées, en écarts-types du poste : Passes décisives +3.4, Passes clés +3.3, Passes réussies +2.5, Intermédiarité +2.4.

| # | Joueur | Club(s) | Score | Valeur 2016 (M€) | Les plus proches | Les plus éloignées |
|---|---|---|---|---|---|---|
| 1 | David Silva | Manchester City | 0.879 | 33 | Tirs (1,41 / 1,42), Dribbles réussis (1,55 / 1,52), Passes réussies (58,94 / 60,12) | Intermédiarité (9,72 / 1,45), PageRank (2,92 / 1,74), Passes clés (3,54 / 2,45) |
| 2 | Ryad Boudebouz | Montpellier | 0.866 | 3.5 | Tirs (1,41 / 1,45), Interceptions (0,55 / 0,51), Intermédiarité (9,72 / 8,53) | Passes décisives (0,55 / 0,30), Précision des passes (82 / 71), Passes réussies (58,94 / 43,12) |
| 3 | Wes Hoolahan | Norwich City | 0.853 | 2 | Tacles réussis (0,69 / 0,66), Dribbles réussis (1,55 / 1,46), Interceptions (0,55 / 0,66) | Passes clés (3,54 / 1,68), Intermédiarité (9,72 / 3,07), Passes décisives (0,55 / 0,31) |
| 4 | Borja Valero | Fiorentina | 0.843 | 14 | Interceptions (0,55 / 0,53), Dribbles réussis (1,55 / 1,49), Passes réussies (58,94 / 56,70) | Passes décisives (0,55 / 0,17), Passes clés (3,54 / 2,02), xG hors penalty (0,17 / 0,09) |
| 5 | Mathieu Valbuena | Lyon | 0.819 | 6 | Tacles réussis (0,69 / 0,72), Dribbles réussis (1,55 / 1,83), Précision des passes (82 / 78) | Intermédiarité (9,72 / 1,42), Passes décisives (0,55 / 0,24), PageRank (2,92 / 1,91) |
| 6 | Ross Barkley | Everton | 0.769 | 22 | Buts hors penalty (0,17 / 0,17), xG hors penalty (0,17 / 0,17), Tacles réussis (0,69 / 0,65) | Passes clés (3,54 / 1,53), Passes décisives (0,55 / 0,23), Tirs (1,41 / 2,69) |
| 7 | Marco Asensio Willemsen | Espanyol | 0.752 | 8 | xG hors penalty (0,17 / 0,19), Interceptions (0,55 / 0,68), Dribbles réussis (1,55 / 1,89) | Passes réussies (58,94 / 29,30), Passes clés (3,54 / 1,77), Passes décisives (0,55 / 0,28) |
| 8 | Diego Perotti | AS Roma (1251 min), Genoa (1179 min) | 0.744 | 12 | Interceptions (0,55 / 0,56), Tirs (1,41 / 1,48), Buts hors penalty (0,17 / 0,11) | Intermédiarité (9,72 / 1,06), PageRank (2,92 / 1,35), Passes clés (3,54 / 2,15) |
| 9 | Riccardo Saponara | Empoli | 0.687 | 15 | Buts hors penalty (0,17 / 0,17), Tacles réussis (0,69 / 0,83), xG hors penalty (0,17 / 0,20) | Passes réussies (58,94 / 28,91), Intermédiarité (9,72 / 1,78), Passes clés (3,54 / 2,05) |
| 10 | Jason Puncheon | Crystal Palace | 0.637 | 5 | PageRank (2,92 / 2,83), Dribbles réussis (1,55 / 1,73), Interceptions (0,55 / 0,63) | Passes décisives (0,55 / 0,10), Passes clés (3,54 / 1,80), Passes réussies (58,94 / 34,90) |

### Riyad Mahrez (Ailier, Leicester City, 20 M€)

Mesures les plus marquées, en écarts-types du poste : Dribbles réussis +2.0, PageRank +1.6, Buts hors penalty +1.3, Passes décisives +1.2.

| # | Joueur | Club(s) | Score | Valeur 2016 (M€) | Les plus proches | Les plus éloignées |
|---|---|---|---|---|---|---|
| 1 | Ousmane Dembélé | Rennes | 0.875 | 12 | Tirs (2,52 / 2,52), Passes clés (1,62 / 1,62), Dribbles réussis (3,57 / 3,61) | PageRank (2,36 / 1,48), Intermédiarité (1,97 / 0,53), Tacles réussis (1,01 / 0,63) |
| 2 | Nolito | Celta Vigo | 0.874 | 15 | Buts hors penalty (0,38 / 0,39), Interceptions (0,96 / 1,02), Passes décisives (0,29 / 0,25) | Intermédiarité (1,97 / 0,25), Dribbles réussis (3,57 / 2,68), PageRank (2,36 / 1,86) |
| 3 | Sofiane Boufal | Lille | 0.871 | 9 | Précision des passes (70 / 71), Buts hors penalty (0,38 / 0,33), PageRank (2,36 / 2,57) | Dribbles réussis (3,57 / 5,05), Interceptions (0,96 / 0,26), Passes clés (1,62 / 2,42) |
| 4 | Neymar | Barcelona | 0.868 | 100 | PageRank (2,36 / 2,20), Passes décisives (0,29 / 0,35), Intermédiarité (1,97 / 2,99) | Passes réussies (23,66 / 44,06), xG hors penalty (0,22 / 0,43), Tacles réussis (1,01 / 0,29) |
| 5 | Lionel Messi | Barcelona | 0.862 | 120 | PageRank (2,36 / 2,18), Intermédiarité (1,97 / 2,52), Passes clés (1,62 / 1,90) | Passes réussies (23,66 / 49,64), xG hors penalty (0,22 / 0,51), Tirs (2,52 / 5,08) |
| 6 | Fabián Orellana | Celta Vigo | 0.828 | 4 | xG hors penalty (0,22 / 0,24), Tirs (2,52 / 2,30), Dribbles réussis (3,57 / 3,26) | Intermédiarité (1,97 / 4,86), Passes réussies (23,66 / 36,73), Buts hors penalty (0,38 / 0,18) |
| 7 | José Luis Morales | Levante UD | 0.821 | 3 | Passes clés (1,62 / 1,67), Passes réussies (23,66 / 22,09), Tirs (2,52 / 2,36) | Passes décisives (0,29 / 0,13), Interceptions (0,96 / 1,41), Tacles réussis (1,01 / 0,56) |
| 8 | Dimitri Payet | West Ham United | 0.796 | 23 | Précision des passes (70 / 70), Intermédiarité (1,97 / 1,73), Tirs (2,52 / 2,32) | Passes clés (1,62 / 3,36), Passes réussies (23,66 / 37,05), Tacles réussis (1,01 / 0,44) |
| 9 | Rachid Ghezzal | Lyon | 0.786 | 2.5 | Interceptions (0,96 / 0,98), Tacles réussis (1,01 / 1,08), Précision des passes (70 / 71) | Passes réussies (23,66 / 38,67), PageRank (2,36 / 1,43), Intermédiarité (1,97 / 0,00) |
| 10 | Papu Gómez | Atalanta | 0.785 | 7 | Tirs (2,52 / 2,69), Précision des passes (70 / 68), Interceptions (0,96 / 1,08) | Intermédiarité (1,97 / 8,21), Dribbles réussis (3,57 / 2,29), PageRank (2,36 / 3,06) |

### N'Golo Kanté (Milieu défensif ou central, Leicester City, 20 M€)

Mesures les plus marquées, en écarts-types du poste : Interceptions +3.1, Tacles réussis +2.3, Dribbles réussis +1.0, xG hors penalty -0.9.

| # | Joueur | Club(s) | Score | Valeur 2016 (M€) | Les plus proches | Les plus éloignées |
|---|---|---|---|---|---|---|
| 1 | Rubén Pérez | Granada | 0.901 | 2.5 | Tirs (0,60 / 0,60), Passes clés (0,68 / 0,78), Passes décisives (0,09 / 0,07) | Interceptions (3,13 / 2,12), Précision des passes (81 / 76), Dribbles réussis (1,36 / 0,85) |
| 2 | Asier Illarramendi | Real Sociedad | 0.900 | 15 | Interceptions (3,13 / 3,16), Tirs (0,60 / 0,68), Passes clés (0,68 / 0,83) | Tacles réussis (2,90 / 1,96), Intermédiarité (4,74 / 9,63), Dribbles réussis (1,36 / 0,89) |
| 3 | Cheik Tioté | Newcastle United | 0.886 | 6 | Passes clés (0,68 / 0,57), Tacles réussis (2,90 / 2,57), Interceptions (3,13 / 2,78) | Passes réussies (34,16 / 52,20), Intermédiarité (4,74 / 0,55), PageRank (2,07 / 1,33) |
| 4 | Jack Cork | Swansea City | 0.883 | 4 | Dribbles réussis (1,36 / 1,38), Tirs (0,60 / 0,64), Intermédiarité (4,74 / 4,29) | Tacles réussis (2,90 / 1,86), Interceptions (3,13 / 2,16), Passes réussies (34,16 / 49,26) |
| 5 | Augusto Fernández | Celta Vigo (1384 min), Atlético Madrid (868 min) | 0.878 | 6 | Tirs (0,60 / 0,52), Interceptions (3,13 / 3,24), Passes décisives (0,09 / 0,04) | PageRank (2,07 / 1,01), Passes réussies (34,16 / 52,15), Intermédiarité (4,74 / 0,10) |
| 6 | Francis Joseph Coquelin | Arsenal | 0.876 | 12 | Tacles réussis (2,90 / 2,87), Tirs (0,60 / 0,45), Dribbles réussis (1,36 / 1,51) | Précision des passes (81 / 89), PageRank (2,07 / 1,12), Intermédiarité (4,74 / 0,00) |
| 7 | Petros | Real Betis | 0.867 | 2.5 | Passes réussies (34,16 / 36,09), Précision des passes (81 / 82), Passes clés (0,68 / 0,59) | Interceptions (3,13 / 1,65), Dribbles réussis (1,36 / 0,92), Tacles réussis (2,90 / 2,45) |
| 8 | Nemanja Radoja | Celta Vigo | 0.863 | 3.5 | Tacles réussis (2,90 / 2,84), Précision des passes (81 / 82), Passes réussies (34,16 / 39,60) | PageRank (2,07 / 0,92), Interceptions (3,13 / 2,31), Intermédiarité (4,74 / 0,00) |
| 9 | Sebastián Cristóforo | Sevilla | 0.862 | 1.5 | Tacles réussis (2,90 / 2,91), Passes décisives (0,09 / 0,06), PageRank (2,07 / 1,71) | Interceptions (3,13 / 1,88), Dribbles réussis (1,36 / 0,85), Passes clés (0,68 / 0,18) |
| 10 | Idrissa Gueye | Aston Villa | 0.860 | 9 | Passes clés (0,68 / 0,73), Tacles réussis (2,90 / 2,82), Tirs (0,60 / 0,84) | Intermédiarité (4,74 / 12,79), Interceptions (3,13 / 2,25), PageRank (2,07 / 3,01) |

### Dani Alves (Latéral, Barcelona, 9 M€)

Mesures les plus marquées, en écarts-types du poste : Passes réussies +3.3, Précision des passes +1.9, Passes décisives +1.6, Tacles réussis +0.8.

| # | Joueur | Club(s) | Score | Valeur 2016 (M€) | Les plus proches | Les plus éloignées |
|---|---|---|---|---|---|---|
| 1 | Jordi Alba | Barcelona | 0.924 | 35 | Intermédiarité (3,05 / 3,21), Passes réussies (68,95 / 67,94), Précision des passes (85 / 86) | Dribbles réussis (1,07 / 0,24), Tacles réussis (1,72 / 1,05), Tirs (0,66 / 0,24) |
| 2 | Christophe Jallet | Lyon | 0.923 | 2 | PageRank (1,67 / 1,65), Passes clés (0,74 / 0,82), Précision des passes (85 / 84) | xG hors penalty (0,03 / 0,07), Passes décisives (0,16 / 0,24), Tacles réussis (1,72 / 2,23) |
| 3 | Faouzi Ghoulam | Napoli | 0.899 | 11 | Tirs (0,66 / 0,66), PageRank (1,67 / 1,67), Interceptions (1,19 / 1,10) | Tacles réussis (1,72 / 0,92), Passes décisives (0,16 / 0,09), Passes réussies (68,95 / 60,44) |
| 4 | Sergi Roberto | Barcelona | 0.896 | 20 | Tirs (0,66 / 0,73), Interceptions (1,19 / 1,05), Précision des passes (85 / 87) | Passes réussies (68,95 / 54,65), Tacles réussis (1,72 / 1,14), Passes décisives (0,16 / 0,23) |
| 5 | Antonio Valencia | Manchester United | 0.874 | 8 | Précision des passes (85 / 85), Interceptions (1,19 / 1,19), Tirs (0,66 / 0,50) | Passes décisives (0,16 / 0,30), Dribbles réussis (1,07 / 2,19), PageRank (1,67 / 1,01) |
| 6 | Elseid Hysaj | Napoli | 0.872 | 12 | Précision des passes (85 / 85), PageRank (1,67 / 1,59), Passes clés (0,74 / 0,64) | Passes décisives (0,16 / 0,05), Passes réussies (68,95 / 57,12), Tacles réussis (1,72 / 1,27) |
| 7 | Bacary Sagna | Manchester City | 0.855 | 7 | PageRank (1,67 / 1,72), Intermédiarité (3,05 / 3,42), Interceptions (1,19 / 0,85) | Dribbles réussis (1,07 / 0,32), Tirs (0,66 / 0,14), Tacles réussis (1,72 / 1,06) |
| 8 | Maxwell | Paris Saint-Germain | 0.850 | 1 | Intermédiarité (3,05 / 2,25), PageRank (1,67 / 1,44), Passes clés (0,74 / 0,90) | Buts hors penalty (0,00 / 0,12), Tacles réussis (1,72 / 1,06), Dribbles réussis (1,07 / 0,53) |
| 9 | Maicon | AS Roma | 0.848 | 1 | Dribbles réussis (1,07 / 1,12), Passes clés (0,74 / 0,78), Passes décisives (0,16 / 0,17) | Buts hors penalty (0,00 / 0,09), xG hors penalty (0,03 / 0,07), Passes réussies (68,95 / 58,71) |
| 10 | Kyle Naughton | Swansea City | 0.844 | 5.5 | Passes clés (0,74 / 0,75), PageRank (1,67 / 1,73), Passes décisives (0,16 / 0,14) | Passes réussies (68,95 / 50,54), Tacles réussis (1,72 / 1,03), Précision des passes (85 / 78) |

### Robert Huth (Défenseur central, Leicester City, 6 M€)

Mesures les plus marquées, en écarts-types du poste : Tirs +1.9, Passes réussies -1.6, xG hors penalty +1.3, Passes clés -1.0.

| # | Joueur | Club(s) | Score | Valeur 2016 (M€) | Les plus proches | Les plus éloignées |
|---|---|---|---|---|---|---|
| 1 | Kurt Zouma | Chelsea | 0.936 | 17 | Tacles réussis (0,65 / 0,67), xG hors penalty (0,07 / 0,07), PageRank (0,82 / 0,78) | Précision des passes (77 / 83), Passes réussies (16,69 / 27,28), Buts hors penalty (0,08 / 0,04) |
| 2 | Wes Morgan | Leicester City | 0.935 | 2.5 | Passes réussies (16,69 / 16,29), Précision des passes (77 / 76), xG hors penalty (0,07 / 0,07) | Tirs (0,82 / 0,53), Buts hors penalty (0,08 / 0,05), Dribbles réussis (0,11 / 0,23) |
| 3 | Ricardo Costa | Granada | 0.930 | 0.8 | Intermédiarité (0,46 / 0,13), Dribbles réussis (0,11 / 0,07), PageRank (0,82 / 0,71) | Tirs (0,82 / 0,63), Passes réussies (16,69 / 25,64), Interceptions (1,25 / 0,83) |
| 4 | Sebastian Prödl | Watford | 0.927 | 4 | PageRank (0,82 / 0,75), Passes réussies (16,69 / 19,23), Intermédiarité (0,46 / 0,00) | Tirs (0,82 / 0,58), Tacles réussis (0,65 / 0,97), Dribbles réussis (0,11 / 0,00) |
| 5 | Alaeddine Yahia | Stade Malherbe Caen | 0.900 | 0.5 | Tacles réussis (0,65 / 0,65), PageRank (0,82 / 0,86), Intermédiarité (0,46 / 0,00) | Interceptions (1,25 / 0,62), Buts hors penalty (0,08 / 0,04), Passes clés (0,03 / 0,15) |
| 6 | James Collins | West Ham United | 0.895 | 2 | PageRank (0,82 / 0,73), Tirs (0,82 / 0,77), Précision des passes (77 / 78) | Buts hors penalty (0,08 / 0,00), Passes réussies (16,69 / 25,79), xG hors penalty (0,07 / 0,06) |
| 7 | Scott Dann | Crystal Palace | 0.883 | 5 | xG hors penalty (0,07 / 0,07), Tirs (0,82 / 0,87), Précision des passes (77 / 75) | PageRank (0,82 / 1,49), Passes clés (0,03 / 0,22), Buts hors penalty (0,08 / 0,14) |
| 8 | Boštjan Cesar | Chievo | 0.869 | 0.7 | Interceptions (1,25 / 1,13), Tacles réussis (0,65 / 0,75), Passes clés (0,03 / 0,06) | Tirs (0,82 / 0,47), Buts hors penalty (0,08 / 0,03), Passes réussies (16,69 / 28,65) |
| 9 | Jean-Sylvain Babin | Granada | 0.865 | 3.5 | Passes clés (0,03 / 0,08), Interceptions (1,25 / 1,47), Dribbles réussis (0,11 / 0,04) | Tirs (0,82 / 0,50), Passes réussies (16,69 / 27,13), Précision des passes (77 / 82) |
| 10 | Lamine Koné | Lorient (1628 min), Sunderland (1376 min) | 0.860 | 5 | xG hors penalty (0,07 / 0,07), PageRank (0,82 / 0,74), Intermédiarité (0,46 / 0,04) | Interceptions (1,25 / 1,92), Dribbles réussis (0,11 / 0,30), Tirs (0,82 / 0,63) |
