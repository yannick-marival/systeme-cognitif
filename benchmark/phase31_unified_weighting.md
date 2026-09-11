# Phase 31 — Protocole de pondération unifiée : test de H1

## 1. Rapport de lecture initial

| Question | Réponse |
|---|---|
| Où sont les 33 FP GitHub↔GitHub de la Phase 29 ? | **Non récupérables.** `C:\tmp\p29_*.json` n'existe plus (nouvelle session). |
| Où sont les 12 cas DILUTION de la Phase 30 ? | Même constat — non versionnés, disparus avec la session. |
| Où sont les 10 TP de contrôle ? | Idem. |
| Reconstruction fidèle possible ? | **NON, pas à l'identique.** L'un des trois documents pivots des FP originaux était `OpenClaw Ecosystem Digest 2026-09-07` — un digest quotidien daté. Une re-collecte aujourd'hui ne peut structurellement pas ramener le même document : GitHub search restitue un état vivant du dépôt, pas un instantané figé. |

**Décision prise** : plutôt que déclarer un blocage total, j'ai reconstitué une
**population nouvelle, par la même méthode** (mêmes 6 requêtes exactes de la
Phase 29, mêmes 3 plateformes), et je l'ai **versionnée immédiatement** dans
le dépôt — corrigeant pour l'avenir la lacune que la Phase 30 avait signalée.
Cette population **n'est pas identique** à celle des Phases 29/30 : c'est un
remplacement méthodologiquement comparable, pas une relecture à l'identique.
Toute généralisation issue de ce rapport porte cette réserve.

```
benchmark/phase30bis_corpus/phase31_corpus.json   (71 documents, SHA-256 50ba0806…)
```

## 2. Constitution et annotation

71 documents (github 30, youtube 30, hackernews 11), collectés avec les
requêtes exactes de la Phase 29. Familles GOLD par lecture des titres et du
contenu, **avant tout calcul de score** :

| Famille | n | Note |
|---|---:|---|
| ONBOARDING | 16 | intégration RH de nouveaux employés |
| SUPPORT | 8 | outillage/automatisation du support client |
| AUTOMATION | 8 | outils d'automatisation de workflow génériques |
| Singletons | 39 | un problème distinct par document |

**Correction appliquée, tirée de la Partie 1** : « Ask HN: Maintenance/support
heavy teams? » (méthodologie d'équipe technique) est classé **singleton**,
délibérément exclu de la famille SUPPORT — reproduire l'erreur d'annotation
que la Partie 1 vient de documenter aurait invalidé cette phase avant qu'elle
commence. Vérifié mécaniquement : `assert` dans le script de calcul.

`BASELINE_REPRODUCTION = EXACT` — le score `J` de ce rapport est obtenu par
**appel direct** de `agents.evidence_engine.relevance()` (lecture seule,
aucune réimplémentation), donc la divergence avec la production est nulle par
construction.

## 3. Population obtenue vs population attendue

| Groupe | Attendu (Phase 29/30) | Obtenu (Phase 31) |
|---|---:|---:|
| FP GitHub↔GitHub | 33 | **14** |
| FN DILUTION | 12 | **16** |
| TP contrôle | 10 | **9** |

Les trois groupes existent et sont de taille comparable, sans être identiques.
`n = 2485` paires évaluées au total (TP=9, FN=167, FP=16, TN=2293).

## 4. Poids testés

**Point de vigilance explicitement respecté** : `w_t` est calculé sur les
**71 documents du corpus entier** (3254 radicaux distincts), **jamais** sur
les 14+16+9 = 39 cas de diagnostic. Aucun des trois groupes n'a influencé le
calcul du poids qui va ensuite les évaluer.

- **Variante IDF** : `w_t = log(N / df(t))`, `N=71`, `df` mesurée sur le
  corpus entier.
- **Variante masque** : liste externe de ~150 mots-outils anglais standard
  (articles, verbes auxiliaires, mots de liaison), **non dérivée de ce
  corpus** — une liste générique indépendante, comme en Phase 25.

## 5. Table des résultats

| Groupe | n | J moyen | J_w (IDF) | J_w (masque) |
|---|---:|---:|---:|---:|
| FP GitHub↔GitHub | 14 | 0.2207 | 0.1769 | 0.2122 |
| FN DILUTION | 16 | 0.0662 | 0.0393 | 0.0561 |
| TP contrôle | 9 | 0.1398 | 0.0915 | 0.1168 |

**Changement de verdict sous le seuil actuel (0.12), inchangé pendant cette
phase** :

| | IDF | Masque |
|---|---:|---:|
| FP corrigés (accepté → rejeté) | 9/14 = **64 %** | 5/14 = **36 %** |
| FN DILUTION corrigés (rejeté → accepté) | 0/16 = **0 %** | 0/16 = **0 %** |
| TP régressés (accepté → rejeté) | 9/9 = **100 %** | 5/9 = **56 %** |

## 6. Critères de falsification — fixés avant lecture, appliqués tels quels

```
H1 falsifiée si :  FP corrigés < 50 %  OU  TP régressés > 20 %
H1 répliquée si :  FP corrigés >= 50 % ET TP régressés <= 20 %
```

| Variante | FP corrigés | TP régressés | Verdict |
|---|---:|---:|---|
| IDF | 64 % (≥ 50 % ✓) | **100 %** (≫ 20 % ✗) | **FALSIFIÉE** |
| Masque | 36 % (< 50 % ✗) | **56 %** (≫ 20 % ✗) | **FALSIFIÉE** |

Les deux variantes échouent, chacune sur au moins un des deux critères, la
variante IDF échouant massivement sur le critère de non-régression.

## 7. Le fait le plus important n'est pas dans le tableau de falsification

**0 % de FN DILUTION corrigés, dans les deux variantes.** La pondération ne
récupère strictement **aucun** des seize faux négatifs à signal dilué qu'elle
était censée réparer. Même en ignorant la casse des vrais positifs, H1 échoue
sur son propre objectif déclaré.

## 8. Mécanisme — pourquoi les deux variantes échouent

Exemple réel, TP « Your First Employee Onboarding Checklist » ↔ « Best
Employee Onboarding Process for Small Businesses » (I=38, U=275, J=0.1382) :

```
IDF moyen des mots PARTAGÉS      : 1.830
IDF moyen des mots NON-partagés  : 3.074
```

Sur un corpus de 71 documents dont **39 sont des singletons** (un problème
distinct chacun), le vocabulaire propre à un seul document est structurellement
plus rare — donc plus fortement pondéré par l'IDF — que le vocabulaire partagé
entre deux documents. La pondération IDF **gonfle le dénominateur plus qu'elle
n'allège le numérateur**, pour à peu près toutes les paires, TP compris. Ce
n'est pas un défaut d'exécution : c'est une propriété structurelle de l'IDF
sur un corpus dominé par des problèmes uniques — exactement la forme du corpus
que ce projet collecte.

## 9. Verdict

```
H1 = FALSIFIÉE
```

Les deux critères pré-enregistrés désignent la même conclusion par deux
chemins différents : la variante IDF corrige la majorité des faux positifs
mais détruit l'intégralité des vrais positifs de contrôle ; la variante par
masque ne corrige même pas la majorité des faux positifs. Aucune des deux ne
récupère un seul faux négatif dilué.

**H0 n'est pas simplement retenue par défaut — elle est positivement
soutenue** : les deux phénomènes (FP par vocabulaire générique, FN par
dilution) ne partagent pas de remède commun. Une pondération qui atténue l'un
ne répare pas l'autre et dégrade le comportement déjà correct.

## 10. Retour vers le protocole de Phase 30

Aucune des deux options du protocole de Phase 30 n'était déjà justifiée pour
la majorité des 22 échecs inter-sources corrigés (61 % de « concept partagé
mais dilué »). Cette phase ferme la troisième voie qui semblait la plus
directement actionnable : **la pondération lexicale, sous ses deux formes les
plus simples, ne suffit pas davantage.**

Ce que cette phase ne permet toujours pas de conclure : si une pondération
plus élaborée (TF-IDF avec lissage, pondération apprise plutôt que fixée,
poids par position dans le document) échouerait de la même manière. Ce n'est
pas testé ici, et je ne le suppose pas résolu.

## Limites

- **Population non identique** aux Phases 29/30 (§1) — c'est la limite
  dominante de ce rapport.
- 9 TP et 14-16 cas par groupe : les taux reposent sur de petits effectifs,
  chaque cas individuel pèse 6 à 11 points de pourcentage.
- Le mécanisme décrit en §8 est démontré sur un exemple, pas prouvé
  formellement pour tous les cas — mais il est cohérent avec l'effondrement
  uniforme observé sur les trois groupes.
- Annotation GOLD par le même évaluateur que les phases précédentes.
- Seule une IDF classique et un masque binaire ont été testés ; l'espace des
  pondérations possibles est plus large.

## Intégrité

```
PRODUCTION_CHANGED     = false
THRESHOLD_CHANGED      = false
STOPWORDS_CHANGED      = false
CLUSTERING_CHANGED     = false
SEMANTIC_BACKEND_ADDED = false
DEPENDENCIES_CHANGED   = false
GOLD_STANDARD_MODIFIED = false   (Partie 1 : documenté, non appliqué)
```

58 empreintes SHA-256 (`agents/`, `agents/collectors/`, `run_pipeline.py`,
`api/`, `tests/`) vérifiées identiques avant et après. `relevance()` a été
**appelée**, jamais modifiée. Le seuil `MIN_RELEVANCE = 0.12` reste la
référence de verdict — il n'a pas été recalculé pour accommoder `J_w`, ce qui
est précisément ce qui a permis de mesurer que la pondération casse le
classement existant plutôt que de le corriger.

Données versionnées : `benchmark/phase30bis_corpus/` (corpus, groupes, scripts
de calcul), avec empreintes.

**STOP.** Aucune implémentation. Le retour vers le protocole de Phase 30
(Option 1 ou Option 2) est posé en fin de §10, sans trancher davantage.
