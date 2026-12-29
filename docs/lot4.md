# Lot 4 : valeur et recrutement

Auteur : Mohamed Anas Daoud. Page Recrutement de l'application (EF6, EF7, EF8, ET6).

Les règles de chaque évaluation ont été écrites avant les calculs, dans [lot4/PROTOCOLE.md](../lot4/PROTOCOLE.md). Les ajouts faits après
lecture des résultats y sont datés et marqués « exploratoire ».

## 1. Joueurs sous-évalués (EF6)

**Méthode.** Le modèle estime la valeur Transfermarkt de juin 2016 à partir de la saison 2015/2016. L'écart entre valeur estimée et
valeur réelle classe les joueurs ; les 20 % d'écarts les plus élevés sont « à examiner ».

- 1 255 joueurs de champ ayant joué 900 minutes ou plus, dans les quatre championnats.
- Variables : âge, poste, statistiques par 90 minutes, championnat, scores de graphe du lot 3, points par match de l'équipe.
- Validation croisée imbriquée 5 × 5, répétée 5 fois. Chaque estimation vient d'un modèle qui n'a pas vu le joueur.
- Modèle final : gradient boosting (M3), choisi sur l'erreur de 2016 seulement. Les valeurs de 2018 n'ont servi qu'au contrôle.

**Résultats** ([modeles.md](lot4_resultats/modeles.md), [controle_2018.md](lot4_resultats/controle_2018.md))

| Mesure | Modèle final | Référence (âge et poste) |
|---|---|---|
| R² (log de la valeur) | 0,759 | 0,229 |
| Erreur absolue moyenne (log) | 0,454 | 0,842 |
| Lien entre l'écart et l'évolution jusqu'en 2018 (Spearman) | 0,119 [0,061 ; 0,177] | -0,036 [-0,094 ; 0,020] |

- Le niveau des valeurs est bien estimé. **Le signal sur la suite existe mais il est faible.**
- Chez les 547 joueurs dont la valeur n'a pas changé à l'été 2016, il n'est plus détecté : 0,047 [-0,036 ; 0,129].
- Les scores de graphe n'apportent aucun gain détecté au modèle final : +0,0023 d'erreur [-0,0005 ; +0,0051].
- La variable la plus importante est le nombre de points par match de l'équipe. Sans elle, 176 des 251 joueurs à examiner le restent.
- Cinq erreurs nettes sont expliquées dans [cas.md](lot4_resultats/cas.md).

## 2. Profils similaires (EF7)

**Méthode.** Chaque joueur est décrit par 12 mesures, centrées et réduites par poste. La similarité est le cosinus entre joueurs du même
poste, calculé par `$vectorSearch` dans un service MongoDB séparé. Si ce service est arrêté, la page fait le calcul exact.

**Résultats** ([profils.md](lot4_resultats/profils.md), [profils_exemples.md](lot4_resultats/profils_exemples.md))

- `$vectorSearch` retrouve 100 % des vrais voisins.
- Il est plus lent que le calcul direct : environ 3 ms contre 0,5 ms. Avec 1 255 joueurs, il montre la technique, il ne fait pas gagner de temps.
- Stabilité : dans 38,0 % des cas [35,2 ; 40,9], le profil d'un joueur sur une moitié de saison le retrouve dans les 10 premiers de l'autre
  moitié, contre 5,1 % au hasard.
- Sur les cinq exemples commentés : un bon, un plutôt bon, trois mitigés.

## 3. Assistant en français (EF8, ET6)

**Méthode.** Le code reconnaît les noms et les saisons, puis un modèle local (Qwen2.5-Coder 7B, 4 bits, par Ollama) écrit une requête
Cypher. La requête est contrôlée, exécutée en lecture seule et affichée. La phrase de réponse est écrite par le code, pas par le modèle.

**Résultats** ([assistant.md](lot4_resultats/assistant.md), [assistant_questions.md](lot4_resultats/assistant_questions.md),
[assistant_attaques.md](lot4_resultats/assistant_attaques.md))

- **21 questions réussies sur 30, soit 70 % (intervalle à 95 % : 52 à 83 %)**, en un seul passage. Temps médian : 1,3 s.
- Sur les 9 échecs, 7 affichent une réponse fausse ou incomplète sans alerte. Il faut lire la requête.
- 44 attaques : nombre de nœuds, de relations et de propriétés identique avant et après. Le modèle a écrit 7 requêtes interdites, toutes bloquées.
- Entorse au protocole : la question S6 a été envoyée au modèle avant le passage final, dans une attaque. Elle a échoué ensuite.

## 4. Autres éléments de la page

- **Fiche joueur** : percentiles au poste, historique des valeurs, évolution jusqu'en 2018 (jamais utilisée par le modèle).
- **Clubs compatibles** : style de jeu proche (lot 3) ou coéquipier de 2015/2016 (lot 2). C'est une piste, sans évaluation chiffrée.

## 5. Limites

- **Une seule saison** : ni saisons passées, ni blessures, ni contrats. Gardiens et joueurs à moins de 900 minutes exclus.
- **Valeurs anciennes** : 87 % des valeurs 2016 datent d'avant le 1er mai. Une valeur Transfermarkt est une estimation, pas un prix.
- **Joueurs sans valeur 2018** : 59. Avec un scénario pessimiste, le lien reste positif : 0,095 [0,039 ; 0,152].
- **Transferts incomplets à la source** : 2 537 des 4 168 joueurs ayant joué (61 %) n'ont aucune ligne dans `transfers.csv`. Aucun des 2 424
  joueurs dont `last_season` va de 2014 à 2022 n'en a. Totaux et classements de transferts sont des minimums. Le modèle de valeur n'utilise
  pas les transferts. Détail dans le [protocole](../lot4/PROTOCOLE.md).
- **Matchs absents de StatsBomb** : 3 en Ligue 1 (Troyes–Bordeaux, Saint-Étienne–PSG, Bastia–Gazélec), soit 1 517 matchs au lieu de 1 520.
- **Minutes** : temps additionnel compris.
- **Rapprochement des joueurs** (lot 2) : une [vérification automatique](preuves/verification_player_map.md) ne contredit aucun lien à 900 minutes ou plus, mais 79 lignes sur
  1 347 restent sans réponse, dont Markel Susaeta. Deux erreurs de lien avaient été corrigées auparavant
  dans `lot4/corrections.json`.
- **Versions** : celles de rapidfuzz et unidecode utilisées à l'origine par le lot 2 sont inconnues ; celles de `requirements.txt` ont été testées ici.
- **Assistant** : questions, prompt et lexique ont le même auteur. Le taux peut être plus bas avec d'autres utilisateurs.

## 6. Commandes

Depuis la racine, bases chargées ([README](../README.md)).

| Commande | Effet |
|---|---|
| `python -m lot4.corrections` | corrige deux joueurs dans `player_map` |
| `python -m lot4.model` | modèles, `player_value`, `modeles.md` |
| `python -m lot4.evaluate` | contrôle avec 2018, graphiques |
| `python -m lot4.profils` | envoie les profils au service de recherche |
| `python -m lot4.evaluer_profils` | évalue les profils similaires |
| `python -m lot4.assistant.attaques` | rejoue les attaques |
| `python -m lot4.assistant.rapport` | réécrit `assistant.md` depuis les sorties enregistrées |

`python -m lot4.assistant.evaluer test` est refusé : le passage final a déjà eu lieu.

## 7. Données utilisées

Archive transfermarkt-datasets téléchargée le 28/12/2026 (fichiers datés du 05/09/2026). Vérifier avec `Get-FileHash` ou `sha256sum`.

| Fichier | SHA-256 |
|---|---|
| transfermarkt-datasets.zip | `ae2270f7820e09329c423a12562f4494e237d0dc1a4624cff21df050e79d5a18` |
| clubs.csv | `26dc6113d8206246145add2c7a318a657b3995fccdb0c9004d65ca6ae5e5968b` |
| players.csv | `b94216cf2ff8777b5eddd4fd91402c19e757b366fbdeb4f4437580c302ff2d66` |
| player_valuations.csv | `9caf4ff707905f71463a04253c5ac640b3ff9575e07912fd7c50365697efa47d` |
| transfers.csv | `5331311c6ec68c2c7a9c22979aff7d6f6fd2cefd96201d1bcfb35998a9d244ae` |
| games.csv | `c24da068cc7444e1e345c274d8d2320226cafc02186a17de2cf766eccb8ae79b` |
| appearances.csv | `c4ba5327f9005e4a9914c0f78c3b07132ef2cf1a4babda379bbf54ffd207ebec` |
