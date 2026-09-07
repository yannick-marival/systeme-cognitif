# Rapport A — Phase 28B : matrice multi-étiquettes des 44 FN

## BASELINE

```
BASELINE_DIVERGENCE = 0
FN ratio<3 = 44 · TP = 14
```

## Seuils opérationnels

Dérivés des médianes TP de la Phase 28, **pas choisis après observation** :

```
TP median : I=9.5  U=70  cov_shorter=0.344  mots répétés=3

M1_SIGNAL_DILUTED  : I >= 0.8*TP_I (7.6)  ET  U > TP_U (70)
M2_LOW_LEXICAL     : intersection TOPIQUE (hors générique + boilerplate) <= 3
M3_STEMMING        : quasi-manque morphologique (préfixe commun >= 5)
M4_FRAGMENTATION   : >= 4 mots partagés ET <= 2 bigrammes communs
M5_SET_FREQUENCY   : mots partagés répétés des deux côtés >= 3
M6_BOILERPLATE     : >= 40 % de l'intersection est du boilerplate de plateforme
M7_OTHER           : aucun des précédents
```

## MATRICE

44 lignes produites, une par FN, triées par intersection décroissante. Extrait
représentatif :

| # | I | U | cov | ratio | M1 | M2 | M3 | M4 | M5 | M6 | M7 |
|---:|---:|---:|---:|---:|---|---|---|---|---|---|---|
| 1 | 26 | 224 | 0.280 | 1.69 | 1 | 0 | 1 | 0 | 1 | 0 | 0 |
| 8 | 17 | 169 | 0.347 | 2.80 | 1 | 0 | 1 | 0 | 0 | 0 | 0 |
| 16 | 13 | 135 | 0.310 | 2.52 | 1 | 0 | 0 | 1 | 0 | 0 | 0 |
| 24 | 7 | 120 | 0.179 | 2.26 | 0 | 0 | 0 | 1 | 0 | 0 | 0 |
| 31 | 5 | 63 | 0.217 | 1.96 | 0 | 0 | 0 | 0 | 0 | 0 | 1 |
| 36 | 3 | 31 | 0.176 | 1.00 | 0 | 1 | 0 | 0 | 0 | 0 | 0 |
| 44 | 1 | 37 | 0.059 | 1.24 | 0 | 1 | 0 | 0 | 0 | 0 | 0 |

## TAUX D'ÉTIQUETAGE

```
cases indéterminées ('?') : 0
FN sans aucune étiquette  : 1  (étiqueté M7)
```

Aucun `?` n'a été converti en `0` : toutes les intersections étaient non vides,
donc M2/M4/M6 étaient calculables partout.

## CHEVAUCHEMENTS

```
mechanism_overlap_distribution : {0: 1, 1: 12, 2: 22, 3: 9}

combinaisons les plus fréquentes :
  M1+M3+M5   8      M2         6      M1+M5      4
  M1+M3      7      M4         5      M2+M3      3

M1 seul : 23 | M2 seul : 12 | M1+M2 : 0 | ni l'un ni l'autre : 9
```

## DISCRIMINATION FN / TP

| Mécanisme | FN n | FN % | TP n | TP % | Δ |
|---|---:|---:|---:|---:|---:|
| M1_SIGNAL_DILUTED | 23 | 52 % | 7 | 50 % | **+2 pt** |
| M2_LOW_LEXICAL_OVERLAP | 12 | 27 % | 1 | 7 % | **+20 pt** |
| M3_STEMMING_LIMITATION | 22 | 50 % | 6 | 43 % | +7 pt |
| M4_FRAGMENTATION | 13 | 30 % | 4 | 29 % | +1 pt |
| M5_SET_FREQUENCY | 13 | 30 % | 8 | 57 % | **−28 pt** |
| M6_PLATFORM_BOILERPLATE | 0 | 0 % | 0 | 0 % | 0 pt |
| M7_OTHER | 1 | 2 % | 1 | 7 % | −5 pt |

**Défaut d'opérationnalisation à signaler.** Le seuil de M1 est ancré sur la
médiane TP de l'union : par construction, environ 50 % des TP le satisfont. Le
+2 pt ne mesure donc rien — il est mécaniquement garanti. **M1 n'est pas
testable en étiquette binaire avec ce seuil.** Le contraste réel de la Phase 28
était continu (U médiane 128 chez les FN contre 70 chez les TP), et l'étiquette
binaire le détruit.

M5 est **inversé** : les TP répètent davantage leurs mots partagés que les FN.

## SÉPARATION M1 / M2

| Groupe | n | I méd. | U méd. | cov méd. | ratio | mn méd. |
|---|---:|---:|---:|---:|---:|---:|
| M1-only | 23 | 14.0 | 172 | 0.184 | 1.59 | 86 |
| M2-only | 12 | 3.0 | 48 | 0.132 | 1.35 | 17 |
| M1+M2 | **0** | — | — | — | — | — |

```
M1_M2_SEPARATION = SUPPORTED
```

Les deux mécanismes sont **strictement disjoints** (aucun FN ne porte les deux)
et leurs distributions d'intersection ne se recouvrent pas : M1-only a une
intersection minimale de 9, M2-only une maximale de 4.

## LIMITES

- Le seuil de M1 rend son étiquette binaire non informative (voir ci-dessus).
- M3 (50 % vs 43 %) et M4 (30 % vs 29 %) sont présents chez les TP presque
  autant que chez les FN : ils décrivent le corpus, pas les FN.
- 35 FN sur 44 portent au moins deux étiquettes.
- Comparaison TP sur n=14 seulement.
- Les 44 FN proviennent de 25 documents d'une seule plateforme.

## VERDICT

```
PHASE_28B = MATRIX_STABLE
```

La matrice est reproductible : définitions dérivées de mesures antérieures,
aucune case indéterminée, un seul FN non étiqueté, et M1/M2 strictement
disjoints avec des distributions séparées.

Réserve explicite : la **stabilité de la matrice** ne vaut pas validation des
mécanismes. M1 n'est pas discriminant sous cette opérationnalisation, et M3, M4,
M5, M6 ne le sont pas non plus. Seul M2 présente un contraste FN/TP exploitable.

```
PRODUCTION_CHANGED = FALSE
```
