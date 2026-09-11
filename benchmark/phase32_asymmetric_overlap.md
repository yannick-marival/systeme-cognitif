# Phase 32 — Coefficient de chevauchement asymétrique

## 1. Rapport de lecture

Le corpus versionné `benchmark/phase30bis_corpus/` est **intact et réutilisé
tel quel** — empreinte identique à celle de la Phase 31
(`phase31_corpus.json` : `50ba0806…`). Aucune reconstruction. Les groupes
TP (9), FP GitHub↔GitHub (14) et FN DILUTION (16) sont rechargés directement
depuis `phase31_groups.pkl`, sans divergence.

## 2. Calibration de θ_O — gelée avant tout calcul sur DILUTION/FP/sanité

Contrainte : le rappel des 9 TP sous `O` doit rester égal au rappel actuel
sous `J` (100 %, par définition du groupe).

```
valeurs de O pour les 9 TP, triées :
0.2529  0.2667  0.2696  0.2734  0.2759  0.2772  0.3085  0.3298  0.3871
```

`θ_O` fixé à la **valeur la plus haute encore compatible avec 9/9 TP** —
c'est-à-dire le minimum de cette liste, la valeur la plus conservatrice :

```
θ_O = 0.2528735632  (minimum exact, pas la valeur arrondie 0.2529)
```

**Incident de calcul, corrigé avant tout résultat sur les autres groupes** :
un premier passage a utilisé le littéral arrondi `0.2529` comme seuil, ce qui
est *inférieur* à la valeur exacte `0.25287356…` et faisait apparaître à tort
1 TP sur 9 comme régressant. Recalculé avec la pleine précision : **0 TP
régresse**. Je le documente pour que l'erreur soit visible plutôt que
silencieusement absorbée.

## 3. Tableau des quatre groupes

| Groupe | n | J moyen | O moyen | Résultat sous θ_O |
|---|---:|---:|---:|---|
| TP contrôle | 9 | 0.1398 | 0.2934 | **0 régression (0 %)** |
| FP GitHub↔GitHub | 14 | 0.2207 | 0.3797 | **13/14 toujours acceptés (93 %)** |
| FN DILUTION | 16 | 0.0662 | 0.1787 | **3/16 corrigés (19 %)** |
| Sanité (court × long, familles distinctes) | 1189 | — | — | **64/1189 faux positifs (5.4 %)** |

La population de sanité est **l'énumération complète**, pas un échantillon
partiel : tous les couples (document court ≤ médiane du corpus [96 mots],
document long > médiane) dont les familles GOLD diffèrent — 36 courts × 35
longs, moins les rares paires de même famille. L'énumération complète élimine
tout risque de sélection biaisée dans un sens ou dans l'autre.
Versionné : `benchmark/phase30bis_corpus/phase32_sanity_pairs.json`
(empreinte `e6c9f944…`).

## 4. Critères de falsification — appliqués tels que fixés

```
H2 falsifiée si :  DILUTION corrigés < 50 %  OU  TP régressés > 20 %  OU  sanité > 15 %
```

| Critère | Résultat | Verdict |
|---|---:|---|
| DILUTION corrigés ≥ 50 % | **19 %** | **ÉCHEC** |
| TP régressés ≤ 20 % | 0 % | ok |
| Sanité ≤ 15 % | 5.4 % | ok |

```
H2 = FALSIFIÉE
```

**Sur un seul critère.** Ce n'est pas un échec généralisé comme celui de la
Phase 31 : le coefficient asymétrique préserve parfaitement les vrais
positifs (0 % de régression, contre 100 % et 56 % pour les deux variantes de
pondération) et ne matérialise l'hypothèse nulle H0 qu'à un taux modeste
(5.4 %, bien sous le seuil de 15 %). Il échoue simplement à corriger sa
cible principale : DILUTION.

## 5. Analyse qualitative

**Le cas représentatif franchit effectivement θ_O** :

```
« Ask HN: Good Employee Onboarding Tax Form... » (59 mots)
    ↔ « Your First Employee Onboarding Checklist... » (174 mots)
J = 0.0837 → O = 0.3051 ≥ θ_O = 0.2529 → CORRIGÉ
```

**Mais 13 des 16 DILUTION restent rejetés, et le mécanisme de cet échec est
clair une fois les données étalées** : treize de ces seize paires partagent
le même document court comme pivot (« Ask HN: Good Employee Onboarding... »,
59 mots), comparé à treize vidéos *différentes* sur l'intégration
d'employés. Le pivot partage 4 à 13 mots avec chacune — une fraction réelle
mais modeste (7 % à 22 %) de son propre vocabulaire, jamais assez pour
franchir `θ_O` avec une seule vidéo à la fois :

```
I=13  mn=59  O=0.2203  (le plus proche, encore -0.033 sous le seuil)
I=6   mn=59  O=0.1017  (le plus loin)
```

**Ce n'est pas la même défaillance que celle de `J`.** `O` corrige les cas où
le document court **lui-même** est fortement recouvert par un partenaire
donné (le signal est concentré sur une seule paire). Il ne corrige pas les
cas où le vocabulaire pertinent du document court est **fragmenté entre
plusieurs partenaires distincts** — chacun n'en couvrant qu'une part. C'est
une limite structurelle de toute comparaison **par paire** : le signal existe
au niveau de la famille (treize vidéos qui, ensemble, couvrent largement le
vocabulaire du pivot), pas au niveau d'aucune paire individuelle.

**Exemple adversarial construit pour matérialiser H0** — le plus fort de la
population de sanité :

```
« docs(workflow-lint): uses を1行で書く規律を... » (document technique, JP/EN mixte)
    ↔ « Enforce verified commits server-side: add required_signatures... »
O = 0.5882 (>= θ_O → FAUX POSITIF)     J = 0.0513 (correctement rejeté)
mots partagés : dependabot, exist, github, lint, main, onboard, readme, repo, sha, yml
```

Deux tickets GitHub sans rapport de sujet, rapprochés par du vocabulaire
d'infrastructure de dépôt (`readme`, `yml`, `dependabot`, `sha`) — présent
dans les deux parce que ce sont deux fichiers de configuration de dépôt, pas
parce qu'ils traitent du même problème. **H0 existe réellement**, démontré ici
sur un cas concret, mais à un taux global (5.4 %) qui ne suffit pas à
falsifier H2 sur ce seul critère.

**Réserve sur la population de sanité elle-même** : deux autres exemples
remontés (« Support bus routes… » ↔ « Product review roadmap: tickets… »)
partagent un vocabulaire de billetterie/réservation qui n'est pas entièrement
fortuit — ces deux tickets, bien que classés comme problèmes GitHub distincts
par construction du GOLD, relèvent d'un domaine produit adjacent (systèmes de
réservation). Le taux de 5.4 % inclut donc possiblement quelques faux
positifs de *ma propre annotation*, pas uniquement du moteur — je ne corrige
pas cette annotation ici, je le signale.

**Sur les FP GitHub↔GitHub** : un seul des quatorze est corrigé (« Refresh
compile runtime… », J=0.1287 → O=0.2328, repasse sous le seuil). Les treize
autres restent acceptés à tort — cohérent avec le fait que `O` cible la
dilution par asymétrie de longueur, alors que ces FP sont des documents
**longs des deux côtés**, où l'asymétrie n'est pas le moteur du problème (déjà
établi en Phase 29 : ce défaut vient du vocabulaire générique partagé entre
documents longs, pas d'un rapport de taille).

## 6. Protocole de Phase 33 — non applicable (voir §7)

## 7. Bilan des trois leviers fermés

```
Phase 30 (lexical/sémantique) : ni l'un ni l'autre ne couvrait la majorité
                                 des 22 échecs inter-sources corrigés (61 %
                                 de "concept partagé mais dilué").
Phase 31 (pondération token)  : H1 falsifiée sur les deux variantes ;
                                 0 % de DILUTION corrigé, régression massive
                                 des TP.
Phase 32 (forme du ratio)     : H2 falsifiée sur un seul critère ; 19 % de
                                 DILUTION corrigé, TP et sanité préservés.
```

**Ce que cela implique.** Le levier « forme du ratio » est le premier des
trois à ne PAS s'effondrer sur ses garde-fous (TP, sanité) — mais il
plafonne loin du seuil de correction attendu, et l'analyse qualitative
explique pourquoi : la comparaison **par paire** elle-même est la limite. Le
signal de treize des seize cas DILUTION existe seulement quand on regarde
**la famille de documents dans son ensemble**, pas quand on compare le pivot à
chaque partenaire un par un — quelle que soit la formule utilisée pour
comparer une paire.

Cela déplace la question d'un niveau : le problème n'est peut-être pas *quel
score* comparer, mais *ce qui est comparé*. Trois candidats émergent des
observations, présentés comme des pistes, pas des solutions :

- **Granularité de comparaison** : comparer un document à un **groupe**
  déjà constitué (par exemple, la réunion de tous les documents d'une même
  famille candidate) plutôt qu'à un seul document à la fois.
- **Représentation en amont** : la représentation actuelle (ensemble de
  radicaux) traite chaque document isolément ; le signal fragmenté entre
  treize documents n'existe dans aucune représentation individuelle.
- **Le clustering plutôt que le score de paire** : si le signal est de nature
  collective, c'est peut-être le mécanisme de regroupement — pas la mesure de
  similarité entre deux documents — qui doit porter la solution.

Aucune de ces pistes n'est testée ni implémentée ici.

## Limites

- Population reconstruite (Phase 30bis/31), pas celle d'origine des Phases
  29/30 — réserve déjà posée et reconduite ici.
- 9 TP, 14 FP, 16 DILUTION : petits effectifs, chaque cas pèse 6 à 11 points.
- Le taux de sanité (5.4 %) est mesuré sur une énumération complète de 1189
  paires — solide statistiquement — mais sa composition dépend de
  l'annotation GOLD des familles singleton, dont deux cas (§5) montrent une
  fragilité déjà signalée en Phase 24.
- `O` n'a été testé qu'avec un seuil calibré sur la contrainte de
  non-régression stricte ; un seuil légèrement supérieur pourrait changer le
  taux de sanité sans changer le verdict sur DILUTION (déjà sous 50 % avec la
  marge la plus généreuse testée).

## Intégrité

```
PRODUCTION_CHANGED     = false
THRESHOLD_CHANGED      = false  (theta_O n'existe que dans ce harness)
CLUSTERING_CHANGED     = false
SEMANTIC_BACKEND_ADDED = false
DEPENDENCIES_CHANGED   = false
```

58 empreintes SHA-256 (`agents/`, `agents/collectors/`, `run_pipeline.py`,
`api/`, `tests/`) identiques avant/après. `relevance()` non touchée ; `O` est
calculé par une fonction de harness séparée, en lecture seule sur
`content_words()`.

Données versionnées : `benchmark/phase30bis_corpus/phase32_sanity_pairs.json`
(empreinte `e6c9f944…`).

**STOP.** Aucune implémentation. Le retour de §7 identifie trois pistes de
granularité/représentation, à traiter comme décisions de phase séparée.
