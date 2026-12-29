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
