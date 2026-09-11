# PHASE 35 — H3 AGRÉGATION FAMILIALE

## 1. Question scientifique

Lorsque le signal pertinent est distribué sur plusieurs partenaires
indépendants, l'agrégation familiale permet-elle de récupérer des convergences
que la comparaison paire-à-paire ne détecte pas ?

## 2. Hypothèse testée

H3 : le signal de convergence peut devenir détectable en agrégeant plusieurs
partenaires apparentés, alors qu'aucune paire isolée ne franchit le seuil.

Opérationnalisée par le pré-enregistrement gelé
(`benchmark/phase35_preregistration.md`), rédigé **avant tout calcul** :

```
O_agg   = |W(pivot) ∩ ⋃W(partenaires)| / |W(pivot)|
θ_O_agg = θ_O = 0.2528735632          (dérivé, non choisi)
H3 falsifiée si : récupérés < 50 %  OU  TP régressés > 20 %  OU  sanité > 15 %
```

**La Partie 2 de la Phase 33 n'existe pas.** Recherche exhaustive : ses en-têtes
s'arrêtent à l'Étape 3 de la Partie 1, le rapport déclare trois fois « Partie 2
non exécutée », et `O_agg` n'est défini nulle part (3 occurrences, toutes le
désignant comme inexistant ou futur). Ce qui **était** spécifié
(`phase34_cycle_closure.md:105-110`) a été repris tel quel : sélection sans
GOLD, seuil gelé sur la non-régression des TP, groupe de sanité obligatoire.
Les deux éléments manquants ont été fixés par moi, après consultation du
propriétaire qui a laissé le choix ouvert, et gelés par écrit avant mesure.

## 3. Population

3 familles de la Phase 34A, sélectionnées sans GOLD (critère mécanique
≥4 mots partagés + contrôle de plausibilité par titre) :

| Famille | Pivot | Mots | Partenaires | Plateformes |
|---|---|---:|---:|---|
| A_code_review | Ask HN: What's your team's code review process? | 15 | 10 | hackernews, youtube |
| B_timezone_scheduling | Show HN: Simple time zone converter | 85 | 9 | hackernews, youtube |
| C_expense_reports | Ask HN: Best expense reporting app | 22 | 9 | youtube |

## 4. Protocole

```
Niveau A : pour chaque paire (pivot, partenaire_i), O >= θ_O ?
Niveau B : O_agg(pivot, famille entière) >= θ_O_agg ?
Sanité   : famille de contrôle de MÊME TAILLE, documents d'AUTRES thèmes,
           tirage déterministe. Faux positif si O_agg >= θ_O_agg.
```

Aucune autre variable modifiée : mêmes documents, même `content_words()`, même
stemming, même seuil.

## 5. Seuil

`θ_O_agg = 0.2528735632`, **dérivé et non calibré**. Vérifications numériques :

```
O_agg se réduit exactement à O pour un partenaire unique : 25/28 paires vérifiées
non-régression des TP sous ce seuil : 9/9 conservés, régression = 0 %
```

Le seuil n'a donc aucun degré de liberté, et n'a jamais été ajusté sur A/B/C.

## 6. Résultats quantitatifs

**Niveau A — baseline paire-à-paire**

| Famille | Partenaires | O max | O médian | Détectés | Verdict |
|---|---:|---:|---:|---:|---|
| A_code_review | 10 | 0.5333 | 0.3333 | **10/10** | DÉTECTÉ |
| B_timezone_scheduling | 9 | 0.3860 | 0.2588 | **5/9** | DÉTECTÉ |
| C_expense_reports | 9 | 0.4545 | 0.2727 | **7/9** | DÉTECTÉ |

**Niveau B — agrégation**

| Famille | \|pivot\| | \|union\| | O_agg | Verdict | Récupérée |
|---|---:|---:|---:|---|---|
| A_code_review | 15 | 688 | 0.6667 | DÉTECTÉ | n/a |
| B_timezone_scheduling | 85 | 703 | 0.6941 | DÉTECTÉ | n/a |
| C_expense_reports | 22 | 583 | 0.6364 | DÉTECTÉ | n/a |

**Métriques**

```
familles testées                 : 3
familles en échec au Niveau A    : 0
FN baseline récupérables         : 0
familles récupérées au Niveau B  : 0
taux de récupération             : N/A — dénominateur vide
régression TP                    : 0 %   (9/9 conservés)
faux positifs de sanité          : 100 % (3/3)
documents par famille            : 10, 9, 9
diversité des sources            : A et B bi-plateforme, C mono-plateforme (youtube)
```

## 7. Sanity check

| Pivot | Taille contrôle | O_agg vraie famille | O_agg contrôle | Verdict |
|---|---:|---:|---:|---|
| A_code_review | 10 | 0.6667 | **0.8000** | FAUX POSITIF |
| B_timezone_scheduling | 9 | 0.6941 | 0.4471 | FAUX POSITIF |
| C_expense_reports | 9 | 0.6364 | 0.4545 | FAUX POSITIF |

```
taux de faux positifs de sanité : 3/3 = 100 %   (seuil de falsification : 15 %)
```

**Pour A, la famille de contrôle obtient un score SUPÉRIEUR à la vraie
famille** (0.80 contre 0.667). Ses membres sont des tickets GitHub sans aucun
rapport : *« memory: relink the durable rules… »*, *« [Task]: Add Recall
Calendar V1 management UI »*.

## 8. Analyse qualitative

Aucun cas n'a été récupéré par H3 — il n'y a donc aucun cas de récupération à
analyser. L'analyse porte sur ce qui a effectivement été observé.

**Le mécanisme d'échec de la sanité.** `O_agg` n'a aucune pénalité de taille.
L'union de 9-10 documents quelconques atteint 1600 à 2200 mots de contenu. Un
pivot de 15 mots est alors couvert à 80 % par pur recouvrement d'anglais
courant. Le score ne mesure plus une convergence : il mesure la taille de
l'union.

C'est le prolongement direct du défaut identifié en Phase 24 (documents longs
rapprochés par du vocabulaire générique), transposé à l'échelle de la famille —
et amplifié, puisque l'union croît linéairement avec le nombre de partenaires
alors que le seuil reste fixe.

**Pourquoi le dénominateur de récupération est vide.** Le critère de sélection
de la Phase 34A exigeait ≥4 mots de contenu partagés avec le pivot. Or franchir
`θ_O` demande `0.2529 × |pivot|` mots :

```
A_code_review          pivot = 15 mots -> 3.8 mots partagés suffisent
C_expense_reports      pivot = 22 mots -> 5.6 mots partagés suffisent
B_timezone_scheduling  pivot = 85 mots -> 21.5 mots partagés nécessaires
```

Pour A et C, **le critère de sélection « ≥4 mots partagés » garantit presque
mécaniquement le franchissement du seuil**. La construction du corpus a imposé
la détectabilité paire-à-paire qu'H3 avait précisément pour but de contourner.
Ce n'est pas une faute de la Phase 34A — son objectif était de fournir des
structures multi-partenaires, pas des cas non détectables — mais c'en est la
conséquence directe, découverte ici.

## 9. Analyse des échecs

**Aucune famille non récupérée**, puisqu'aucune n'avait besoin de l'être. La
question « pourquoi telle famille échoue-t-elle » ne se pose pas sur cette
population.

L'échec porté par cette phase est celui du **groupe de sanité**, et sa cause est
établie : absence de pénalité de taille dans `O_agg`. Ce n'est pas
`CAUSE NON DÉTERMINÉE` — le mécanisme est mesuré et reproductible.

## 10. Concentration / dépendance aux pivots

Le problème `ARTEFACT_PIVOT` de la Phase 33 **est résolu sur le plan
structurel** : 3 pivots indépendants, 3 thèmes distincts, 28 partenaires au
total, deux familles bi-plateforme. Aucun résultat ne repose sur un document
unique.

Mais la résolution est sans effet ici : les trois familles se comportent de la
même façon (détectées au Niveau A, faux positif de sanité), donc la diversité
obtenue ne départage rien.

Réserve : `C_expense_reports` est **mono-plateforme** (9 partenaires YouTube).
Elle ne teste pas la convergence inter-sources.

## 11. Comparaison baseline paire-à-paire vs agrégation

```
Niveau A : 22 des 28 paires franchissent θ_O individuellement (79 %)
           3 familles sur 3 détectées
Niveau B : 3 familles sur 3 détectées, O_agg = 0.64 à 0.69
Apport de l'agrégation : 0 famille récupérée
Coût de l'agrégation   : 100 % de faux positifs sur les familles de contrôle
```

L'agrégation n'ajoute aucune détection et détruit la capacité de discrimination.

## 12. Critère de décision

Critère pré-enregistré, appliqué sans modification :

| Condition | Mesure | Déclenchée ? |
|---|---|---|
| récupérés < 50 % | N/A — dénominateur vide | **non évaluable** |
| TP régressés > 20 % | 0 % | non |
| sanité > 15 % | **100 %** | **OUI** |

## 13. Verdict H3

```
H3 FALSIFIÉE
```

Sur le **critère de sanité uniquement**, mesuré, valide et concluant : 100 %
de faux positifs contre un seuil de falsification de 15 %.

**Le critère de récupération n'a pas pu être évalué** — dénominateur vide, pour
une raison structurelle documentée en §8. Il ne contribue en rien au verdict, ni
dans un sens ni dans l'autre. Je ne le transforme pas en falsification, et je ne
m'en sers pas non plus pour amortir celle qui est établie.

Ce qui est falsifié est **`O_agg` telle que pré-enregistrée** — la couverture du
pivot par l'union de la famille. Une formule d'agrégation comportant une
pénalité de taille serait une hypothèse différente, non testée ici.

## 14. Ce que le résultat permet d'affirmer

1. `O_agg` sans pénalité de taille est **inutilisable comme mécanisme de
   détection** : sur trois familles de contrôle sans rapport thématique, elle
   dépasse le seuil trois fois sur trois, et une fois avec un score supérieur à
   celui de la vraie famille.
2. Le défaut est **mécanique et prévisible** : l'union croît avec le nombre de
   partenaires, le seuil ne bouge pas.
3. Le seuil hérité `θ_O`, calibré pour une comparaison paire-à-paire, **ne
   transfère pas** à l'échelle familiale. Sa validité était bornée à un régime
   qui n'a pas été respecté par l'agrégation.
4. Le corpus de la Phase 34A **ne contient pas** le phénomène qu'H3 visait :
   son critère de sélection impose la détectabilité paire-à-paire.

## 15. Ce que le résultat ne permet PAS d'affirmer

1. Que l'agrégation familiale est en général inefficace. **Une seule
   opérationnalisation a été testée.**
2. Que le signal n'est pas distribué. La question posée par la Phase 33 reste
   sans réponse : aucune famille de ce corpus n'exigeait d'agrégation.
3. Que le problème n'est pas structurel. Cette phase falsifie une *formule*, pas
   une *classe d'hypothèses*.
4. Quoi que ce soit sur trois familles seulement, dont une mono-plateforme.
5. Que les résultats se généralisent : un seul corpus, un seul annotateur, un
   tirage de contrôle déterministe mais unique.

## 16. Conséquence pour l'hypothèse embeddings

**Aucune.** H3 et les embeddings portent sur des dimensions différentes —
structure/distribution du signal contre représentation/sémantique. L'échec d'une
formule d'agrégation lexicale n'apporte aucune information sur ce qu'une
représentation vectorielle capterait ou non.

En particulier, cette phase **ne justifie pas** de passer aux embeddings : elle
n'a pas montré que le vocabulaire manque, elle a montré qu'une formule ne
discrimine pas. Ce sont deux constats sans recouvrement.

## 17. Prochaine question scientifique recommandée

La question de la Phase 33 reste **ouverte et non testée** : elle demande un
corpus contenant des familles où *aucune* paire ne franchit le seuil. Le critère
de sélection à employer serait l'inverse de celui de la Phase 34A — retenir les
partenaires **en dessous** du seuil paire-à-paire, ce qui exige de connaître le
seuil au moment de la sélection sans connaître les labels.

Formulé en question, sans proposition d'implémentation :

> Peut-on constituer, sans fuite de GOLD, un corpus de familles dont aucune
> paire n'est individuellement détectable — et une formule d'agrégation dont le
> comportement sur familles de contrôle reste discriminant ?

Tant que ces deux conditions ne sont pas réunies simultanément, H3 ne peut être
ni confirmée ni falsifiée sur sa dimension de récupération.

## Intégrité

```
PRODUCTION_CHANGED     = false
THRESHOLD_CHANGED      = false
CLUSTERING_CHANGED     = false
TESTS_CHANGED          = false
FIXTURES_CHANGED       = false
DEPENDENCIES_CHANGED   = false
MEMORY_CHANGED         = false
```

58 empreintes SHA-256 (`agents/`, `agents/collectors/`, `api/`, `tests/`,
`run_pipeline.py`) identiques avant et après. Seuils de production vérifiés
inchangés : `MIN_RELEVANCE=0.12`, `MIN_SHARED_CONTENT_WORDS=2`,
`MIN_PROBLEM_COVERAGE=0.30`, 170 stopwords. `pytest` non exécuté (effet de bord
sur `memory/`). Toute la logique expérimentale est restée hors production.

Fichiers créés : `phase35_preregistration.md` (gelé avant mesure), ce rapport.
