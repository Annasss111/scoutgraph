# Trois cas de réseaux de passes

## 1. Attentes, écrites avant tout calcul

Saison 2015/2016, passes réussies en championnat. Barcelone est écartée, car ses résultats ont déjà été vus pendant la vérification de la page.

Pour chaque cas : joueurs centraux (PageRank et intermédiarité), groupes (Leiden), effet d'une absence. « Part des passes touchées » : passes
données ou reçues par le joueur, divisées par celles de l'équipe.

### Cas 1 : Naples, le meneur reculé

Attente : Jorginho est 1er au PageRank. Son absence touche plus de passes que celle de tout autre joueur de l'équipe, au moins 15 %.

### Cas 2 : Leicester, un champion au jeu direct

Attente : Drinkwater et Kanté sont dans les 3 premiers au PageRank, Vardy hors des 5 premiers. Le jeu est moins concentré que celui de l'équipe
médiane (`top3_share`). Les deux ailes forment des groupes séparés : Simpson avec Mahrez, Fuchs avec Albrighton. Absence simulée : Kanté, moins de 15 %.

### Cas 3 : Paris, la vedette est-elle le centre du jeu ?

Intuition à tester : Ibrahimović, vedette et buteur de l'équipe, est le joueur le plus central, et son absence est celle qui touche le plus de passes.
Elle est contredite s'il n'est pas 1er au PageRank, ou si l'absence d'un autre joueur touche plus de passes.

Les résultats seront gardés même s'ils contredisent ces attentes.

## 2. Résultats

Calcul : `python -m lot3.cas`. Tableaux complets : [lot3_cas.txt](preuves/lot3_cas.txt).

### Cas 1 : Naples, attente confirmée

| Joueur | PageRank | Intermédiarité | Passes touchées par son absence | Par 90 minutes |
|---|---|---|---|---|
| Jorginho | **2,64 (1er)** | 250 (1er) | **28,6 % (1er)** | 193 |
| Hamšík | 2,43 (2e) | 93 (2e) | 24,4 % (2e) | 151 |
| Albiol | 1,62 (3e) | 72 (3e) | 18,8 % (3e) | 115 |

- **Groupes** : deux principaux. Reina, Hysaj, Albiol, Allan et Callejón d'un côté ; Koulibaly, Ghoulam, Jorginho, Hamšík, Insigne, Mertens et Higuaín de l'autre.
  Ils ressemblent au côté droit et au côté gauche de l'équipe.
- **Sans Jorginho** : le réseau passe de 22 701 à 16 208 passes. Hamšík devient premier (2,57).
- **Lecture** : le jeu de Naples passe beaucoup par deux joueurs. Jorginho l'emporte dans les quatre mesures, mais Hamšík n'est pas loin.

![Naples sans Jorginho](captures/cas_naples.png)

### Cas 2 : Leicester, attente contredite sur quatre points

| Attente | Résultat | Verdict |
|---|---|---|
| Drinkwater et Kanté dans les 3 premiers au PageRank | Drinkwater 1er (2,90), Kanté 3e (1,99), Mahrez entre les deux (2,27) | Confirmée |
| Vardy hors des 5 premiers | 5e (1,67) | **Contredite** |
| Jeu moins concentré que l'équipe médiane | `top3_share` de 0,347 contre 0,274 | **Contredite** |
| Deux ailes dans des groupes séparés | Fuchs avec Albrighton, mais Mahrez dans le même groupe qu'eux, et Simpson avec les défenseurs centraux et le gardien | **Contredite** |
| L'absence de Kanté touche moins de 15 % des passes | 20,8 % ; celle de Drinkwater, 29,4 % | **Contredite** |

- **Sans Kanté** : les deux ailes attendues apparaissent. Mahrez, Simpson et Drinkwater forment un groupe ; Albrighton et Fuchs un autre.
- **Lecture** : Leicester fait peu de passes (10 401, contre 22 701 pour Naples), mais elles se concentrent sur peu de joueurs. Un jeu direct n'est donc pas
  un jeu réparti. Une explication possible est la stabilité de l'équipe type, que ce calcul ne teste pas.
- **Vardy** reçoit des passes de joueurs centraux, ce qui augmente son PageRank. Il touche pourtant peu de passes : 33 par 90 minutes.

![Leicester sans Kanté](captures/cas_leicester.png)

### Cas 3 : Paris, intuition contredite

| Joueur | PageRank | Intermédiarité | Passes touchées par son absence | Par 90 minutes |
|---|---|---|---|---|
| Thiago Motta | **2,43 (1er)** | 267 (1er) | **21,4 % (1er)** | 209 |
| Thiago Silva | 1,83 (2e) | 160 (2e) | 17,5 % (2e) | 146 |
| Verratti | 1,27 (11e) | 0 (15e) | 10,7 % (9e) | **224** |
| Ibrahimović | 1,46 (6e) | 0 (22e) | 10,1 % (10e) | 90 |

- **Les deux conditions fixées d'avance sont remplies** : Ibrahimović est 6e au PageRank, et neuf coéquipiers toucheraient plus de passes par leur absence.
- **Groupes** : trois. Les défenseurs centraux avec le gardien ; Matuidi, Maxwell et Cavani ; les autres autour de Motta, dont Ibrahimović.
- **Sans Ibrahimović** : 24 938 passes deviennent 22 417, et les cinq premiers du PageRank restent Motta, Silva, Di María, Matuidi et David Luiz.
- **Lecture** : être central dans les passes n'est pas être important pour marquer. Ibrahimović est 1er des joueurs à 900 minutes ou plus pour les buts par 90 minutes
  (1,29, page Performance). Le réseau ne compte pas les buts : il décrit la circulation du ballon, pas la valeur d'un joueur.
- **Temps de jeu** : Verratti touche plus de passes que Motta par 90 minutes, mais il a joué 1 067 minutes contre 2 306.

![Paris sans Ibrahimović](captures/cas_paris.png)

## 3. Limites

- Les scores additionnent toute la saison : un joueur peu utilisé paraît moins central. La colonne « par 90 minutes » a été ajoutée après lecture des premiers
  résultats.
- Les passes d'un absent disparaissent. En réalité, un remplaçant et les coéquipiers en feraient une partie.
- Les groupes dépendent de l'algorithme et d'un tirage fixé (graine 42). Leur stabilité n'a pas été testée.
- Trois équipes choisies à la main ne permettent aucune conclusion générale sur le football.

## 4. À savoir expliquer

**1. Que mesure le PageRank ici ?** Un joueur est central s'il reçoit beaucoup de passes de joueurs eux-mêmes centraux.

**2. Et l'intermédiarité ?** À quel point un joueur se trouve sur les chemins les plus courts entre les autres. Beaucoup de passes entre deux joueurs
comptent comme une distance courte.

**3. Qu'est-ce qu'un groupe ?** Des joueurs qui se passent le ballon plus souvent entre eux qu'avec le reste de l'équipe. L'algorithme s'appelle Leiden.

**4. Pourquoi Ibrahimović n'est-il pas central ?** Il termine les actions plus qu'il ne les fait circuler. Le réseau compte des passes, pas des buts.

**5. La simulation dit-elle ce qui se passerait sans le joueur ?** Non. Elle montre quelle part du réseau dépendait de lui, sans remplaçant.
