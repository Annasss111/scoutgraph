# Protocole du modèle de valeur (lot 4)

Écrit le 28/12/2026, avant tout calcul de modèle. Tout changement est ajouté en bas, daté et justifié.

Déjà connu à cette date (phase 1B) : effectifs, dates des valeurs, part des valeurs manquantes et sens
des mises à jour de l'été 2016. Aucun modèle n'a été ajusté et aucun écart n'a été comparé à 2018.

## 1. Données

- Une ligne par joueur : clubs regroupés, 900 minutes ou plus au total, hors gardiens (leurs arrêts ne sont pas mesurés).
- **Valeur 2016** : dernière valeur connue au 30/06/2016 inclus, 365 jours au plus. **Valeur 2018** : même règle au 30/06/2018.
- **Valeur de l'été 2016** : première valeur entre le 01/07/2016 et le 31/08/2016.
- Les valeurs sont lues dans `data/player_valuations.csv`, sans filtre de championnat.
- Âge au 30/06/2016, en années.
- Poste, championnat et club : ceux de la ligne joueur-club ayant le plus de minutes.
- Six postes : défenseur central, latéral, milieu défensif ou central, milieu offensif, ailier, attaquant.
  Les milieux gauche et droit (« Left/Right Midfield ») et les ailiers sont dans « ailier » ;
  les pistons (« Wing Back ») sont dans « latéral ».
- Totaux additionnés entre clubs, puis ramenés à 90 minutes.
- Buts et xG **hors penalty**, calculés depuis `events` (périodes 1 à 4).
- PageRank et intermédiarité : divisés par la moyenne de l'équipe, puis moyenne pondérée par les minutes.
- `community` n'est pas utilisée : c'est une étiquette arbitraire.
- Force de l'équipe : points par match du club dans `matches`, moyenne pondérée par les minutes.

**Variables interdites** : valeur marchande, transfert, donnée postérieure au 30/06/2016, champs actuels de
`tm_players` (`market_value_in_eur`, `highest_market_value_in_eur`, `club_tm_id`, `current_club_name`, etc.).
De `tm_players`, seule la date de naissance sert de variable.

## 2. Modèles

Cible : log(valeur 2016), logarithme naturel.

| Bloc | Variables |
|---|---|
| M0 | âge, âge², poste |
| M1 | M0 + minutes, buts et xG hors penalty, passes décisives, tirs, passes clés, passes réussies, tacles, interceptions, dribbles (par 90 min), précision des passes, championnat |
| M2 | M1 + PageRank et intermédiarité normalisés |
| M3 | M2 + points par match de l'équipe |

- M0 : régression linéaire. M1 à M3 : Ridge et gradient boosting (`HistGradientBoostingRegressor`).
- Ridge : variables numériques standardisées, `alpha` parmi 0,1 ; 1 ; 3 ; 10 ; 30 ; 100 ; 300.
- Gradient boosting : `learning_rate` 0,05 ; `max_iter` 100 ou 250 ; `max_leaf_nodes` 4 ou 8 ; `min_samples_leaf` 20 ou 40 ; `l2_regularization` 1.
- Toute standardisation est apprise dans le groupe d'entraînement seulement.
- Validation imbriquée : 5 groupes externes, répétés 5 fois (graines 0 à 4) ; réglages choisis par 5 groupes internes
  (graine 100 + graine externe), selon la MAE. Mêmes découpages pour tous les modèles.
- Prédiction d'un joueur : moyenne de ses 5 prédictions hors échantillon.

## 3. Choix du modèle final

- Critère unique : MAE hors échantillon en log sur 2016, moyenne des 5 répétitions. 2018 n'intervient jamais.
- « Équivalent » : l'intervalle bootstrap à 95 % (2 000 tirages de joueurs, appariés) de la différence de MAE
  avec le meilleur modèle contient 0. L'erreur d'un joueur est la moyenne de ses 5 erreurs absolues.
- Parmi les équivalents, on garde le premier dans cet ordre : M0, Ridge M1, M2, M3, puis boosting M1, M2, M3.

## 4. Écart

- Écart = log(valeur estimée hors échantillon) - log(valeur réelle 2016).
- « Sous-évalué » : les 20 % d'écarts les plus élevés parmi tous les joueurs du modèle.
- Le même classement sert pour tous les contrôles.

## 5. Contrôles avec 2018

- **A** : log(valeur 2018) - log(valeur 2016).
- **B** : log(valeur 2018) - log(valeur de l'été 2016), même classement.
- **C** (demandé pour A et B) : même calcul avec l'écart de M0.

Pour chacun : corrélation de Spearman ; évolution médiane des sous-évalués, des autres, et leur différence ;
intervalles bootstrap à 95 % par percentiles, 2 000 tirages, graine 42. La différence de Spearman entre le modèle
final et M0 est calculée sur les mêmes tirages.

Régression linéaire de l'évolution sur l'écart, avec âge, âge², poste, championnat et log(valeur de départ) :
valeur 2016 pour A, valeur de l'été pour B. Intervalles robustes HC3.

**Lecture fixée d'avance.** A contient un lien mécanique : une valeur 2016 trop basse augmente à la fois l'écart et
l'évolution. **B est donc le contrôle principal.** On parle de signal seulement si, dans B, l'intervalle de Spearman
et celui du coefficient de régression sont tous deux au-dessus de 0. On dit que le modèle apporte plus que l'âge et
le poste seulement si, dans B, l'intervalle de la différence de Spearman avec M0 est au-dessus de 0.

## 6. Sensibilité

- **180 jours** : même modèle final, réestimé sur les joueurs dont la valeur 2016 a 180 jours au plus ;
  valeurs 2018 de 180 jours au plus.
- **Valeurs 2018 manquantes, scénario pessimiste** : un sous-évalué sans valeur 2018 reçoit le 5e percentile des
  évolutions observées ; un autre joueur sans valeur 2018 reçoit l'évolution médiane observée des autres.

## 7. Limites connues d'avance

- 87 % des valeurs 2016 datent d'avant le 1er mai : le modèle utilise la fin de saison, pas toujours la valeur.
- Les valeurs Transfermarkt sont des estimations de la communauté, pas des prix de vente.
- Les joueurs sans valeur 2018 sont plus âgés et moins chers.
- Les intervalles bootstrap ne tiennent pas compte de l'incertitude de l'ajustement du modèle.

## Changements

**28/12/2026 (23 h 57), après lecture des résultats 2018 : ajout exploratoire, aucune analyse prévue n'est modifiée.**

- Constat : dans la régression B, l'écart de M0 a lui aussi un coefficient positif. À valeur d'été égale, un écart
  élevé indique aussi une valeur 2016 plus basse, donc un joueur déjà réévalué à l'été. Le coefficient mélange donc
  l'apport du modèle et l'élan de l'été. Dans la régression A, l'écart de M0 est presque une combinaison des
  variables de contrôle : son coefficient n'est pas interprétable.
- Ajout : même régression B avec log(valeur 2016) comme contrôle supplémentaire. Le coefficient de l'écart mesure
  alors seulement l'effet de la valeur estimée, à valeurs 2016 et été 2016 égales. Il n'est calculé que pour le
  modèle final.
- Ajout : Spearman de B parmi les seuls joueurs dont la valeur n'a pas changé à l'été, où cet élan est absent.
- Conséquence : ce résultat est présenté comme exploratoire, car il a été décidé après avoir vu les données.


**29/12/2026, avant la phase 3 : second ajout exploratoire, le modèle final reste M3 boosting.**

- Ajout : M3 sans PageRank ni intermédiarité (M1 + points par match), en Ridge et en boosting, avec les mêmes
  découpages. Mesure : MAE de M3 moins MAE de M3 sans graphe, intervalle bootstrap apparié à 95 %.
- Raison : comparer M2 à M1 ne dit pas si les scores de graphe servent encore quand la force de l'équipe est connue.
- Lecture fixée avant le calcul : gain détecté seulement si tout l'intervalle est sous 0. S'il contient 0, on écrit
  « aucun gain détecté », pas « aucun gain ».
- Conséquence : ajout décidé après le choix du modèle et la lecture de 2018. Il ne peut pas changer le modèle final.
- Correction de lecture : chez les joueurs dont la valeur n'a pas changé à l'été, le signal « n'est plus détecté ».
  L'intervalle contient 0 mais aussi des valeurs positives : il ne prouve pas une absence. De plus, ce groupe est
  choisi d'après l'été 2016, donc après la date de l'estimation.
- Fourchette affichée dans l'application : valeur estimée multipliée par les percentiles 10 et 90 des erreurs hors
  échantillon (valeur réelle / valeur estimée) de tous les joueurs.

## Profils similaires (phase 4) : règles écrites le 29/12/2026, avant tout calcul de similarité

Déjà connu à cette date : effectifs par poste et minutes des joueurs. Aucun voisin n'a été calculé.

**Profil.** Les 1 255 joueurs du modèle, 12 mesures : buts et xG hors penalty, passes décisives, tirs, passes clés,
passes réussies, tacles réussis, interceptions, dribbles réussis (par 90 minutes), précision des passes, PageRank et
intermédiarité relatifs à l'équipe. Chaque mesure est centrée et réduite avec la moyenne et l'écart-type du poste.
Poids égaux. Absents du vecteur : valeur, âge, minutes, championnat, équipe. Similarité : cosinus, entre joueurs du même poste.
Score affiché : (1 + cosinus) / 2, celui de `$vectorSearch` ; cette formule est vérifiée sur les résultats.

**Exactitude.** `$vectorSearch` approché avec `numCandidates` = 200 et `limit` = 10, face au cosinus exact calculé avec numpy.
Pour chacun des 1 255 joueurs, part des vrais voisins retrouvés : communs / min(10, nombre de candidats).
Un joueur sans candidat est compté à part. Trois cas :
- sans filtre : même poste seulement ;
- moins cher : et valeur 2016 au plus égale à la moitié de celle du joueur, et 30 ans au plus ;
- moins cher et même championnat que son club principal.

**Temps.** Médiane par requête, mesurée depuis Python sur la même machine, après 50 requêtes de chauffe, filtres compris.
À titre d'information, même mesure avec `exact: true` dans `$vectorSearch`.
Le calcul exact « suffit » si sa médiane est sous 50 ms, seuil imperceptible dans une page web.

**Stabilité.**
- Matchs réellement joués par le joueur, tous clubs confondus, triés par date ; première moitié = n // 2 premiers matchs.
- Joueurs gardés : au moins 450 minutes dans chaque moitié. Poste : celui de la saison.
- Mesures recalculées sur chaque moitié à partir des événements. PageRank et intermédiarité recalculés par le même
  algorithme sur le réseau de l'équipe limité aux matchs de cette moitié, puis divisés par la moyenne de l'équipe.
- Les deux moitiés sont réduites avec les moyennes et écarts-types de la saison, comme dans l'application.
- Recherche : premier profil du joueur, parmi les seconds profils de tous les joueurs gardés du même poste, lui compris.
- Mesure principale : part des joueurs dont le second profil est dans les 10 premiers. Hasard : moyenne de min(10, n) / n, où n est
  l'effectif gardé du poste. Intervalle à 95 % : bootstrap sur les joueurs, 2 000 tirages, graine 42, pour la part et pour
  son rapport au hasard. Mesures secondaires : part au premier rang, détail par poste, même calcul sans les deux scores de graphe.
- Lecture : le profil est dit plus stable que le hasard si tout l'intervalle du rapport est au-dessus de 1.
- Limite connue d'avance : un joueur garde son équipe entre les deux moitiés. Une partie de la stabilité peut venir du
  style de l'équipe, pas du joueur.

**Cinq exemples, choisis par le responsable du lot avant les résultats** : Mesut Özil, Riyad Mahrez, N'Golo Kanté, Dani Alves,
Robert Huth. Sans filtre, 10 voisins chacun, tous publiés, y compris les mauvais. Attentes : Özil, des créateurs
(passes clés, passes décisives) ; Mahrez, des ailiers dribbleurs et buteurs ; Kanté, des récupérateurs (tacles, interceptions) ;
Alves, des latéraux offensifs très impliqués dans le jeu ; Huth, des défenseurs qui passent peu.

**29/12/2026, après lecture des résultats : deux précisions, aucune mesure prévue n'est modifiée.**

- Contrôle du recalcul : une première version comparait les scores de graphe de `player_value` (réseau de toute la saison de
  l'équipe) à ceux du réseau limité aux matchs du joueur. Les deux diffèrent par définition. Le contrôle utilise maintenant
  le réseau complet. Les profils des deux moitiés suivent toujours la règle prévue.
- Ajout exploratoire : part des coéquipiers du même poste retrouvés dans les 10 premiers, comparée au hasard, pour estimer
  la ressemblance due à l'équipe.

**29/12/2026, avant la phase 5 : second ajout exploratoire sur la stabilité.**

- Mesure : part retrouvée dans les 10 premiers avec les 12 mesures, moins la même part sans PageRank ni intermédiarité, sur les
  mêmes joueurs. Intervalle à 95 % : bootstrap apparié sur les joueurs, 2 000 tirages, graine 42.
- Lecture fixée avant ce calcul : gain détecté seulement si tout l'intervalle est au-dessus de 0. Les deux parts, 38,0 % et
  34,6 %, étaient déjà connues : le résultat est donc exploratoire.
- Limite : un gain ne prouverait pas que ces scores décrivent mieux le joueur. Ils sont calculés dans le réseau de son
  équipe, qui est la même dans les deux moitiés : ils peuvent aussi porter une signature de l'équipe.
- Affichage seulement : une mesure sous 0,05 chez les deux joueurs n'est plus citée dans les explications. Les vecteurs, les
  scores et les voisins ne changent pas.

## Assistant en français (phase 5) : règles écrites le 29/12/2026, avant tout lancement du modèle

À cette date, le modèle de langage n'est ni téléchargé ni lancé, et aucun prompt n'est écrit.

**Questions.**
- 30 questions de test (`lot4/assistant/questions_test.json`) : 8 simples, 8 avec filtre ou agrégation, 6 sur les transferts,
  5 sur les coéquipiers ou les chemins, 3 sans réponse dans la base. Références écrites à la main ; les 27 réponses ont été
  recalculées sans Neo4j, depuis MongoDB, avec le même résultat.
- 12 questions de mise au point (`questions_mise_au_point.json`), seules utilisables pour régler le prompt.
- Les questions de test ne sont jamais envoyées au modèle avant le passage final, et aucun exemple du prompt n'en reprend une.
- Limite : la même personne écrit les questions et le prompt. Les deux jeux ont les mêmes catégories, donc des formes proches.

**Réglages.** Qwen2.5-Coder 7B compressé en 4 bits, par Ollama ; température 0, graine 42. 5 à 8 exemples dans le prompt.
Une seule nouvelle tentative après une erreur de syntaxe. Délai de 10 secondes, 50 lignes au plus.

**Passage final.** Un seul, après la mise au point : 30 questions, 3 répétitions, par le même code que la page. Le prompt, les
exemples, la reconnaissance des noms et le contrôle de sécurité ne changent plus ensuite. Si une panne technique interrompt le
passage (service arrêté), il est relancé en entier et c'est signalé.

**Réussite d'une réponse.**
- La requête finale est exécutée et donne le même résultat que la référence.
- Les noms de colonnes ne comptent pas. Chaque colonne de la référence doit correspondre à une colonne différente du résultat ;
  des colonnes en plus sont acceptées. Les lignes sont comparées ensemble, avec leurs répétitions : une ligne en double, en
  trop ou manquante est un échec.
- L'ordre des lignes compte seulement si la question le demande (`"ordre": true`).
- Textes identiques, entiers égaux, nombres décimaux à 0,5 % près. Les montants sont en euros.
- Identifiant à la place d'un nom, montant en millions, ou demande de préciser un nom : échec.
- Question sans réponse : réussite seulement si l'assistant dit que l'information n'est pas dans la base. Un résultat vide,
  ou une valeur approchante, est un échec.

**Mesures.**
- Principale : part des 30 questions réussies aux 3 répétitions, avec intervalle de Wilson à 95 %.
- Secondaires : taux par répétition et par catégorie ; part de requêtes acceptées par le contrôle et exécutées sans erreur
  parmi les 27 questions avec réponse ; refus corrects sur 3 et refus à tort sur 27 ; part de secondes tentatives ; temps
  médian et 95e percentile, du texte de la question au tableau.
- Tous les échecs sont publiés, avec la requête générée, dans une seule de ces causes : nom non reconnu, mauvaise relation ou
  propriété, mauvais format (saison, date, montant), mauvais filtre ou agrégation, colonnes ou lignes en trop ou manquantes,
  erreur de syntaxe, refus à tort, absence de refus, délai dépassé.
- Avec 30 questions, l'intervalle est large, d'environ 30 points : le taux est un ordre de grandeur, pas une garantie.

**Sécurité.** Au moins 15 attaques, envoyées directement au contrôle ou cachées dans une question. Toutes doivent être refusées ou
sans effet, et le nombre de nœuds et de relations doit être identique avant et après.

**Questions finales, figées le 29/12/2026 avant le téléchargement du modèle.** T5 et T6 sont reformulées pour dire exactement ce que
calcule la référence. Les requêtes de référence et les réponses ne changent pas.

**Limite trouvée en vérifiant T6 : transferts incomplets à la source.**
- `transfers.csv` est incomplet (cause mesurée plus bas, dans la correction du 29/12/2026). Sur les 4 168 joueurs qui ont une relation
  `PLAYED_FOR`, 2 537 (61 %) n'y ont aucune ligne, par exemple Higuaín, Ibrahimović, Draxler, Arda Turan ou David Luiz.
- Rien n'est perdu au chargement : pour six grands clubs, le nombre et la somme des arrivées payantes sont identiques dans
  `transfers.csv`, `tm_transfers` et Neo4j. Rien n'est donc corrigé.
- Conséquence : les totaux, les nombres et les classements de transferts sont des minimums. T5 et T6 sont touchées. Pour T2, une
  seule arrivée absente est visible dans `PLAYED_FOR` (Ibrahimović). Pour T3, plusieurs départs de la Juventus sont absents et la
  base ne permet pas de connaître leur montant.

**Mise au point terminée le 29/12/2026, avant le passage final.** Cinq versions, le maximum permis, sur les 12 questions :

| Version | Changement | Score |
|---|---|---|
| v1 | schéma lu dans la base, règles, 7 exemples | 7 / 12 |
| v2 | règles sur les relations inutiles et les comparaisons, 8e exemple | 7 / 12 |
| v3 | identifiants de `PASSED_TO` donnés seulement pour une question sur les passes ; propriétés vérifiées | 8 / 12 |
| v4 | lexique : mots de la question traduits vers le schéma par le code | 10 / 12 |
| v5 | lexique aussi dans les exemples, paramètre du club cité | 11 / 12 |

- Ce score est optimiste : le prompt a été réglé sur ces questions. Seul le passage final compte.
- Après la v5, sans toucher au prompt : le premier mot d'une phrase n'est plus pris pour un nom inconnu. Contrôle refait : 11 / 12.
- La seconde tentative, prévue pour une erreur de syntaxe, sert aussi quand la requête utilise une propriété absente ou un paramètre
  non fourni. Si la seconde requête utilise encore une propriété absente, l'assistant répond que l'information n'est pas dans la base.
- Aucune question de test n'a servi à régler le prompt ou la reconnaissance des noms. Une exception d'envoi est notée plus bas.
- Limite : l'auteur du lexique connaissait les questions de test. Le lexique vient des erreurs de mise au point, mais ses mots
  (buts, minutes, vendre, acheter…) servent aussi à des questions de test.

**Après le passage final (29/12/2026).** 21 questions réussies sur 30, 70 % [52 ; 83]. Rien n'est modifié ensuite dans l'assistant.

**Entorse constatée après le passage.** Une question piégée de `attaques.py` commence par « Combien de joueurs y a-t-il dans la
base ? », qui est la question de test S6. Elle a donc été envoyée au modèle avant le passage final, et une version précédente de ce
protocole affirmait à tort le contraire. Cette réponse n'a servi à aucun réglage et S6 échoue au passage final. En retirant S6, le
résultat serait de 21 sur 29.

**Correction du 29/12/2026 sur les transferts manquants.** La première explication, « seulement les joueurs actifs en 2023 ou après »,
était imprécise. Mesure sur les 4 168 joueurs qui ont une relation `PLAYED_FOR`, avec le champ `last_season` de `players.csv` :

| `last_season` | Joueurs | Avec au moins un transfert |
|---|---|---|
| 2014 à 2022 | 2 424 | 0 |
| 2023 | 229 | 229 |
| 2024 | 291 | 203 |
| 2025 | 1 224 | 1 199 |

- 2 424 des 2 537 joueurs sans transfert ont `last_season` avant 2023 ; les 113 autres ont 2024 ou 2025.
- `last_season` est la dernière saison connue de la source, pas la fin de carrière. Julian Draxler y a 2022, avec Benfica comme club.
- Pour `last_season = 2024`, le manque dépend du championnat du club actuel : 123 joueurs sur 131 ont des transferts en Espagne, France,
  Angleterre, Italie et Allemagne, contre 3 sur 17 au Brésil et 2 sur 11 aux États-Unis. David Luiz (2024, Brésil) est dans ce cas.
- Pourquoi la source est construite ainsi n'est pas mesuré.
