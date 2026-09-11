# Phase 21 — Contamination épistémique par la pertinence lexicale

## 1. Verdict

```
NO_CONTAMINATION_FOUND
```

Aucune correction de production n'a été nécessaire. Un défaut de **couverture de
test** a en revanche été trouvé et fermé : la contamination n'existe pas, mais
rien n'empêchait de l'introduire.

## 2. Cartographie des sites

**Correction factuelle sur la prémisse.** La Phase 20 parlait de cinq sites
d'appel de `relevance()`. Il n'y en a plus que **quatre** : depuis la Phase 16,
`research_engine._relevant()` calcule une couverture par phrase et n'importe plus
`relevance()`. Le « site 5 » n'est plus un site d'appel du tout.

| Site | Caller | Score produit | Persisté | Consommateur | Influence épistémique | Influence décisionnelle |
|---|---|---|---|---|---|---|
| 1 | `evidence_engine.py:259` `gather_evidence` | `relevance_score` | **oui**, `memory/evidence.json` | `evidence_quality_gate:83`, `problem_clustering:121` | **par sélection binaire uniquement** | indirecte, via le statut |
| 2 | `problem_clustering.py:69` `cluster_candidates` | booléen, score jeté | non | union-find | aucune | composition des clusters |
| 3 | `opportunity_validation.py:153` | booléen, score jeté | non | cohérence du cluster | aucune | verdict de validation |
| 4 | `evidence_update.py:205` `_is_relevant_to_claim` | booléen, score jeté | non | `_admit()` | aucune | admissibilité d'une finding |

**`relevance_score` n'est produit qu'au site 1.** Les sites 2, 3 et 4 réduisent
immédiatement le score à un booléen et le jettent — aucun stockage, aucune
propagation.

## 3. Chemins de contamination

Un seul chemin réel existe, tracé ligne à ligne :

```
evidence_engine.py:259    score, shared = relevance(candidate_article, other)
evidence_engine.py:266    relevance_score=score          → objet Evidence
evidence_engine.py:210    "relevance_score": round(...)  → to_dict()
run_pipeline.py:226       → memory/evidence.json         (persistance)
evidence_quality_gate:83  relevant = [e for e in evidence
                              if e["source_type"] == "direct"
                              or e["relevance_score"] >= RELEVANCE_FLOOR]
evidence_quality_gate:98  EVIDENCE        = f(len(relevant))
                     103  INDEPENDENCE    = f(familles de relevant)
                     104  SOURCE_QUALITY  = moyenne(source_quality de relevant)
                     105  FRESHNESS       = f(dates de relevant)
                     113  EPISTEMIC_STRENGTH = moyenne des quatre
                     141  tiering du statut sur EPISTEMIC_STRENGTH
run_pipeline.py:54        is_retained() lit status
                          → détermine si business_analysis et investigation_plan
                            sont produits
```

Second chemin, mineur :

```
problem_clustering.py:121  d["relevance_score"] > existing["relevance_score"]
                           → choix entre deux variantes d'un MÊME article source
```

Les deux variantes partagent `family_id`, `source_quality`, `date` et `platform`
(dérivés du même article). Seuls `relevance_score` et `shared_terms` diffèrent.
Le seul effet aval possible est de rendre l'item plus susceptible de franchir le
plancher — une sélection **vers l'inclusion**, donc conservatrice.

## 4. Classification

| Forme | Présente ? | Preuve |
|---|---|---|
| **Directe** (`epistemic_strength = f(relevance_score)`) | **NON** | aucune occurrence de `relevance_score` dans le calcul des quatre composantes |
| **Indirecte** (via un poids intermédiaire) | **NON** | aucune pondération ; les composantes sont des comptages, une moyenne de `source_quality` et une fonction de dates |
| **Par sélection** | **OUI, mais binaire** | ligne 83 : appartenance ou exclusion, jamais dosage |
| **Par persistance** | **NON** | `relevance_score` est relu, mais sa magnitude n'est jamais consommée |

### La mesure qui tranche

Chemin réel, via `evaluate()`, sur les preuves réelles du cluster `cluster_0001` :

| `relevance_score` | items retenus | EVIDENCE | INDEPENDENCE | SOURCE_QUALITY | **EPISTEMIC_STRENGTH** |
|---:|---:|---:|---:|---:|---:|
| 0.119 | 0 | 0.0 | 0.0 | 0.0 | **0.0** |
| 0.120 | 8 | 96.0 | 100.0 | 81.2 | **91.2** |
| 0.250 | 8 | 96.0 | 100.0 | 81.2 | **91.2** |
| 0.750 | 8 | 96.0 | 100.0 | 81.2 | **91.2** |
| 1.000 | 8 | 96.0 | 100.0 | 81.2 | **91.2** |

Au-dessus du plancher, la magnitude n'a **strictement aucun effet**. La
transition est franche, jamais progressive.

Sur les données réelles, l'effet est même nul en pratique : les 8 items ont
`source_type = "direct"`, donc la porte les exempte — `gather_cluster_evidence`
force `direct` pour tout membre du cluster.

## 5. Correction

**Aucune correction de production.** La séparation demandée existe déjà.

Ce qui a été corrigé est un trou de couverture, révélé par mutation :

| Mutant introduit | Avant Phase 21 | Après |
|---|---|---|
| `EPISTEMIC_STRENGTH × pertinence moyenne` | 1 échec (incident, test de rétention) | 11 échecs |
| `EVIDENCE × pertinence moyenne` | **0 échec — SURVIVANT** | 18 échecs |
| `SOURCE_QUALITY × (0.5 + 0.5 × pertinence)` | non testé | 18 échecs |
| rampe douce, +10 % maximum | non testé | 8 échecs |

La contamination indirecte **survivait aux 417 tests existants**. C'était le
risque réel : non pas qu'elle existe, mais qu'elle puisse être introduite sans
que rien ne le signale.

Fichier ajouté : `tests/test_epistemic_isolation_from_relevance.py`, 30 tests.
Il est le **seul** de la suite à détecter la contamination indirecte et la
rampe douce.

## 6. Invariants

```
relevance algorithm unchanged   OUI  -- relevance(), content_words(), _stem(),
                                        _text_similarity() intacts
thresholds unchanged            OUI  -- MIN_RELEVANCE=0.12, RELEVANCE_FLOOR=0.12,
                                        MIN_SHARED_CONTENT_WORDS=2,
                                        MIN_PROBLEM_COVERAGE=0.30
semantic backend absent         OUI
no dependency installed         OUI  -- requirements.txt inchangé
no network call                 OUI
site 5 unchanged                OUI  -- research_engine intact ; il n'appelle
                                        plus relevance() depuis la Phase 16
```

## 7. Tests

```
Avant  : 417 passed, 0 failed, 0 skipped
Après  : 447 passed, 0 failed, 0 skipped   (+30)
```

Tests d'isolation ajoutés :

- la magnitude ne change ni `EPISTEMIC_STRENGTH`, ni **aucune** des quatre
  composantes prises séparément (deux composantes qui se compensent seraient
  invisibles autrement), ni le statut de la porte ;
- balayage complet de la plage utile exigeant une **valeur unique** ;
- la porte reste **binaire** : exclusion en dessous, poids plein au-dessus ;
- la preuve `direct` contourne le plancher par contrat ;
- seules les quatre composantes épistémiques sont moyennées — aucune dimension
  business ;
- non-régression de `relevance()` : cas pertinent, non pertinent, symétrie,
  bornes, seuils, et le cas adversarial des deux mots trompeurs, figé tel quel.

## 8. Intégrité

```
production_changed = false
```

Empreintes SHA-256 identiques avant et après, pour les huit fichiers :

```
agents/evidence_engine.py          agents/evidence_quality_gate.py
agents/research_engine.py          agents/evidence_update.py
agents/problem_clustering.py       agents/opportunity_validation.py
run_pipeline.py                    memory/evidence.json
```

Fichier créé : `tests/test_epistemic_isolation_from_relevance.py`.
Aucune migration de données. Aucun fichier de mémoire modifié.

## 9. Conclusion

> **Le score de pertinence peut-il encore influencer la force épistémique ?**

**Par sa magnitude : non, et ce n'était déjà pas le cas.** Mesuré sur le chemin
réel : `EPISTEMIC_STRENGTH` vaut 91.2 pour un score de 0.12 comme pour 1.00.

**Par sa présence : oui, et c'est voulu.** `relevance_score` décide quels
éléments sont examinés. Compter une preuve hors sujet dans la corroboration
serait le véritable défaut. La frontière que l'étape 8 demandait de situer est
donc déjà au bon endroit : la pertinence répond à « ce contenu mérite-t-il
d'être examiné ? », jamais à « à quel point est-ce solide ? ».

Ce que cette phase change réellement : cette frontière était **vraie mais non
gardée**. Elle l'est désormais.

Deux ambiguïtés de contrat sont signalées sans être corrigées, faute de
nécessité démontrée :

- `relevance_score = 1.0` est **écrit en dur** (`evidence_engine.py:251`) pour
  l'article candidat lui-même. C'est un marqueur d'identité — « c'est le sujet »
  — et non une mesure. Aucun consommateur n'en lit la magnitude aujourd'hui, donc
  aucun dommage actif ; mais le nom du champ suggère une mesure là où il n'y en a
  pas.
- Le champ s'appelle `relevance_score` et voisine, dans le même objet persisté,
  avec `source_quality`. La proximité invite à les traiter comme deux mesures de
  même nature. Elles ne le sont pas : l'une est une perception, l'autre une
  pondération épistémique.
```
```
