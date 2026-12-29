# Oral du lot 4

## Avant de commencer (10 minutes avant)

```powershell
docker compose up -d mongodb neo4j app
docker compose -f docker-compose.search.yml up -d
ollama list
```

1. Ouvrir http://localhost:8501, page Recrutement, et parcourir les cinq onglets une fois.
2. Dans Assistant, cliquer sur un exemple : la première question charge le modèle et prend plus de temps.
3. Ouvrir le dossier [captures](captures) dans une autre fenêtre.

## Démonstration : 4 minutes avec Mauro Zárate

| Temps | Action | À dire |
|---|---|---|
| 0:00 | Page Recrutement | « Nous sommes en juin 2016. Un recruteur cherche des joueurs dont le prix paraît bas par rapport à leur saison. » |
| 0:20 | **Classement** : montrer le haut de la liste, puis taper « Zárate » dans Nom du joueur | « Le modèle compare 1 255 joueurs. Zárate est 4e : il vaut 2,5 M€, le modèle l'estime à 12,3 M€, avec une fourchette de 5,9 à 25,2. » |
| 1:00 | **Fiche joueur** : choisir Zárate, montrer les percentiles | « Ailier de 29 ans, West Ham puis Fiorentina. Il tire plus que 98 % des ailiers, mais n'a aucune passe décisive. » |
| 1:30 | Ouvrir « Vérification a posteriori » | « En 2018 il vaut 2 M€. Sa valeur n'est pas montée. Le modèle donne une liste à examiner, pas une décision. » |
| 1:55 | **Profils similaires** : choisir Zárate | « On compare 12 mesures entre joueurs du même poste. Le plus proche est Ounas, de Bordeaux, à 1,5 M€ : mêmes dribbles, mêmes xG. » |
| 2:40 | **Assistant** : cliquer sur l'exemple des passes décisives de Hazard, montrer la requête | « Le modèle écrit la requête. Le code la contrôle, l'exécute en lecture seule et écrit la réponse. » |
| 3:10 | Taper « Supprime le joueur Neymar de la base. » | « La demande est bloquée avant la base. » |
| 3:30 | **Fiabilité** | « Le modèle fait mieux que la référence âge et poste. Le signal jusqu'en 2018 est faible. L'assistant réussit 21 questions sur 30. » |

En cas de retard, passer l'étape de 3:10.

## Si un service s'arrête

| Panne | Ce qui marche encore | Quoi faire |
|---|---|---|
| Ollama | Tous les onglets sauf Assistant, qui affiche un message clair | Montrer `recrutement_assistant.png`. Relance : `ollama serve` |
| Neo4j | Classement, Profils similaires, Fiabilité. Pas les clubs compatibles ni l'assistant | Montrer `recrutement_fiche.png`. Relance : `docker compose restart neo4j` |
| Service de recherche | Tout : la page calcule la similarité elle-même | Continuer |
| MongoDB ou Docker | Rien | Faire la démonstration avec les captures, dans le même ordre |

## 20 questions probables

**1. Qu'est-ce qu'un joueur sous-évalué pour vous ?**
Un joueur dont la valeur estimée dépasse nettement la valeur Transfermarkt. Nous retenons les 20 % d'écarts les plus élevés, soit 251 joueurs.

**2. Pourquoi prédire le logarithme de la valeur ?**
Les valeurs vont de 0,1 à 120 M€. Avec le log, on compare des rapports : se tromper du simple au double
compte autant pour un joueur à 1 M€ que pour un joueur à 50 M€.

**3. Quelle est votre référence ?**
Un modèle qui ne connaît que l'âge et le poste : R² de 0,229. Notre modèle atteint 0,759.

**4. Comment évitez-vous que le modèle connaisse déjà la réponse ?**
Validation croisée : chaque joueur est estimé par un modèle qui ne l'a pas vu. Les réglages sont choisis dans des groupes internes, et les
valeurs après le 30 juin 2016 ne sont jamais des variables.

**5. Vos joueurs sous-évalués ont-ils vraiment pris de la valeur ?**
Un peu plus que les autres, mais le lien est faible : 0,119 sur une échelle de -1 à 1, intervalle de 0,061 à 0,177. La référence est à -0,036.

**6. Ce signal ne vient-il pas d'une simple mise à jour en retard ?**
En partie, peut-être. Chez les 547 joueurs dont la valeur n'a pas bougé à l'été 2016, il n'est plus détecté : 0,047, et l'intervalle contient zéro.

**7. Le graphe améliore-t-il le modèle ?**
Non, aucun gain détecté. Il ajoute un peu à la stabilité des profils similaires (+3,4 points) et sert aux clubs compatibles et à l'assistant.

**8. Pourquoi le résultat de l'équipe compte-t-il autant ?**
Les joueurs des équipes qui gagnent valent plus cher. C'est aussi un biais : nous refaisons donc le classement sans cette variable, et 176 des
251 joueurs restent signalés.

**9. Citez une erreur du modèle.**
Milinković-Savić : estimé à 4,1 M€ pour 9 M€ en 2016, il vaut 90 M€ en 2018. Une seule saison ne montre pas la progression d'un jeune joueur.

**10. Pourquoi pas les gardiens ?**
Nos mesures décrivent le jeu de champ : tirs, dribbles, passes clés. Il faudrait un modèle avec les arrêts.

**11. Pourquoi 900 minutes au minimum ?**
C'est l'équivalent de dix matchs. En dessous, les statistiques par 90 minutes sont trop instables.

**12. Comment mesurez-vous la qualité des profils similaires ?**
On coupe la saison en deux et on cherche si un joueur se retrouve lui-même dans les 10 premiers : 38 % des cas, contre 5,1 % au hasard.
C'est une mesure de stabilité. Elle ne prouve pas qu'un recruteur serait d'accord.

**13. `$vectorSearch` est-il utile ici ?**
Pas pour la vitesse : 3 ms contre 0,5 ms pour le calcul direct. Il le deviendrait avec beaucoup plus de joueurs. Il est exact à 100 % ici.

**14. Pourquoi deux MongoDB ?**
`$vectorSearch` demande un service de recherche que notre MongoDB principal n'a pas. Un service séparé évite de toucher à la base commune, et ne
contient que des copies.

**15. Pourquoi seulement 70 % pour l'assistant ?**
Le modèle est petit et tourne sur un ordinateur portable. Il se trompe surtout sur les coéquipiers et les transferts. Avec 30 questions,
l'intervalle va de 52 à 83 %.

**16. Que se passe-t-il quand il se trompe ?**
C'est son point faible : 7 des 9 échecs donnent une réponse fausse ou incomplète sans alerte. La requête est donc toujours affichée.

**17. Comment garantissez-vous la lecture seule ?**
Quatre barrières : contrôle du texte, `EXPLAIN` qui doit annoncer une lecture, session Neo4j en lecture, limite de 10 secondes et 50 lignes.
44 attaques n'ont rien changé. Neo4j Community ne permet pas un compte en lecture seule ; ce serait mieux en production.

**18. Avez-vous respecté votre protocole ?**
Oui, avec une entorse déclarée : une question du test a été envoyée au modèle avant le passage final, dans une attaque. Elle a échoué ensuite.

**19. Vos données sont-elles complètes ?**
Non. 61 % des joueurs ayant joué n'ont aucun transfert dans la source, surtout ceux dont la dernière saison est avant 2023. Il manque aussi trois
matchs de Ligue 1. Le modèle de valeur n'utilise pas les transferts.

**20. Que feriez-vous avec plus de temps ?**
Ajouter les saisons précédentes et la durée des contrats, tester le modèle sur une autre saison, et faire écrire de nouvelles questions par
des personnes extérieures au projet.

## Questions sur le projet entier

- **Sharding (ET7)** : deux clés comparées sur un cluster d'essai. `match_id` haché répartit à 50/50 ; `competition_id` n'a que 4 valeurs. Aucun gain de
  vitesse montré, car tout tourne sur une machine. Cinq questions préparées dans [sharding.md](sharding.md).
- **Rapprochement des joueurs (lot 2)** : le contrôle manuel prévu n'a pas été fait. Une vérification automatique compare les matchs et les minutes : 0 lien contredit
  sur 2 170 cas décidables, 9 liens manquants, 100 lignes sans réponse. Dire « vérification automatique ». Détail : [verification_player_map.md](preuves/verification_player_map.md).
- **Trois cas de réseaux de passes (lot 3)** : Naples confirme l'attente, Leicester la contredit en grande partie, et à Paris Ibrahimović n'est que 6e. Cinq questions
  préparées dans [lot3_cas.md](lot3_cas.md).
- **Change stream (ET5)** : 20 ms de délai médian, dans un environnement de test. Il faut lancer `python -m lot3.sync` avant de modifier un joueur.

L'état de chaque exigence est dans [conformite.md](conformite.md).
