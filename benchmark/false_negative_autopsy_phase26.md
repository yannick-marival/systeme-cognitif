# Phase 26 — Autopsie quantitative des 100 faux négatifs

## 1. OBJECTIVE

Comprendre pourquoi la baseline A rejette 100 des 114 paires annotées « même
problème ». Aucune correction. Aucune proposition de formule.

## 2. DATASET

Corpus de DÉCISION de la Phase 25 : 62 documents, 1176 paires annotées,
114 GOLD_TRUE dont **100 faux négatifs** et 14 vrais positifs.

**Concentration à signaler d'emblée** : les 100 FN ne mettent en jeu que
**25 documents distincts, tous YouTube**. Chaque document apparaît dans ~8
paires. Ce ne sont donc pas 100 observations indépendantes.

## 3. BASELINE_RECONSTRUCTION

Vérifiée avant toute mesure :

```
content_words : 0 divergence sur 20 documents
relevance()   : 200/200 paires identiques au bit près
paramètres    : 170 stopwords · MIN_RELEVANCE=0.12 · MIN_SHARED_CONTENT_WORDS=2
```

**Bornes déclarées avant mesure** : COURT < 50 mots · MOYEN 50–150 · LONG > 150
(médiane du corpus = 97, connue depuis la Phase 25). Les seuils de gap et
d'intersection sont ceux imposés par le protocole.

## 4. LENGTH_ANALYSIS

| Catégorie | n | J méd. | I méd. | cov_court méd. | %I≥5 | %I≥10 | %I≥15 |
|---|---:|---:|---:|---:|---:|---:|---:|
| COURT–MOYEN | 47 | 0.0467 | 5 | 0.235 | 60 | 17 | 2 |
| COURT–COURT | 23 | 0.0816 | 3 | 0.200 | 26 | 0 | 0 |
| COURT–LONG | 12 | 0.0371 | 6 | 0.299 | 67 | 33 | 8 |
| MOYEN–MOYEN | 12 | 0.0732 | 15 | 0.173 | 100 | 75 | 50 |
| LONG–MOYEN | 6 | 0.0666 | 19 | 0.199 | 100 | 100 | 67 |

**56 % des FN ont un rapport de longueur ≥ 3.** Ratio médian : **3.32 pour les
FN contre 1.63 pour les TP.**

## 5. INTERSECTION_ANALYSIS

| Seuil | n | J médian | U médiane | cov_court | cov_long |
|---|---:|---:|---:|---:|---:|
| I ≥ 5 | 60 | 0.0681 | 136 | 0.255 | 0.096 |
| I ≥ 10 | 27 | 0.0826 | 185 | 0.245 | 0.117 |
| I ≥ 15 | 12 | 0.0900 | 208 | 0.196 | 0.124 |
| I ≥ 20 | 3 | 0.1097 | 237 | 0.245 | 0.166 |

Cas extrêmes :

```
I=26  U=224  J=0.1161  Stop Manually Updating Spreadsheets ↔ Stop Learning Excel
I=26  U=237  J=0.1097  Stop Learning Excel ↔ Stop Building Spreadsheets Manually
I=21  U=317  J=0.0662  The Paperwork Study etc ↔ Reduce Business Paperwork Burden
I=19  U=166  J=0.1145  Stop Manually Updating ↔ STOP Manually Creating Spreadsheets
```

**Oui, le symptôme existe** : 60 paires partagent au moins 5 mots de contenu et
restent sous 0.12. Même à 26 mots partagés, le score plafonne à 0.116.

## 6. JACCARD_DISTANCE_ANALYSIS

| Gap au seuil | n | % | I médiane |
|---|---:|---:|---:|
| 0.00 – 0.02 | 12 | 12 % | 10 |
| 0.02 – 0.05 | 22 | 22 % | 10 |
| 0.05 – 0.10 | 58 | 58 % | 5 |
| 0.10 – 0.15 | 8 | 8 % | 3 |
| > 0.15 | **0** | **0 %** | — |

**Aucun faux négatif n'est très éloigné du seuil.** 92 % sont à moins de 0.10.
Le mode se situe dans la bande 0.05–0.10, pas juste sous le seuil.

Progression intersection → Jaccard :

| I | n | J min | J méd | J max |
|---|---:|---:|---:|---:|
| 2–4 | 38 | 0.0133 | 0.0312 | 0.1176 |
| 5–9 | 33 | 0.0235 | 0.0594 | 0.1176 |
| 10–14 | 15 | 0.0417 | 0.0747 | 0.1157 |
| 15–19 | 9 | 0.0669 | 0.0860 | 0.1145 |
| ≥ 20 | 3 | 0.0662 | 0.1097 | 0.1161 |

Le maximum reste sous 0.12 dans **toutes** les tranches. Seules 2 paires
échouent sur la garde `I ≥ 2` plutôt que sur le score.

## 7. COVERAGE_ANALYSIS

| Condition | n | % des FN | J médian |
|---|---:|---:|---:|
| cov_court ≥ 0.20 et J < 0.12 | 57 | 57 % | 0.0648 |
| cov_court ≥ 0.30 et J < 0.12 | 29 | 29 % | 0.0757 |
| cov_court ≥ 0.40 et J < 0.12 | 13 | 13 % | 0.0606 |
| cov_court ≥ 0.50 et J < 0.12 | 9 | 9 % | 0.0563 |

Neuf paires ont **plus de la moitié du vocabulaire du document le plus court
déjà présente dans l'autre**, et sont rejetées.

## 8. VOCABULARY_ANALYSIS

Mots les plus partagés parmi les 60 FN à I ≥ 5 :

```
your stop spreadsheet you paperwork burden video time excel automat work free
data instead simple learn productivity administrative owner grow create start
use show mak formula get streamline tutorial wast
```

| Catégorie | Part |
|---|---:|
| Générique (liste anglaise standard) | **19 %** |
| Artefacts (http/www/com) | **0 %** |
| Domaine + discriminant | **81 %** |
| dont vocabulaire de domaine explicite | 24 % |

**Réponse nette : l'intersection des faux négatifs porte un vrai signal.**
`spreadsheet`, `paperwork`, `burden`, `excel`, `automat`, `administrative`,
`streamline`, `productivity` ne sont ni du bruit ni du balisage. Le moteur
dispose des bons mots et rejette quand même. Les artefacts d'URL sont à **0 %** —
confirmation indépendante du constat de la Phase 24.

## 9. FAMILY_ANALYSIS

| Famille | TP | FN | Recall | I méd. FN | J méd. FN | cov_s méd. |
|---|---:|---:|---:|---:|---:|---:|
| SPREADSHEET | 11 | 55 | 17 % | 6 | 0.0656 | 0.286 |
| PAPERWORK | 2 | 43 | 4 % | 4 | 0.0385 | 0.176 |
| TAX | 1 | 2 | 33 % | 8 | 0.0635 | 0.176 |

Le symptôme touche les deux grandes familles, mais avec des profils
différents : SPREADSHEET a une couverture nettement plus forte (0.286 contre
0.176) pour un rappel quatre fois supérieur.

## 10. CROSS_SOURCE_ANALYSIS

```
même source          FN 100  TP 14
sources différentes  FN   0  TP  0
```

**Analyse impossible.** Les trois familles GOLD sont entièrement YouTube. Le
corpus de décision ne contient **aucune paire GOLD_TRUE inter-plateforme**, donc
cette phase ne peut ni confirmer ni infirmer l'hypothèse d'un décalage de
vocabulaire entre plateformes. C'est une limite du corpus, pas un résultat.

## 11. TP_VS_FN_COMPARISON

| Mesure | TP (n=14) | FN (n=100) |
|---|---:|---:|
| Longueur du plus court (méd.) | 34 | 23 |
| Longueur du plus long (méd.) | 44 | 93 |
| Intersection (méd.) | 10 | 6 |
| **Union (méd.)** | **70** | **122** |
| Jaccard (méd.) | 0.1388 | 0.0597 |
| cov_court (méd.) | 0.344 | 0.220 |
| **Ratio de longueur (méd.)** | **1.63** | **3.32** |

La variable qui sépare le mieux n'est pas l'intersection (10 contre 6, facteur
1.7) mais **l'union (70 contre 122) et le rapport de longueur (1.63 contre
3.32)**. Les vrais positifs sont des paires de documents de taille comparable ;
les faux négatifs, des paires déséquilibrées.

## 12. MECHANISM_CLASSIFICATION

Définitions déclarées **avant** classification, priorité d'attribution
`LENGTH_PENALTY > GENERIC_OVERLAP > VOCABULARY_MISMATCH > LOW_OVERLAP > OTHER`.

| Mécanisme | n | % | J médian | I médiane | cov_s méd. |
|---|---:|---:|---:|---:|---:|
| **FN_OTHER** | 35 | **35 %** | 0.0670 | 9 | 0.207 |
| FN_LOW_LEXICAL_OVERLAP | 32 | 32 % | 0.0300 | 3 | 0.158 |
| FN_JACCARD_LENGTH_PENALTY | 29 | 29 % | 0.0757 | 6 | 0.375 |
| FN_VOCABULARY_MISMATCH | 4 | 4 % | 0.0598 | 10 | 0.131 |
| FN_GENERIC_OVERLAP | 0 | 0 % | — | — | — |

Mécanisme **secondaire** `FN_STEMMING_LIMITATION` présent dans **42 %** des FN :
des mots non partagés ne diffèrent que par un préfixe commun d'au moins 5
caractères, que `_stem()` n'unifie pas.

**`FN_GENERIC_OVERLAP` est vide** — cohérent avec la section 8 : les
intersections des FN ne sont pas génériques.

**Aveu sur la taxonomie** : `FN_OTHER` est le plus gros bucket. Ces 35 paires ont
I médiane 9 et cov_s 0.207 — un recouvrement topique réel qui n'atteint
simplement pas le seuil. Elles ne diffèrent de `FN_JACCARD_LENGTH_PENALTY` que
par ma frontière déclarée à 0.30, choisie a priori. **Prises ensemble,
`FN_OTHER` + `LENGTH_PENALTY` = 64 % et forment un continuum, pas deux
mécanismes distincts.** La taxonomie déclarée découpe arbitrairement une
distribution continue.

Les deux mécanismes majoritaires partagent d'ailleurs la même signature :

```
LENGTH_PENALTY : ratio de longueur médian 4.19 | U médiane 113
LOW_OVERLAP    : ratio de longueur médian 3.42 | U médiane  68
```

## 13. ROBUSTNESS

| Test | Résultat |
|---|---|
| Exclusion de SPREADSHEET | `LENGTH_PENALTY` **29 % → 7 %** (3 paires sur 45) |
| Exclusion des documents > 300 mots | inchangé (aucun document > 300 dans les FN) |
| Plateformes représentées | **YouTube uniquement, 100/100** |
| Documents distincts impliqués | **25** pour 100 paires |
| cov_s ≥ 0.30 hors SPREADSHEET | **3 paires** |

**Le mécanisme de pénalité par la longueur est concentré dans une seule
famille.** Hors SPREADSHEET, il ne concerne que 3 paires sur 45. C'est la
limite la plus sévère de cette autopsie.

## 14. MAIN_FINDINGS

**Q1 — Les 100 FN sont-ils principalement causés par la longueur ?**
Partiellement. Le rapport de longueur sépare nettement TP et FN (1.63 contre
3.32) et l'union est le meilleur discriminant. Mais après exclusion d'une seule
famille, la pénalité de longueur explique 7 % au lieu de 29 %. **Réponse : c'est
un facteur réel mais non dominant à lui seul.**

**Q2 — Existe-t-il une masse de FN à intersection substantielle ?**
**Oui, sans ambiguïté.** 60 paires avec I ≥ 5, 27 avec I ≥ 10, 12 avec I ≥ 15.
Le maximum de Jaccard reste sous 0.12 dans toutes les tranches d'intersection,
jusqu'à 26 mots partagés.

**Q3 — Le phénomène est-il symétrique ?**
Non. 56 % des FN ont un rapport de longueur ≥ 3 ; 57 % ont plus de 20 % du
document court déjà couvert ; 9 % en ont plus de 50 %. L'asymétrie est centrale.

**Q4 — Lexical ou structurel ?**
**Structurel.** 81 % des mots partagés sont topiques, 0 % sont des artefacts,
`FN_GENERIC_OVERLAP` est vide. Le signal lexical est présent ; c'est la mise en
rapport avec l'union qui l'annule. La table de sensibilité le montre : à I=26 il
faut U ≤ 216 pour passer, à I=10 il faut U ≤ 83, à I=5 il faut U ≤ 41.

**Q5 — Le mécanisme est-il assez dominant pour justifier une phase dédiée ?**
Le symptôme oui, l'attribution non. 64 % des FN forment un continuum
« recouvrement topique réel insuffisant face à l'union », mais 35 % tombent hors
de ma taxonomie déclarée et la concentration (25 documents, une plateforme, une
famille portant l'effet) interdit d'en faire une loi générale.

**Q6 — Voir section suivante.**

## 15. HYPOTHESIS_FOR_FUTURE_PHASE

```
OBSERVATION → HYPOTHESIS   (jamais → IMPLEMENTATION)
```

**H1.** OBSERVATION : union médiane 70 (TP) contre 122 (FN) ; ratio de longueur
1.63 contre 3.32 ; à I constante le score décroît mécaniquement avec U.
→ HYPOTHÈSE : le dénominateur du Jaccard est le facteur dominant de rejet des
paires même-problème de longueurs déséquilibrées. **Falsifiable** sur un corpus
où les longueurs sont appariées.

**H2.** OBSERVATION : `FN_STEMMING_LIMITATION` présent dans 42 % des FN.
→ HYPOTHÈSE : `_stem()` laisse échapper des variantes morphologiques qui
devraient être unifiées, réduisant I et gonflant U simultanément. **Falsifiable**
en mesurant I et U sous une racinisation plus complète, sans toucher au seuil.

**H3.** OBSERVATION : aucune paire GOLD_TRUE inter-plateforme dans le corpus.
→ HYPOTHÈSE : non testable en l'état. Un corpus contenant délibérément des
paires inter-plateformes est un préalable à toute conclusion sur ce point.

**H4.** OBSERVATION : `FN_OTHER` (35 %) et `LENGTH_PENALTY` (29 %) ne diffèrent
que par une frontière déclarée arbitrairement.
→ HYPOTHÈSE : la taxonomie en catégories discrètes est inadaptée ; le phénomène
est continu et devrait être décrit par une relation, pas par des classes.

## 16. LIMITATIONS

- **100 FN issus de 25 documents seulement.** Les paires ne sont pas
  indépendantes ; un seul document mal formulé influence une dizaine de paires.
- **Une seule plateforme** (YouTube) dans la totalité des FN.
- **Une seule famille porte l'effet de longueur** : hors SPREADSHEET, 3 paires.
- **35 % non expliqués** par la taxonomie déclarée.
- **Annotation GOLD par un seul évaluateur**, qui a aussi défini les familles et
  les catégories de mécanismes.
- Les bornes de longueur (50/150) et le seuil de couverture (0.30) ont été
  déclarés a priori mais restent des choix.

## 17. PRODUCTION_INTEGRITY

```
PRODUCTION_CHANGED: false
35 empreintes SHA-256 identiques avant/après
seuils inchangés : MIN_RELEVANCE=0.12 · MIN_SHARED_CONTENT_WORDS=2 · 170 stopwords
aucune écriture dans memory/ · aucune dépendance · aucun embedding · aucun LLM
```

Seul fichier créé : ce rapport.

## 18. FINAL_VERDICT

```
MULTIPLE_MECHANISMS_IDENTIFIED
```

Trois mécanismes sont identifiés et quantifiés — pénalité par l'union (29 %,
mais 7 % hors d'une famille), recouvrement lexical faible (32 %), limitation de
racinisation en mécanisme secondaire (42 %) — et un quatrième groupe de 35 %
reste hors taxonomie tout en présentant la même signature que le premier.

Le fait le mieux établi de cette autopsie n'est aucun de ces mécanismes pris
isolément, mais leur signature commune : **les faux négatifs ont un vrai signal
lexical (81 % de vocabulaire topique, 0 % d'artefacts) et une union deux fois
plus grande que les vrais positifs.** Le moteur ne manque pas les bons mots ; il
les dilue.

Ce constat est solide sur ce corpus. Il n'est pas généralisable en l'état :
25 documents, une plateforme, une famille portant l'effet mesuré.
