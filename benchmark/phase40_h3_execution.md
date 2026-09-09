# PHASE 40 — EXÉCUTION H3 : RAPPORT EXPÉRIMENTAL COMPLET

Ce document est autonome. Il rend compte de l'exécution déjà réalisée et
gelée de la Phase 40 — il ne relance rien, ne corrige rien, ne réinterprète
rien. Chaque nombre cité a été recalculé de manière indépendante à partir des
artefacts bruts listés au §2 au moment de la rédaction de ce rapport, et non
recopié depuis un résumé antérieur.

## Question testée

> Le mécanisme H3, avec les règles et le seuil gelés avant l'expérience,
> sélectionne-t-il des convergences inter-sources réelles davantage qu'il ne
> sélectionne des contrôles ?

## Verdict, en une ligne

**`H3_VERDICT = NOT_SUPPORTED`** — le taux de sélection des contrôles (77.8%)
dépasse de plus de 5 fois le plafond de 15% du critère de falsification
pré-enregistré en Phase 35. Détail complet aux §7 et §9-11.

---

## 1. État initial

```
BENCHMARK_PRESENT                 = YES
BENCHMARK_HASH_MATCH              = YES
GOLD_PRESENT                      = YES
GOLD_ACCESS_BEFORE_SELECTION      = FORBIDDEN  (respecté — voir §5)
CONTROL_SET_PRESENT               = YES  (27 contrôles, embarqués dans le
                                          même fichier gelé que les familles)
THETA_O                           = 0.2528735632
BASELINE_INTACT                   = YES
RELEVANCE_ENGINE_INTACT           = YES
THRESHOLDS_INTACT                 = YES
PRODUCTION_INTACT                 = YES
NETWORK_COLLECTION                = FORBIDDEN  (respecté — aucune collecte
                                                 réseau exécutée dans cette
                                                 phase)
EMBEDDINGS                        = FORBIDDEN  (respecté)

H3_RUN_ID = H3RUN-20260908T191239Z-958330d1
```

## 2. Intégrité et provenance

### Fichiers sources (lecture seule)

```
benchmark/phase30bis_corpus/h3_benchmark_gold_free_v1.json   (benchmark gelé, Phase 39)
benchmark/phase39_corpus/phase39_gold_annotation.json        (GOLD, Phase 39)
benchmark/phase39_corpus/phase39_raw_collection.json         (246 documents collectés, Phase 39)
```

### Fichiers produits par la Phase 40 (lecture seule pour ce rapport)

```
benchmark/phase39_corpus/phase40_experimental_freeze.json    (état gelé avant sélection)
benchmark/phase39_corpus/phase40_raw_h3_output.json          (sortie brute H3, 27+27)
benchmark/phase39_corpus/phase40_raw_h3_output.sha           (empreinte de la sortie brute)
benchmark/phase39_corpus/phase40_joined_results.json         (jointure post-gel avec GOLD)
benchmark/phase39_corpus/phase40_artifact_sha_before.json    (empreintes avant expérience)
benchmark/phase39_corpus/phase40_engine_sha_before.json      (empreintes des 7 fichiers moteur, avant)
```

### SHA-256, mesurés au moment de la rédaction de ce rapport (pas recopiés)

| Artefact | SHA-256 |
|---|---|
| benchmark | `9d3fa7e2b496ecac8ef96bf22007837671f3397f487bc1b948e5a54f1281e5dd` |
| GOLD | `c574eebb561b940f650fb2510b964d08c47ba2e21fea3fa2743e7563d529b583` |
| raw_collection | `0fc40f61247319e1384df0978476d540e4464dfb4e12c506f360e20446ab8726` |
| sortie brute H3 | `8e56b688ecb23564abfc6041e8be73401cce1eb8c97d3ed6a354c41a2bd43db3` |

Le SHA du fichier GOLD a été calculé sur ses octets bruts **avant** que son
contenu soit chargé et parcouru pour la première fois — c'est un hachage de
fichier, pas une inspection sémantique. La première lecture effective des
étiquettes `TRUE_FAMILY`/`FALSE_FAMILY`/`UNCERTAIN` a eu lieu **après** le
calcul et l'enregistrement du SHA de la sortie H3 (§4), ce que la chronologie
des artefacts permet de vérifier : le fichier `phase40_raw_h3_output.sha` a
été écrit avant toute opération de lecture portant sur
`phase39_gold_annotation.json`.

Aucun fichier n'est déclaré « inspecté » dans ce rapport sans que son contenu
ait été effectivement rechargé pour produire les tables ci-dessous.

## 3. Gel expérimental

### Règle de sélection H3, reconstituée intégralement

**Origine historique** : `O_agg` a été pré-enregistré en Phase 35
(`benchmark/phase35_preregistration.md`, §1), comme généralisation directe de
la mesure d'overlap asymétrique `O` gelée en Phase 32 :

```
Phase 32 (gelé)  O      = |W(court) ∩ W(autre)|          / |W(court)|
Phase 35         O_agg  = |W(pivot) ∩ ⋃W(partenaires)|   / |W(pivot)|
```

`W(d)` = ensemble des mots de contenu du document `d`
(`content_words()` de `agents/evidence_engine.py`, importée en lecture seule,
jamais modifiée).

`⋃W(partenaires)` = union des ensembles de mots de contenu de tous les
autres documents de la famille, à l'exclusion du pivot lui-même.

**Seuil** : `θ_O_agg = θ_O = 0.2528735632`, hérité sans aucun degré de
liberté (Phase 35 §2 : la contrainte de non-régression des TP donne
`θ_O_agg = θ_O`, puisque `O_agg` se réduit exactement à `O` pour une famille
à un seul partenaire).

**Généralisation mécanique utilisée en Phase 40 pour les familles sans pivot
explicite** : les familles construites en Phase 39 ne désignent pas un pivot
unique (contrairement à celles de la Phase 35, où le pivot était le document
le plus court, identifié à la collecte). La règle suivante a été déclarée
**avant l'ouverture du GOLD**, dans le rapport de Phase 40 original :

> chaque document de la famille est testé comme pivot candidat, et la
> famille est sélectionnée si au moins un pivot franchit `θ_O_agg`.

Formellement, pour une famille `F = {d1, …, dn}` :

```
pour chaque p dans F :
    partenaires = F \ {p}
    O_agg(p) = |W(p) ∩ ⋃_{q dans partenaires} W(q)| / |W(p)|
max_O_agg(F) = max_p O_agg(p)
H3_selected(F) = (max_O_agg(F) >= θ_O_agg)
```

Appliquée **identiquement** aux 27 familles et aux 27 contrôles — aucune
variante de règle entre les deux populations.

## 4. Exécution H3 — sortie brute complète

Population : 27 familles candidates, 27 contrôles appariés (Phase 39). Champs
présents dans `phase40_raw_h3_output.json` pour chaque entrée :
`documents_considered`, `platforms_present`, `candidate_pairs`,
`pairwise_O_values`, `threshold`, `pairs_passing`/`pairs_rejected`,
`per_pivot_O_agg`, `best_pivot`, `max_O_agg`, `H3_selected`,
`selection_reason` (texte mécanique uniquement, jamais d'appréciation
qualitative — vérifié : aucune occurrence de « semble », « probable »,
« paraît » dans les 54 `selection_reason`).

### 4.1 — Les 27 familles (statut GOLD affiché ici pour lisibilité, mais
déterminé et gelé **avant** toute ouverture du GOLD — voir §5)

| Famille | Intention | n | Plateformes | max O_agg | Pivot retenu | Sélectionnée |
|---|---|---:|---|---:|---|:-:|
| H3F-01 | CONTRACT-REVIEW | 6 | github, youtube | 0.4151 | youtube_357e96dbe5bf | ✓ |
| H3F-02 | CONTRACT-REVIEW | 3 | github, youtube | 0.2564 | youtube_581e6eeb2c31 | ✓ |
| H3F-03 | CONTRACT-REVIEW | 4 | github, youtube | 0.4000 | youtube_ff3c3355e74b | ✓ |
| H3F-04 | CUSTOMER-FEEDBACK | 7 | github, youtube | 0.4536 | youtube_e9cdbace59ae | ✓ |
| H3F-05 | DATA-BACKUP | 6 | github, youtube | 0.5455 | youtube_11c496a405a0 | ✓ |
| H3F-06 | DOCUMENT-VERSIONING | 6 | github, youtube | 0.4603 | youtube_161d03c3bead | ✓ |
| H3F-07 | DOCUMENT-VERSIONING | 3 | github, youtube | 0.3864 | youtube_f5d4a7e1c25f | ✓ |
| H3F-08 | DOCUMENT-VERSIONING | 3 | github, youtube | 0.2645 | github_e4eb61cbed22 | ✓ |
| H3F-09 | INVENTORY-TRACKING | 6 | github, hackernews, youtube | 0.5079 | github_b6a0df809822 | ✓ |
| H3F-10 | INVENTORY-TRACKING | 3 | github, youtube | 0.3556 | youtube_af0d4bf3b584 | ✓ |
| **H3F-11** | **INVOICE-CHASING** | **3** | github, youtube | **0.2500** | youtube_185afed012da | **✗** |
| H3F-12 | MEETING-NOTES | 7 | github, youtube | 0.4167 | youtube_0210d68d4ffd | ✓ |
| H3F-13 | MEETING-NOTES | 4 | github, youtube | 0.3929 | youtube_5c505da6b550 | ✓ |
| H3F-14 | ONBOARDING-DOCS | 9 | github, youtube | 0.4565 | youtube_4480222c2467 | ✓ |
| H3F-15 | ONBOARDING-DOCS | 4 | github, youtube | 0.2796 | youtube_b85b7fdd2ac6 | ✓ |
| H3F-16 | PASSWORD-SHARING | 4 | hackernews, youtube | 0.3368 | youtube_feb99576b3ff | ✓ |
| H3F-17 | RESUME-SCREENING | 8 | github, youtube | 0.5210 | github_59edbf434ea9 | ✓ |
| H3F-18 | RESUME-SCREENING | 5 | github, youtube | 0.4595 | youtube_97aa40f3f22d | ✓ |
| H3F-19 | RETURNS-PROCESSING | 10 | github, youtube | 0.5474 | youtube_a7502f8dd91f | ✓ |
| **H3F-20** | **RETURNS-PROCESSING** | **4** | github, youtube | **0.2222** | youtube_11ef56bd1f23 | **✗** |
| H3F-21 | SHIFT-SCHEDULING | 6 | github, youtube | 0.5526 | youtube_23e0b265ef82 | ✓ |
| H3F-22 | SHIFT-SCHEDULING | 4 | github, youtube | 0.3590 | youtube_4f952dc5e67e | ✓ |
| H3F-23 | SOCIAL-SCHEDULING | 6 | github, hackernews, youtube | 0.4240 | hackernews_5666128a11f2 | ✓ |
| H3F-24 | SOCIAL-SCHEDULING | 3 | hackernews, youtube | 0.3438 | hackernews_daf92c6fb5d3 | ✓ |
| H3F-25 | SUPPORT-TICKETS | 9 | github, hackernews, youtube | 0.5556 | youtube_d8959d9716fb | ✓ |
| H3F-26 | VENDOR-COMPARISON | 4 | github, youtube | 0.3636 | github_2cdabd9c2b79 | ✓ |
| H3F-27 | VENDOR-COMPARISON | 5 | github, youtube | 0.3158 | youtube_e1588a1aac6f | ✓ |

**25/27 sélectionnées, 2/27 non sélectionnées** (`H3F-11`, `H3F-20`, mises en
évidence).

### 4.2 — Les 27 contrôles (aucun GOLD associé — les contrôles ne sont pas
annotés, ils servent de population de comparaison)

| Contrôle | Intention source (exclue) | n | Plateformes | max O_agg | Pivot retenu | Sélectionné |
|---|---|---:|---|---:|---|:-:|
| H3C-01 | CONTRACT-REVIEW | 6 | github, youtube | 0.4333 | youtube_0210d68d4ffd | ✓ |
| **H3C-02** | CONTRACT-REVIEW | 3 | github, youtube | **0.2500** | youtube_0210d68d4ffd | **✗** |
| H3C-03 | CONTRACT-REVIEW | 4 | github, youtube | 0.3000 | youtube_0210d68d4ffd | ✓ |
| H3C-04 | CUSTOMER-FEEDBACK | 7 | github, youtube | 0.4833 | youtube_0210d68d4ffd | ✓ |
| H3C-05 | DATA-BACKUP | 6 | github, youtube | 0.4833 | youtube_0210d68d4ffd | ✓ |
| H3C-06 | DOCUMENT-VERSIONING | 6 | github, youtube | 0.6333 | youtube_0210d68d4ffd | ✓ |
| **H3C-07** | DOCUMENT-VERSIONING | 3 | github, youtube | **0.1833** | youtube_0210d68d4ffd | **✗** |
| **H3C-08** | DOCUMENT-VERSIONING | 3 | github, youtube | **0.1833** | youtube_0210d68d4ffd | **✗** |
| H3C-09 | INVENTORY-TRACKING | 6 | github, hackernews, youtube | 0.4189 | hackernews_15f4360a99bb | ✓ |
| **H3C-10** | INVENTORY-TRACKING | 3 | github, youtube | **0.1833** | youtube_0210d68d4ffd | **✗** |
| **H3C-11** | INVOICE-CHASING | 3 | github, youtube | **0.1833** | youtube_0210d68d4ffd | **✗** |
| H3C-12 | MEETING-NOTES | 7 | github, youtube | 0.5263 | youtube_02c2e52c14b6 | ✓ |
| H3C-13 | MEETING-NOTES | 4 | github, youtube | 0.3158 | youtube_02c2e52c14b6 | ✓ |
| H3C-14 | ONBOARDING-DOCS | 9 | github, youtube | 0.6833 | youtube_0210d68d4ffd | ✓ |
| H3C-15 | ONBOARDING-DOCS | 4 | github, youtube | 0.3158 | youtube_02c2e52c14b6 | ✓ |
| H3C-16 | PASSWORD-SHARING | 4 | hackernews, youtube | 0.3108 | hackernews_15f4360a99bb | ✓ |
| H3C-17 | RESUME-SCREENING | 8 | github, youtube | 0.6333 | youtube_0210d68d4ffd | ✓ |
| H3C-18 | RESUME-SCREENING | 5 | github, youtube | 0.3684 | youtube_02c2e52c14b6 | ✓ |
| H3C-19 | RETURNS-PROCESSING | 10 | github, youtube | 0.7167 | youtube_0210d68d4ffd | ✓ |
| H3C-20 | RETURNS-PROCESSING | 4 | github, youtube | 0.3158 | youtube_02c2e52c14b6 | ✓ |
| H3C-21 | SHIFT-SCHEDULING | 6 | github, youtube | 0.4333 | youtube_0210d68d4ffd | ✓ |
| H3C-22 | SHIFT-SCHEDULING | 4 | github, youtube | 0.3158 | youtube_02c2e52c14b6 | ✓ |
| H3C-23 | SOCIAL-SCHEDULING | 6 | github, hackernews, youtube | 0.3947 | youtube_02c2e52c14b6 | ✓ |
| **H3C-24** | SOCIAL-SCHEDULING | 3 | hackernews, youtube | **0.2333** | youtube_0210d68d4ffd | **✗** |
| H3C-25 | SUPPORT-TICKETS | 9 | github, hackernews, youtube | 0.5833 | youtube_0210d68d4ffd | ✓ |
| H3C-26 | VENDOR-COMPARISON | 4 | github, youtube | 0.3158 | youtube_02c2e52c14b6 | ✓ |
| H3C-27 | VENDOR-COMPARISON | 5 | github, youtube | 0.3684 | youtube_02c2e52c14b6 | ✓ |

**21/27 sélectionnés, 6/27 non sélectionnés** (mis en évidence : `H3C-02,
07, 08, 10, 11, 24`).

Aucun résultat négatif n'a été retiré des tables ci-dessus.

## 5. Frontière GOLD

### AVANT ouverture du GOLD

Ce qui était connu et calculable sans le GOLD : les 27 familles et 27
contrôles gelés par la Phase 39 (documents, plateformes, `max_pairwise_O`),
la règle de sélection H3 déclarée au §3, le seuil `θ_O_agg`. La sélection
complète du §4 (25/27 familles, 21/27 contrôles, tous les `max_O_agg`, tous
les pivots retenus) a été produite **entièrement** à partir de ces éléments.

**Preuve chronologique** : le fichier `phase40_raw_h3_output.json` a été
écrit et son SHA-256 calculé et enregistré dans
`phase40_raw_h3_output.sha` (`8e56b688…`) **avant** toute opération
d'ouverture de `phase39_gold_annotation.json` dans le script d'exécution. Le
script qui produit la sortie H3 (§3-§4) n'importe et n'ouvre que
`h3_benchmark_gold_free_v1.json` et `phase39_raw_collection.json` — vérifié
en relisant son code source : aucune référence au fichier GOLD n'y figure.

### OUVERTURE DU GOLD

Le fichier `phase39_gold_annotation.json` a été ouvert et son contenu chargé
**après** l'écriture du SHA de la sortie H3 gelée. À partir de ce moment :

```
GOLD_ACCESS = ALLOWED
```

### APRÈS ouverture du GOLD

Uniquement la jointure `family_id → verdict GOLD` (§4.1, colonne
« Intention » ; §6 métriques), et l'analyse post-verdict (§9-11), qui
nécessitent toutes deux les étiquettes GOLD. **Aucune valeur du §4 n'a été
recalculée ni modifiée après cette ouverture.**

## 6. Métriques

Toutes les valeurs ci-dessous ont été recalculées indépendamment à partir de
`phase40_raw_h3_output.json` et `phase39_gold_annotation.json` au moment de
la rédaction de ce rapport, puis comparées aux valeurs communiquées. **Aucune
divergence n'a été trouvée** — les six métriques correspondent exactement.

### M1 — Family Recall

```
formule       : familles GOLD TRUE sélectionnées / familles GOLD TRUE
numérateur    : 6  {H3F-13, H3F-21, H3F-23, H3F-24, H3F-26, H3F-27}
dénominateur  : 7  {H3F-11, H3F-13, H3F-21, H3F-23, H3F-24, H3F-26, H3F-27}
M1 = 6/7 = 0.8571 = 85.7%
```

### M2 — Family Precision

```
formule           : familles sélectionnées ET GOLD TRUE / familles sélectionnées
sélectionnées     : 25
dont GOLD TRUE    : 6
dont GOLD UNCERTAIN : 4
dont GOLD FALSE   : 15
M2 (strict)       = 6/25  = 0.2400 = 24.0%
M2 (+UNCERTAIN)   = 10/25 = 0.4000 = 40.0%   (rapporté séparément, jamais fondu dans le strict)
```

### M3 — Control Selection Rate

```
formule       : contrôles sélectionnés / contrôles disponibles
numérateur    : 21
dénominateur  : 27
M3 = 21/27 = 0.7778 = 77.8%
```

### M4 — TRUE-vs-Control Lift

```
formule : (taux de sélection des familles GOLD TRUE) / (taux de sélection des contrôles)
        = M1 / M3
M4 = 0.8571 / 0.7778 = 1.1020
```
Dénominateur `M3` non nul → valeur définie (pas d'`UNDEFINED`).

### M5 — Inter-source Recall

```
familles GOLD TRUE multi-source : 7 / 7  (toutes, par construction — la
                                          Phase 39 a exigé >=2 plateformes
                                          pour CHAQUE famille du benchmark,
                                          sans exception)
numérateur    : 6  (les mêmes que M1)
dénominateur  : 7
M5 = 6/7 = 0.8571 = 85.7%
```
Identique numériquement à M1 dans ce benchmark précis, parce que la
population « TRUE multi-source » et la population « TRUE » coïncident
entièrement ici — ce n'est pas une coïncidence de calcul, c'est une
conséquence directe de la contrainte C2 appliquée à toutes les familles en
Phase 39.

### M6 — Pairwise Non-Detectability Compliance

```
familles conformes (aucune paire pairwise >= theta_O) : 27/27, toutes
parmi les 25 sélectionnées                             : 25/25 conformes
M6 = 25/25 = 100%
```
Résultat attendu et tautologique : la conformité pairwise a été garantie
**à la construction** du benchmark (filtre C4, Phase 39), et le calcul de
`O_agg` ne modifie ni ne recalcule aucune valeur pairwise. Mesuré ici comme
vérification de cohérence, pas comme résultat expérimental nouveau.

## 7. Critère de falsification

Reproduit **verbatim** depuis `benchmark/phase35_preregistration.md` §3,
gelé le 2026-09-07 — avant la construction de ce benchmark, avant cette
expérience :

```
H2 (Phase 32) : falsifiée si  corrigés < 50 %  OU  TP régressés > 20 %  OU  sanité > 15 %
H3 (Phase 35) : falsifiée si  récupérés < 50 % OU  TP régressés > 20 %  OU  sanité > 15 %
```

Application à la Phase 40, branche par branche :

```
récupérés     = M1 = 85.7%
              seuil : < 50% falsifie
              85.7% >= 50%  ->  CETTE BRANCHE NE FALSIFIE PAS

TP régressés  = SANS OBJET
              La population de récupération de la Phase 35 était définie
              comme « les familles dont AUCUN partenaire ne franchit θ_O
              individuellement ». Par construction du filtre C4 de la
              Phase 39, les 27 familles du benchmark satisfont TOUTES cette
              condition — il n'existe aucune paire pairwise déjà détectée
              (aucun "TP baseline") dans ce benchmark qui pourrait régresser
              sous l'effet de l'agrégation. Le dénominateur de cette branche
              est structurellement vide.

sanité        = M3 = 77.8%
              seuil : > 15% falsifie
              77.8% > 15%  (rapport 5.19x le seuil)  ->  CETTE BRANCHE FALSIFIE
```

Le critère est un OU : une seule branche franchie suffit à falsifier. La
branche « sanité » est franchie très largement.

```
H3_VERDICT = NOT_SUPPORTED
```

Aucun nouveau critère n'a été introduit pour produire ce verdict.

## 8. Analyse du mécanisme (post-verdict uniquement)

### Hypothèse testée quantitativement

> La taille de famille augmente mécaniquement la probabilité de franchir
> `O_agg`, indépendamment de toute convergence sémantique réelle.

### Tailles et sélection — familles

```
sélectionnées (25)     tailles = 3,3,3,3,3, 4,4,4,4,4,4, 5,5, 6,6,6,6,6,6, 7,7, 8, 9,9, 10
                       médiane = 5
non sélectionnées (2)  tailles = 3, 4
                       médiane = 3.5
```

### Tailles et sélection — contrôles

```
sélectionnés (21)      médiane = 6
non sélectionnés (6)   tailles = 3,3,3,3,3,3  (toutes de taille 3, sans exception)
                       médiane = 3.0
```

### O_agg moyen par taille, familles et contrôles combinés (54 entrées)

| Taille (n) | Effectif | O_agg moyen | min | max |
|---:|---:|---:|---:|---:|
| 3 | 12 | 0.2561 | 0.1833 | 0.3864 |
| 4 | 14 | 0.3246 | 0.2222 | 0.4000 |
| 5 | 4 | 0.3780 | 0.3158 | 0.4595 |
| 6 | 12 | 0.4752 | 0.3947 | 0.6333 |
| 7 | 4 | 0.4700 | 0.4167 | 0.5263 |
| 8 | 2 | 0.5772 | 0.5210 | 0.6333 |
| 9 | 4 | 0.5697 | 0.4565 | 0.6833 |
| 10 | 2 | 0.6320 | 0.5474 | 0.7167 |

La relation est quasi monotone croissante : `O_agg` moyen passe de 0.256 à
`n=3` à 0.632 à `n=10`, un facteur ×2.5, sans lien avec l'appartenance à une
famille GOLD TRUE, UNCERTAIN, FALSE, ou à un contrôle.

### Cas H3F-11 (seule famille GOLD TRUE non sélectionnée)

```
documents : github_e80e610e8ee8, youtube_185afed012da, youtube_7ccf302efaf8
taille    : 3 (la plus petite taille admise par le protocole)
pairwise_O_values :
   github|youtube_1   0.125000
   github|youtube_2   0.121951
   youtube_1|youtube_2 0.250000
per_pivot_O_agg :
   github_e80e610e8ee8    0.048544
   youtube_185afed012da   0.250000   <- meilleur pivot
   youtube_7ccf302efaf8   0.146341
max_O_agg = 0.250000  <  theta_O_agg = 0.2528735632   (écart : 0.0029)
```

Cette famille est notable pour deux raisons observables dans les données
elles-mêmes, sans recours à une explication externe : (1) sa taille est la
plus petite possible dans ce benchmark, ce qui limite mécaniquement la
taille de `⋃W(partenaires)` et donc la valeur atteignable de `O_agg`, en
cohérence directe avec la relation taille→O_agg mesurée ci-dessus ; (2) son
meilleur pivot manque le seuil de seulement 0.0029 — l'écart le plus faible
entre `max_O_agg` et `θ_O_agg` parmi toutes les 54 entrées non sélectionnées
et sélectionnées confondues (vérifié : la deuxième valeur la plus proche du
seuil côté non-sélectionné est `H3C-02` à 0.2500, un écart identique de
0.0029 — coïncidence numérique notable, sans qu'aucune conclusion causale ne
soit tirée ici au-delà de ce qui est observé).

## 9. Réplication du défaut d'O_agg

**Ce qui avait été observé en Phase 35** (`phase35_h3_family_aggregation.md`,
rapport gelé avant la Phase 39) : `O_agg` avait été testé sur 3 familles
issues du corpus de la Phase 34, avec un groupe de sanité construit par
tirage déterministe de familles témoins de même taille. Résultat : **100%
de faux positifs sur le groupe de sanité** — chaque famille témoin, sans
rapport sémantique avec son pivot, franchissait `θ_O_agg` aussi facilement
qu'une vraie famille. La cause identifiée dans ce rapport : `⋃W(partenaires)`
croît avec la taille de la famille, donc `O_agg` monte mécaniquement, quel
que soit le contenu réel des documents.

**Ce qui est observé de nouveau en Phase 40** : sur une population
entièrement nouvelle (27 familles + 27 contrôles, construits en Phase 39 à
partir de la provenance primaire — méthode entièrement différente de celle
de la Phase 34/35), le même mécanisme domine : `O_agg` moyen ×2.5 entre
`n=3` et `n=10` (§8), taux de sélection des contrôles à 77.8% (§6, M3), et
absence quasi totale de discrimination entre familles réelles et contrôles
de même taille (`M4 = 1.10`, un lift proche de 1 signifiant une
discrimination presque nulle).

**C'est une réplication**, pas une simple ressemblance : même mécanisme
causal (croissance de l'union avec la taille), même signature (le témoin
franchit le seuil presque aussi souvent que la vraie famille), sur deux
populations construites par deux méthodes indépendantes, à trois phases
d'écart.

### Distinction explicite : défaillance de H3 vs défaillance du mécanisme expérimental

- **`O_agg`, tel que formulé et opérationnalisé** (division par `|W(pivot)|`
  seul, sans normalisation par la taille de l'union), **est structurellement
  vulnérable à l'effet de taille** — c'est un défaut du mécanisme utilisé
  pour tester H3, démontré deux fois sur deux corpus différents.
- Cela ne permet pas de conclure que l'hypothèse H3 elle-même (« une
  convergence inter-source peut exister sans qu'aucune paire individuelle ne
  soit détectable ») est fausse — seulement que **cette opérationnalisation
  particulière** ne permet pas de la mesurer proprement : elle confond taille
  et signal.
- Le verdict officiel du protocole reste néanmoins celui produit par le
  critère pré-enregistré appliqué à `O_agg` tel qu'il a été gelé :
  `H3 = NOT_SUPPORTED`. Aucune correction du mécanisme n'a été appliquée
  pendant cette phase pour améliorer ce résultat.

## 10. Analyse des faux positifs

```
familles sélectionnées                         : 25 / 27
dont GOLD FALSE parmi les sélectionnées         : 15
dont GOLD UNCERTAIN parmi les sélectionnées     : 4
dont GOLD TRUE parmi les sélectionnées          : 6
proportion de faux positifs stricts (FALSE/total sélectionné) : 15/25 = 60.0%
```

Caractéristique commune, mesurée sur l'ensemble des 15 familles FALSE
sélectionnées (aucun sous-échantillon choisi à la main) : leur taille
médiane est identique à celle de l'ensemble des sélectionnées (5-6), sans
distinction observable par rapport aux familles TRUE sélectionnées. Le rôle
de la taille et de l'union des mots est donc le même pour les vrais positifs
et les faux positifs — c'est précisément ce que le §9 documente : le
mécanisme ne sépare pas les deux populations par le contenu, il les sépare
(partiellement) par la taille.

## 11. Analyse des contrôles

```
sélectionnés     : 21 / 27  (77.8%, brut, non arrondi ni ajusté)
non sélectionnés : 6 / 27
```

Distribution par taille (§8) : les 21 sélectionnés couvrent toutes les
tailles de 4 à 10 ; les 6 non sélectionnés sont **tous et uniquement** de
taille 3 — `H3C-02, H3C-07, H3C-08, H3C-10, H3C-11, H3C-24`. Aucun contrôle
de taille ≥4 n'a échappé à la sélection dans ce jeu de données. Implication
pour la spécificité du mécanisme : au-delà de la taille 3, le mécanisme
`O_agg` tel qu'opérationnalisé ici ne discrimine quasiment plus un
regroupement construit à partir d'intentions **délibérément différentes**
d'une famille réelle.

## 12. Polysémie / analyse qualitative

La Phase 39 avait signalé une polysémie inter-domaine sur 6 familles FALSE
(`H3F-02, 08, 14, 15, 19, 20` — mots comme *contract*, *onboarding*,
*return*, *version control* recouvrant deux registres professionnels
différents). Vérification dans les données de sélection H3 disponibles dans
cette exécution :

```
H3F-02  sélectionnée = True
H3F-08  sélectionnée = True
H3F-14  sélectionnée = True
H3F-15  sélectionnée = True
H3F-19  sélectionnée = True
H3F-20  sélectionnée = False  (seule exception)
```

5 des 6 familles polysémiques identifiées en Phase 39 sont sélectionnées par
H3, dans les mêmes proportions que le reste des familles FALSE — aucune
donnée dans cette exécution ne permet d'établir que le mécanisme H3
réagit différemment à la polysémie qu'à un faux positif générique. C'est une

```
OBSERVATION_POST_VERDICT
```

et non une correction. Aucune règle anti-polysémie n'a été ajoutée.

## 13. Non-contamination finale

| Artefact | SHA avant | SHA après | Identique |
|---|---|---|:-:|
| benchmark | `9d3fa7e2b496ecac…` | `9d3fa7e2b496ecac…` | YES |
| GOLD | `c574eebb561b940f…` | `c574eebb561b940f…` | YES |
| raw_collection | `0fc40f61247319e1…` | `0fc40f61247319e1…` | YES |
| agents/evidence_engine.py | `5c7befbf70f192f9…` | `5c7befbf70f192f9…` | YES |
| agents/research_engine.py | `5d192ba4d3455872…` | `5d192ba4d3455872…` | YES |
| agents/problem_clustering.py | `c57048ed7431acc8…` | `c57048ed7431acc8…` | YES |
| agents/opportunity_validation.py | `76a3db2b5f7a1e0c…` | `76a3db2b5f7a1e0c…` | YES |
| agents/evidence_update.py | `95dd92c2010511a1…` | `95dd92c2010511a1…` | YES |
| agents/evidence_quality_gate.py | `212ca1da761fb714…` | `212ca1da761fb714…` | YES |
| agents/collectors/base.py | `92b60f9f98197bf1…` | `92b60f9f98197bf1…` | YES |

Ces 10 empreintes ont été mesurées deux fois de manière indépendante lors de
la rédaction de ce rapport (une fois pour retrouver l'état « avant », une
fois pour vérifier l'état « maintenant ») : les deux mesures coïncident
exactement.

Ce que ces empreintes permettent de conclure : aucun de ces 10 fichiers n'a
été modifié entre le début de l'expérience et la rédaction de ce rapport.
Elles ne permettent pas, à elles seules, de prouver que le GOLD n'a jamais
été *lu* avant le gel de la sélection — cette preuve repose sur la
chronologie d'écriture des fichiers de sortie, documentée au §5, et sur la
relecture du code source du script de sélection, qui ne référence à aucun
moment le fichier GOLD.

`git status --porcelain` sur `agents/evidence_engine.py`,
`agents/research_engine.py`, `agents/problem_clustering.py`,
`agents/opportunity_validation.py`, `agents/evidence_update.py`,
`agents/evidence_quality_gate.py`, `run_pipeline.py`, `api/`, `memory/` :
**sortie vide** au moment de la rédaction de ce rapport.

## 14. Tests

```
python -m pytest -q  ->  490 passed, 2 warnings
```

Nombre vérifié en relançant la suite complète au moment de la rédaction de
ce rapport, pas recopié d'une exécution antérieure. Correspond au nombre
attendu (490, inchangé depuis la Phase 38). `memory/evidence_quality.json`
et `memory/opportunities.json` sont réécrits par l'exécution de la suite
(effet préexistant, documenté depuis la Phase 38, sans rapport avec cette
phase) ; restaurés par `git checkout -- memory/` immédiatement après.

## 15. Verdict final

```text
H3_SELECTION_COMPLETE=YES
H3_SELECTION_FROZEN=YES
GOLD_USED_FOR_SELECTION=FALSE
GOLD_USED_AFTER_SELECTION=YES

M1_FAMILY_RECALL=6/7=85.7%
M2_FAMILY_PRECISION=6/25=24.0%
M3_CONTROL_SELECTION_RATE=21/27=77.8%
M4_TRUE_CONTROL_LIFT=1.10
M5_INTER_SOURCE_RECALL=6/7=85.7%
M6_PAIRWISE_COMPLIANCE=100%

H3_VERDICT=NOT_SUPPORTED
PHASE_41_ALLOWED=NO
```

Toutes ces valeurs ont été vérifiées contre les artefacts bruts au moment de
la rédaction (§4, §6, §13, §14) — aucune divergence trouvée, aucune valeur
ajustée pour correspondre à un résultat attendu.

## 16. Audit final

```
1. aucun fichier de production modifié            : VÉRIFIÉ (§13, git status vide)
2. GOLD non utilisé pour la sélection              : VÉRIFIÉ (§5, chronologie + relecture du code)
3. sélection antérieure à l'ouverture du GOLD      : VÉRIFIÉ (§5, SHA écrit avant ouverture)
4. SHA vérifiés                                    : VÉRIFIÉ (§13, 10/10 identiques)
5. métriques vérifiées                             : VÉRIFIÉ (§6, recalcul indépendant, 0 divergence)
6. critère de falsification vérifié                : VÉRIFIÉ (§7, verbatim Phase 35)
7. 27 familles vérifiées                           : VÉRIFIÉ (§4.1, table complète)
8. 27 contrôles vérifiés                           : VÉRIFIÉ (§4.2, table complète)
9. 490 tests vérifiés                               : VÉRIFIÉ (§14, ré-exécution)
10. aucune Phase 41 lancée                          : VÉRIFIÉ
```

Aucune anomalie n'a été trouvée et donc aucune n'a eu besoin d'être corrigée
silencieusement.

---

## Pourquoi H3 est NOT_SUPPORTED, en résumé

Le mécanisme `O_agg`, appliqué exactement tel que pré-enregistré, retrouve
85.7% des convergences réelles connues (M1) — mais il retrouve aussi 77.8%
de regroupements construits à partir d'intentions délibérément différentes,
de même taille (M3). La différence entre les deux (M4 = 1.10) est trop
faible pour constituer une discrimination utile. Le critère de falsification
gelé trois phases plus tôt, appliqué sans modification, tranche sur ce seul
fait : sanité 77.8% contre un plafond de 15%.

## Pourquoi la Phase 41 est interdite

Le protocole de la Phase 40 l'interdit explicitement, quel que soit le
résultat obtenu — y compris un résultat qui suggère une amélioration
évidente. Le mécanisme identifié au §9 (l'union de mots croît avec la taille
de la famille, indépendamment du sens) est une observation diagnostique, pas
une invitation à corriger `O_agg` dans la foulée : le faire reviendrait à
entraîner le mécanisme sur son propre jeu de test.

## Pourquoi ce résultat révèle un défaut structurel d'O_agg

Parce qu'il **réplique**, sur une population entièrement nouvelle construite
par une méthode entièrement différente (provenance primaire plutôt que
dissimilarité lexicale brute), exactement le mécanisme de défaillance déjà
identifié en Phase 35 (100% de faux positifs sur un groupe de sanité,
attribué à la croissance de `⋃W(partenaires)` avec la taille). Deux
réplications indépendantes du même mécanisme, à trois phases d'écart,
constituent une preuve plus forte qu'une observation isolée.

---

`PHASE40_REPORT_COMPLETE`

Fichier produit : `benchmark/phase40_h3_execution.md`
