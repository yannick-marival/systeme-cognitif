# Phase 28 — Autopsie du résidu : 44 FN à ratio de longueur < 3

## 1. Baseline

```
BASELINE_DIVERGENCE = 0
GOLD_TRUE = 114 · FN total = 100 · FN ratio<3 = 44 · TP = 14
```

Reproduction vérifiée sur les 62 documents et les 1176 paires : ensembles de
mots, intersections, scores et décisions identiques à la production.

## 2. Profil des 44 FN

| Mesure | FN min | FN méd. | FN max | **TP méd.** |
|---|---:|---:|---:|---:|
| content words (court) | 12 | 45 | 137 | **34.5** |
| content words (long) | 17 | 88 | 201 | **43.5** |
| **length ratio** | 1.00 | **1.66** | 2.89 | **1.63** |
| **intersection** | 1 | **9.0** | 26 | **9.5** |
| **union** | 29 | **128.5** | 317 | **70** |
| Jaccard | 0.027 | 0.073 | 0.118 | 0.139 |
| **coverage_shorter** | 0.059 | **0.181** | 0.347 | **0.344** |
| coverage_longer | 0.041 | 0.116 | 0.204 | 0.203 |

**Le contraste décisif** : à intersection identique (9.0 vs 9.5) et ratio de
longueur identique (1.66 vs 1.63), les FN ont une union **deux fois plus
grande** et une couverture **deux fois plus faible**. Leurs documents sont
simplement **plus gros des deux côtés** (45/88 contre 34/44).

Ce n'est donc pas l'asymétrie — c'est la **taille absolue**.

## 3. Stratification par intersection

| Bande | FN | TP | I méd. | U méd. | J méd. | cov_s méd. | ratio |
|---|---:|---:|---:|---:|---:|---:|---:|
| I = 2–3 | 8 | 1 | 2.5 | 48 | 0.0594 | 0.130 | 1.35 |
| I = 4–5 | 6 | 3 | 4.0 | 62 | 0.0725 | 0.204 | 1.89 |
| I = 6–9 | 10 | 3 | 7.0 | 124 | 0.0700 | 0.182 | 1.68 |
| I = 10–14 | 8 | 2 | 13.0 | 150 | 0.0819 | 0.218 | 2.20 |
| I ≥ 15 | 11 | 5 | 18.0 | 209 | 0.0939 | 0.186 | 1.48 |

Les FN restent rejetés jusqu'à I = 18 médian : l'union croît aussi vite que
l'intersection (124 pour I=7, 209 pour I=18).

## 4. Dilution résiduelle

| Ratio | n | FN | Rejet | I méd. | U méd. | J méd. |
|---|---:|---:|---:|---:|---:|---:|
| < 1.5 | 23 | 18 | **78 %** | 9.5 | 128 | 0.0750 |
| 1.5–2 | 16 | 12 | **75 %** | 8.0 | 130 | 0.0734 |
| 2–3 | 19 | 14 | **74 %** | 9.5 | 122 | 0.0773 |

```
DILUTION_RESIDUAL = NON DÉMONTRÉE
```

Aucune relation monotone : le taux de rejet est plat (78/75/74 %) et le Jaccard
médian aussi (0.075/0.073/0.077). **À l'intérieur du groupe ratio < 3,
l'asymétrie n'a aucun pouvoir explicatif résiduel.**

Le candidat alternatif — la **taille absolue** — est faiblement monotone :

| Taille (mn+mx) | n | FN | Rejet | I méd. | U méd. |
|---|---:|---:|---:|---:|---:|
| < 80 | 24 | 17 | 71 % | 4.0 | 48 |
| 80–150 | 14 | 10 | 71 % | 9.5 | 122 |
| 150–250 | 14 | 12 | **86 %** | 16.5 | 178 |
| ≥ 250 | 6 | 5 | 83 % | 23.5 | 253 |

Effet réel mais modeste : 71 % → 86 %. Le taux de base reste à 71 % même sur les
plus petits couples.

## 5. Stemming

```
STEMMING_LIMITATION = FAIBLE
```

| Mesure | FN | TP |
|---|---:|---:|
| Gain d'intersection apporté par `_stem()` | +1.0 méd. | +1.0 méd. |
| Quasi-manques morphologiques persistants | 50 % | 43 % |
| **Contraste** | | **+7 pt** |

Exemples réels : `admin`/`administrative`, `check`/`checker`, `access`/`accessible`,
`break`/`breakdown`, `beginner`/`begin`.

Le phénomène existe mais **n'est pas propre aux FN** — il est presque aussi
fréquent chez les vrais positifs. Un contraste de 7 points sur n=14 côté TP ne
supporte pas un mécanisme causal.

## 6. Représentation en ensembles / fréquence

```
SET_FREQUENCY_LOSS = NON DÉMONTRÉE
```

| Mesure | FN | TP |
|---|---:|---:|
| Fréquence cumulée des mots partagés | 10 | 11 |
| Fréquence max d'un mot partagé | 2 | 2 |
| Mots partagés répétés des deux côtés | 1 | **3** |
| Ratio fréquence / ensemble | 1.11 | 1.16 |

Le contraste est **inversé** : ce sont les TP qui répètent davantage leurs mots
partagés. La perte d'information par la représentation en ensembles n'est pas
un mécanisme distinguant les FN.

## 7. Fragmentation lexicale

```
FRAGMENTATION = NON DÉMONTRÉE
```

FN avec ≥ 4 mots partagés mais ≤ 2 bigrammes communs : **30 %** (FN) contre
**29 %** (TP). Contraste : **+1 point**. Le phénomène est réel dans le corpus
mais identique dans les deux groupes.

## 8. Signal partagé

| Catégorie | Part de l'intersection FN |
|---|---:|
| A — discriminants de domaine | 21 % |
| B — autres (techniques/divers) | 51 % |
| C — génériques / fonctionnels | 21 % |
| D — artefacts (http/www/com) | **0 %** |

**Hypothèse formée puis réfutée.** Les cas les plus informatifs faisaient
apparaître `discord, join, channel, download, free, sign, resourc` — du
boilerplate de description YouTube, que la Phase 26 avait classé « non
générique ». J'ai mesuré sa part :

| | FN | TP |
|---|---:|---:|
| Part de boilerplate dans l'intersection | 8 % | 6 % |
| Part médiane par paire | 0 % | 0 % |
| Paires dont ≥ 40 % est du boilerplate | 0/44 | 0/14 |

**L'hypothèse ne tient pas.** Je l'avais formée sur deux exemples visuels ; la
mesure sur les 44 paires la réfute. Elle est consignée ici parce que l'écarter
est un résultat.

Intersection **topique** (hors boilerplate et générique) :

| | FN | TP |
|---|---:|---:|
| Intersection brute (méd.) | 9.0 | 9.5 |
| Intersection topique (méd.) | **6.0** | **7.5** |
| Paires à intersection topique ≤ 3 | **27 %** | **7 %** |

## 9. Séparation des mécanismes

| Mécanisme | FN | TP | Contraste | Preuve |
|---|---:|---:|---|---|
| **Union élevée à signal comparable** | 52 % | — | U 128 vs 70 à I identique | **CONFIRMÉ** |
| **Couverture faible** | 70 % | — | cov 0.181 vs 0.344 | **CONFIRMÉ** |
| **Intersection topique ténue** | 27 % | 7 % | +20 pt | **PROBABLE** |
| Taille absolue | — | — | rejet 71 % → 86 % | FAIBLEMENT SUPPORTÉ |
| Stemming | 50 % | 43 % | +7 pt | NON DÉMONTRÉ |
| Fragmentation | 30 % | 29 % | +1 pt | NON DÉMONTRÉ |
| Perte de fréquence | — | — | contraste inversé | NON DÉMONTRÉ |
| Boilerplate de plateforme | 8 % | 6 % | +2 pt | NON DÉMONTRÉ |
| Dilution résiduelle par ratio | — | — | rejet plat 78/75/74 % | NON DÉMONTRÉ |

**Matrice multi-étiquette** (44 FN) :

```
couverture_faible                31  (70 %)
union_elevee_signal_comparable   23  (52 %)
stemming                         22  (50 %)
faible_intersection              13  (30 %)
non_etiquete                      3  ( 7 %)

etiquettes par FN : 1 -> 9 cas | 2 -> 22 cas | 3 -> 13 cas
```

35 FN sur 44 portent au moins deux étiquettes : les mécanismes se recouvrent
largement.

## 10. Continuum ou mécanismes distincts ?

**L'analyse des cas frontières tranche — et corrige la Phase 27.**

| Groupe | n | I méd. | U méd. | mn méd. | cov_s méd. | ratio |
|---|---:|---:|---:|---:|---:|---:|
| Proches du seuil (0.08–0.12) | 19 | **13.0** | 122 | 42 | **0.245** | 1.50 |
| Éloignés du seuil (< 0.05) | 8 | **3.5** | 99 | 33 | **0.113** | 2.34 |

Les deux groupes ont des **profils opposés**. Les FN éloignés du seuil ont une
intersection presque quatre fois plus faible et une couverture deux fois moindre
pour une union comparable. Ce ne sont pas deux zones d'une même distribution :
ce sont deux situations différentes.

**Réponse à la question posée** : `FN_OTHER` et `FN_JACCARD_LENGTH_PENALTY` ne
constituent **pas** un continuum unique. La Phase 27 avait conclu
`MERGED_MECHANISM` sur la base d'une frontière déclarée arbitrairement ; la
stratification par distance au seuil montre deux régimes distincts.

## 11. Conclusion

```
RESIDUAL_MECHANISMS_MULTIPLE
```

**Deux mécanismes distincts** expliquent les 44 FN résiduels :

**M1 — Signal présent, union trop grande** (~52 %, profil proche du seuil).
Intersection médiane 13, couverture 0.245, union 122. Ces paires portent un
vrai recouvrement lexical topique que la mise en rapport avec l'union annule.
Le facteur associé est la **taille absolue des documents**, pas leur asymétrie.

**M2 — Recouvrement topique réellement ténu** (~27–30 %, profil éloigné du
seuil). Intersection topique ≤ 3 contre 7 % chez les TP, couverture 0.113. Ces
paires décrivent le même problème avec des vocabulaires largement disjoints.
Le rejet n'est pas ici un défaut de mesure : il n'y a presque rien à mesurer.

**Cinq mécanismes candidats sont écartés** par absence de contraste avec les
TP : stemming, fragmentation multi-mots, perte de fréquence, boilerplate de
plateforme, dilution résiduelle par l'asymétrie.

Les 7 % non étiquetés et le recouvrement des étiquettes (35/44 en portent
plusieurs) empêchent de parler d'une séparation nette. La distinction M1/M2 est
établie par les extrémités de la distribution, pas par une frontière au milieu.

## 12. Prochaine expérience

Proposition **expérimentale uniquement**. Aucune modification de production.

**E1** — Tester si M1 et M2 se séparent aussi sur un corpus annoté par un
évaluateur indépendant. La distinction repose ici sur une annotation GOLD que
j'ai produite seul, en connaissant les hypothèses.

**E2** — Mesurer la distribution de l'intersection topique sur des paires
même-problème appariées **en taille absolue** (et non en ratio). C'est le
contrôle que la Phase 28 n'a pas pu faire : le corpus ne contient pas assez de
paires TP de grande taille pour apparier.

**E3** — Quantifier la part de M2 hors YouTube. Les 44 FN proviennent de
25 documents d'une seule plateforme ; M2 pourrait être un artefact du style
descriptif de cette plateforme.

## Invariants

```
production_changed   = false
tests_changed        = false
corpus_changed       = false
gold_changed         = false
thresholds_changed   = false
stopwords_changed    = false
memory_changed       = false
dependencies_changed = false
```

Empreintes SHA-256 recalculées sur `agents/`, `agents/collectors/`, `tests/`,
`run_pipeline.py`, `run_collectors.py` et `memory/*.json` : toutes identiques.
Seul fichier créé : ce rapport.

```
PRODUCTION_CHANGED = FALSE
```
