# Phase 27 — Falsification contrôlée de l'hypothèse de dilution

## 1. OBJECTIVE

Tenter de **réfuter** l'hypothèse selon laquelle la dilution du Jaccard par
l'union et l'asymétrie de longueur est un mécanisme causal important des faux
négatifs. Aucune correction, aucune métrique alternative évaluée.

## 2. HYPOTHESIS

```
H0 : la faible pertinence Jaccard des FN n'est PAS principalement causée par
     la pénalisation liée à l'union / à l'asymétrie de longueur.
H1 : une part SUBSTANTIELLE des FN EST causée par cette pénalisation.
```

**Confondant déclaré avant analyse** : si `coverage_shorter` chute quand le
ratio augmente, les documents longs partagent réellement moins de vocabulaire
pertinent — ce serait un défaut de recouvrement, pas une dilution, et H1 serait
affaiblie.

## 3. BASELINE_RECONSTRUCTION

```
content_words : 0 divergence sur 62 documents
relevance()   : 0 divergence sur 1176 paires
paramètres    : 170 stopwords · MIN_RELEVANCE=0.12 · MIN_SHARED_CONTENT_WORDS=2
GOLD_TRUE     : TP=14 FN=100  (identique à la Phase 25)

BASELINE_REPRODUCTION = EXACT
```

## 4. DATASET

**Niveau A** : les 114 paires GOLD_TRUE du corpus de décision de la Phase 25.
**Niveau B** : voir section 9 — non réalisé, avec justification.

## 5. LENGTH_ASYMMETRY_ANALYSIS

Bornes déclarées avant analyse.

| Ratio | n | I méd. | U méd. | J méd. | cov méd. | **Rejet** |
|---|---:|---:|---:|---:|---:|---:|
| < 1.5 | 23 | 10 | 78 | 0.0968 | 0.184 | **78 %** |
| 1.5–2 | 16 | 7 | 128 | 0.0783 | 0.193 | **75 %** |
| 2–3 | 19 | 12 | 121 | 0.0988 | 0.311 | **74 %** |
| 3–5 | 26 | 6 | 112 | 0.0600 | 0.263 | **100 %** |
| ≥ 5 | 30 | 4 | 136 | 0.0300 | 0.280 | **100 %** |

Il existe une **marche nette à ratio ≥ 3** : le rejet passe de ~76 % à 100 %.
Mais le fait le plus important de ce tableau est ailleurs : **à longueur
comparable (ratio < 1.5), 78 % des paires même-problème sont déjà rejetées.**

**Test du confondant déclaré** : `coverage_shorter` ne chute pas quand le ratio
augmente (0.184 → 0.193 → 0.311 → 0.263 → 0.280). Elle est même plus élevée aux
ratios forts. Le confondant est écarté : les documents longs partagent bien une
part substantielle du vocabulaire du court.

## 6. INTERSECTION_CONTROL

À intersection comparable, taux de rejet selon le ratio :

| Bande | ratio < 2 | ratio ≥ 3 | Écart |
|---|---|---|---:|
| I = 5–7 | 86 % (n=7) | 100 % (n=17) | +14 pt |
| I = 8–12 | 67 % (n=9) | 100 % (n=8) | +33 pt |
| I = 13–17 | 80 % (n=5) | 100 % (n=4) | +20 pt |
| I ≥ 18 | 75 % (n=8) | n=0 | comparaison impossible |

L'écart persiste dans les trois bandes comparables. **Le lien longueur/échec ne
disparaît pas quand on contrôle l'intersection.**

Mais le niveau de base reste élevé partout : même à I ≥ 18 et ratio < 2, 75 %
des paires sont rejetées.

## 7. MATCHED_LENGTH_TEST

`MATCHED_LENGTH_TEST = POSSIBLE`

| Groupe | n | I méd. | U méd. | Rejet |
|---|---:|---:|---:|---:|
| Appariées (ratio < 1.5) | 23 | 10 | 78 | 78 % |
| Déséquilibrées (ratio ≥ 3) | 56 | 5 | — | 100 % |
| **Restreint à I = 4–12** | | | | |
| Appariées | 8 | 9 | 70 | **62 %** |
| Déséquilibrées | 36 | 5 | 114 | **100 %** |

À signal lexical comparable, les paires appariées en longueur sont
significativement moins rejetées (62 % contre 100 %). Le sous-groupe apparié ne
compte cependant que **8 paires**.

## 8. COUNTERFACTUAL_ANALYSIS

Mécanique purement mathématique, **présentée comme telle et non comme une
preuve empirique** :

| I | U=30 | U=60 | U=100 | U=150 | U=220 | U=320 |
|---|---|---|---|---|---|---|
| 5 | 0.1667 | 0.0833 | 0.0500 | 0.0333 | 0.0227 | 0.0156 |
| 10 | 0.3333 | 0.1667 | 0.1000 | 0.0667 | 0.0455 | 0.0312 |
| 20 | 0.6667 | 0.3333 | 0.2000 | 0.1333 | 0.0909 | 0.0625 |
| 26 | 0.8667 | 0.4333 | 0.2600 | 0.1733 | 0.1182 | 0.0813 |

Les données réelles présentent bien cette relation : à chaque bande
d'intersection, les FN ont une union supérieure aux TP (section 11).

## 9. INDEPENDENT_VALIDATION

```
INDEPENDENT_VALIDATION = NOT_PERFORMED
```

Justification, plutôt qu'une validation de façade : une collecte indépendante
exigerait une nouvelle annotation GOLD, que **je réaliserais moi-même** — le même
annotateur, avec les mêmes critères, connaissant désormais l'hypothèse testée.
Cela ajouterait du volume, pas de l'indépendance, et augmenterait le risque de
confirmation plutôt que de le réduire.

**Conséquence assumée : le critère de falsification F4 n'est pas évalué, et la
généralisation reste non établie.**

## 10. FAMILY_ANALYSIS

| Famille | n | FN | Rejet | I méd. | U méd. | ratio méd. | cov méd. |
|---|---:|---:|---:|---:|---:|---:|---:|
| SPREADSHEET | 66 | 55 | 83 % | 6 | 122 | 3.49 | 0.286 |
| PAPERWORK | 45 | 43 | 96 % | 4 | 102 | 3.06 | 0.176 |
| TAX | 3 | 2 | 67 % | 8 | 126 | 1.97 | 0.176 |

Le phénomène est présent dans les deux grandes familles, avec des profils
distincts : PAPERWORK rejette davantage (96 %) avec une intersection et une
couverture plus faibles.

## 11. TP_VS_FN_COMPARISON

| Mesure | TP (14) | FN (100) |
|---|---:|---:|
| Intersection | 9.5 | 5.5 |
| **Union** | **70** | **121.5** |
| **Ratio de longueur** | **1.63** | **3.32** |
| cov_court | 0.344 | 0.220 |

Union médiane par bande d'intersection — **les FN sont plus dilués que les TP à
chaque niveau** :

| Bande | FN (U méd.) | TP (U méd.) |
|---|---:|---:|
| I = 2–4 | 84 | 27 |
| I = 5–9 | 120 | 49 |
| I = 10–14 | 163 | 78 |
| I ≥ 15 | 208 | 175 |

## 12. MECHANISM_CLASSIFICATION

**Quantification de l'excès réellement attribuable à l'asymétrie :**

```
taux de rejet de BASE, ratio < 3        :  76 %   (44 FN sur 58 paires)
taux de rejet, ratio >= 3               : 100 %   (56 FN sur 56 paires)
FN attendus a ratio >= 3 au taux de base:  42
EXCES attribuable a l'asymetrie         :  14 FN sur 100   (14 %)
FN survenant DEJA a ratio < 3           :  44 FN sur 100   (44 %)
```

**C'est le résultat central de la phase.** L'asymétrie de longueur ajoute
environ **14 faux négatifs sur 100** au-delà de ce que le taux de base produit
déjà. 44 faux négatifs surviennent à longueur quasi comparable.

**`MERGED_MECHANISM`** — Les catégories `FN_OTHER` et `FN_JACCARD_LENGTH_PENALTY`
de la Phase 26 se confirment comme un seul continuum : elles ne différaient que
par une frontière déclarée à `cov ≥ 0.30`, et l'analyse par bandes montre une
relation continue entre union et rejet, sans discontinuité. Je ne réimpose pas
de frontière.

## 13. ROBUSTNESS

| Sensibilité | ratio<3 | ratio≥3 | Écart |
|---|---:|---:|---:|
| Tout | 76 % (n=58) | 100 % (n=56) | +24 pt |
| **Sans SPREADSHEET** | 88 % (n=26) | 100 % (n=22) | **+12 pt** |
| Sans outliers (mx > 200) | 76 % (n=55) | 100 % (n=50) | +24 pt |

L'écart est **divisé par deux** hors SPREADSHEET mais ne disparaît pas — moins
concentré que ne le suggérait la Phase 26 (où l'attribution tombait de 29 % à
7 %). Les FN restent issus de **25 documents distincts seulement**.

```
ROBUSTNESS = MEDIUM
```

## 14. FALSIFICATION_CRITERIA

| Critère | Résultat | Falsifie H1 ? |
|---|---|---|
| **F1** — le lien disparaît à intersection contrôlée | écart +14/+33/+20 pt maintenu | **NON** |
| **F2** — pas de baisse systématique à forte asymétrie | 100 % contre 74–78 %, marche nette | **NON** |
| **F3** — FN à forte intersection sans union élevée | FN plus dilués que TP à chaque bande | **NON** |
| **F4** — non-reproduction sur corpus indépendant | non évalué (section 9) | **NON ÉVALUÉ** |

Aucun des trois critères évaluables ne réfute H1. Le confondant déclaré est
également écarté.

## 15. RESULT

Le mécanisme **résiste à la falsification** : il est réel, systématique,
présent dans plusieurs sous-groupes, et n'est pas un artefact de couverture
décroissante.

Mais il **n'explique qu'une part limitée** du phénomène : 14 faux négatifs sur
100 en excès, tandis que 44 surviennent déjà à longueur comparable. Le fait
dominant reste le **taux de rejet de base de 76 % entre documents de longueur
comparable** — que l'asymétrie n'explique pas.

H1 affirmait une part « substantielle ». Les trois tentatives de réfutation
échouent, mais la mesure de l'effet contredit l'adjectif.

## 16. HYPOTHESES_FOR_FUTURE_PHASE

```
OBSERVATION → HYPOTHESIS   (jamais → IMPLEMENTATION)
```

**H5.** OBSERVATION : à ratio < 1.5, 78 % des paires même-problème sont rejetées ;
I médiane 10 pour une union médiane de 78 à 103.
→ HYPOTHÈSE : le mécanisme dominant n'est pas l'asymétrie mais le **niveau absolu
de recouvrement** que des documents décrivant le même problème atteignent
naturellement. **Falsifiable** en mesurant la distribution de I/U sur des paires
même-problème appariées en longueur, sans toucher au seuil.

**H6.** OBSERVATION : PAPERWORK rejette à 96 % avec cov 0.176, SPREADSHEET à 83 %
avec cov 0.286.
→ HYPOTHÈSE : le taux de recouvrement dépend de la manière dont une famille de
problèmes est formulée, pas seulement de la longueur. **Falsifiable** sur
davantage de familles.

**H7.** OBSERVATION : F4 n'a pas été évalué ; les FN proviennent de 25 documents
d'une seule plateforme.
→ HYPOTHÈSE : aucune. Un corpus annoté par un évaluateur **indépendant** est un
préalable méthodologique avant toute conclusion généralisable.

## 17. LIMITATIONS

- **Pas de validation indépendante** (F4 non évalué), par choix assumé.
- **25 documents distincts** pour 100 FN : paires non indépendantes.
- **Sous-groupe apparié réduit** : 8 paires seulement dans le test le plus
  important (§7).
- **Une seule plateforme** dans la totalité des FN.
- Annotation GOLD, familles, bornes et catégories définies par le même
  évaluateur, qui connaissait l'hypothèse.
- L'attribution d'un « excès de 14 % » suppose que le taux de base à ratio < 3
  s'appliquerait aux paires à ratio ≥ 3 — hypothèse raisonnable mais non
  démontrée.

## 18. PRODUCTION_INTEGRITY

```
35 empreintes SHA-256 identiques avant/après
seuils inchangés : MIN_RELEVANCE=0.12 · MIN_SHARED_CONTENT_WORDS=2 · RELEVANCE_FLOOR=0.12
170 stopwords · aucune écriture memory/ · aucune dépendance · aucun embedding · aucun LLM
```

## 19. FINAL_VERDICT

```
HYPOTHESIS:
Le denominateur du Jaccard penalise-t-il causalement les paires de
longueurs desequilibrees ?

EVIDENCE_FOR:
- Marche nette : rejet 74-78 % a ratio < 3, 100 % a ratio >= 3.
- L'ecart persiste a intersection controlee : +14, +33, +20 points.
- A chaque bande d'intersection, les FN ont une union superieure aux TP
  (84/27, 120/49, 163/78, 208/175).
- A signal comparable (I=4-12), les paires appariees sont rejetees a 62 %
  contre 100 % pour les desequilibrees.
- Le confondant declare est ecarte : coverage_shorter ne chute pas quand le
  ratio augmente (0.184 -> 0.280).
- Aucun des trois criteres de falsification evaluables ne refute le mecanisme.

EVIDENCE_AGAINST:
- A longueur comparable (ratio < 1.5), 78 % des paires meme-probleme sont
  DEJA rejetees. L'asymetrie n'explique pas ce niveau de base.
- 44 des 100 FN surviennent a ratio < 3.
- L'exces attribuable a l'asymetrie n'est que de 14 FN sur 100.
- Hors SPREADSHEET, l'ecart est divise par deux (+24 pt -> +12 pt).
- Le sous-groupe apparie le plus informatif ne compte que 8 paires.
- Aucune validation independante.

GENERALIZATION:
PARTIAL

ROBUSTNESS:
MEDIUM

FINAL_VERDICT:
H1_WEAKENED

PRODUCTION_CHANGED:
false

THRESHOLD_CHANGED:
false

CLUSTERING_CHANGED:
false

SEMANTIC_BACKEND_ADDED:
false

DEPENDENCIES_CHANGED:
false
```
