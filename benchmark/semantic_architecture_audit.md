# Phase 20 — Audit architectural : perception sémantique et invariants épistémiques

## 1. Executive summary

L'architecture peut accueillir une couche sémantique, **à une place précise et
à une seule**, parce qu'elle a déjà été conçue pour tolérer exactement ce type
de composant.

Le précédent existe et il est décisif : `research_engine.execute(plan, search_fn)`
accepte un backend **injecté, non déterministe, réseau**, et l'architecture s'en
protège par quatre mécanismes qui existent déjà — le backend n'est jamais appelé
par le pipeline de production, son absence donne `NOT_EXECUTED` plutôt qu'un
résultat inventé, son échec est absorbé sans fabrication, et tout ce qu'il
rapporte doit franchir des règles d'admissibilité qui ne consultent aucun de ses
scores. Une couche sémantique occuperait exactement ce créneau.

Ce qui rend la question tranchable, c'est que la contamination est **localisable**.
`relevance()` a cinq sites d'appel. Quatre alimentent l'axe épistémique ; un seul
ne l'alimente pas. Placer un signal sémantique au mauvais site le ferait entrer
dans `EPISTEMIC_STRENGTH` par un chemin mécaniquement traçable.

Verdict : **SEMANTIC_LAYER_COMPATIBLE_WITH_CONSTRAINTS**.

## 2. Architecture actuelle

Le schéma proposé ne correspond pas au code. Le pipeline réel :

```
COLLECTION (collectors)          réseau, non déterministe, hors pipeline
      ↓  normalize_article() → {id, source, platform, title, url, date, text, origin?}
DÉTECTION      opportunity_engine.detect_candidates()        déterministe
      ↓
PERTINENCE     relevance()  ── site 2 : problem_clustering    déterministe
      ↓
CLUSTER        cluster_candidates()                          déterministe
      ↓
PREUVE         gather_cluster_evidence() ── site 1           déterministe
      ↓
QUALITY GATE   evaluate() ── site 4 (RELEVANCE_FLOOR)        déterministe
VALIDATION     validate() ── site 3                          déterministe
      ↓
BUSINESS ANALYSIS → INVESTIGATION PLAN                       déterministe
      ↓
CONSOLIDATION  consolidate(opportunity, {})                  déterministe
      ↓
BUSINESS QUALIFICATION → RANKING → PERSISTENCE → API         déterministe
```

**La branche Research est débranchée du pipeline** — c'est un invariant testé,
pas un oubli :

```
INVESTIGATION PLAN
      ↓
RESEARCH   build_research_plan() → execute(plan, search_fn) ── site 5
      ↓                            ^ backend INJECTÉ, non déterministe
EXTRACTION _extract_supporting_excerpt() + assert_verbatim()
      ↓
ADMISSIBILITÉ  update_knowledge_state()
      ↓
KNOWLEDGE STATE (memory/knowledge_state.json)
```

`run_pipeline.py` appelle `consolidate(opportunity, {})` — dictionnaire vide,
toujours. Trois tests interdisent au pipeline d'importer `research_engine` ou de
lire `knowledge_state.json`.

## 3. Invariants existants

| | Invariant | Mécanisme réel |
|---|---|---|
| **A** | Déterminisme | Le pipeline n'importe pas `research_engine` ni `default_search_backend` (`test_epistemic_state_integration:178`). Rejeu identique testé sur le ranking (`test_4_two_pipeline_runs_produce_the_same_ranking`) et sur `relevance()` (`test_relevance_is_deterministic`). |
| **B** | Traçabilité | `origin` porté depuis `normalize_article`, `url`/`title`/`date`/`source_type` conservés jusqu'à `admitted_findings`, historique append-only dans `knowledge_state.json` clé `opportunity_id:question_id`. |
| **C** | Verbatim | `assert_verbatim()` lève `HallucinatedEvidence` sur chaque finding (`research_engine:534`). Contrôle mécanique, pas déclaratif. |
| **D** | Pertinence ≠ preuve | Deux vocabulaires disjoints : `SOURCE_RELEVANT` (perception) contre `CLAIM_SUPPORTED` (observation) contre `KnowledgeState.SUPPORTED` (croyance consolidée). `KNOWLEDGE_TO_QUESTION_STATUS` refuse explicitement le raccourci `non trouvé → réfuté`. |
| **E** | Absence d'invention | Extraction seule, jamais générative. Backend absent → `NOT_EXECUTED`. Backend en erreur → note d'échec, aucun résultat fabriqué (`research_engine:501`). Collecteur mort → `continue  # a dead source is not a reason to invent results`. |
| **F** | Validation épistémique | Cinq conditions d'admissibilité dans `evidence_update._admit` + `MIN_INDEPENDENT_FAMILIES = 2`. Conflit jamais tranché silencieusement. |
| **G** | Décision | `ranking_engine` : l'état épistémique choisit la bande, la valeur business n'ordonne qu'à l'intérieur. Aucun score composite. L'humain décide via l'API. |

## 4. Point d'insertion possible

### La contamination est localisable

`relevance()` a cinq sites d'appel. Le chemin vers l'axe épistémique est
mécanique et vérifiable :

```
sites 1 et 2 (evidence_engine, problem_clustering)
      → relevance_score persisté dans memory/evidence.json
      → evidence_quality_gate:83   relevant = [... relevance_score >= RELEVANCE_FLOOR]
      → EVIDENCE / INDEPENDENCE / SOURCE_QUALITY / FRESHNESS
      → EPISTEMIC_STRENGTH                          ← CONTAMINATION
```

```
site 5 (research_engine._relevant)
      → SOURCE_RELEVANT (booléen, jeté après usage)
      → extraction verbatim → update_knowledge_state
      → _admit() ne consulte AUCUN score du finding :
        stance, excerpt, url, pertinence AU CLAIM (recalculée), informativité, dédup
      → admitted_findings ne conserve pas finding.confidence
      → PAS DE CONTAMINATION
```

Le site 5 est le seul dont la sortie est un booléen de porte, réévalué en aval
par des règles indépendantes.

### Les trois options

**Option A — pré-filtrage.** Le signal sémantique choisit quels documents sont
examinés ; la pertinence lexicale et l'admissibilité restent en aval. Occupe le
créneau du site 5. Conséquence : le sémantique ne peut qu'élargir ou restreindre
l'ensemble des candidats, jamais qualifier une preuve. C'est le seul placement
qui laisse les invariants A à G intacts. Coût : un vrai positif écarté au
pré-filtrage est perdu définitivement — le rappel devient dépendant d'un
composant opaque.

**Option B — remplacement de la pertinence lexicale.** Si appliqué aux sites 1
à 4, un score sémantique entre dans `relevance_score`, donc dans le Quality Gate,
donc dans `EPISTEMIC_STRENGTH`, donc dans la bande de priorité. La force
épistémique deviendrait fonction d'une similarité vectorielle non explicable.
Violerait A, D et F simultanément. Si appliqué au seul site 5, l'option B se
confond avec l'option A.

**Option C — perception parallèle.** Deux signaux indépendants alimentent un
ensemble de candidats. Architecturalement le plus proche de l'existant : le
projet applique déjà ce motif aux sources (`build_source_families` regroupe des
voix parallèles sans les fusionner en une seule vérité). Conséquence : impose de
décider une règle de combinaison — union, intersection, ou conservation des deux
verdicts séparés. Une union augmente le rappel et le bruit ; une intersection
fait l'inverse ; conserver les deux verdicts sans les agréger est le seul choix
qui n'introduit pas de score composite, ce que le projet a proscrit partout
ailleurs.

Aucune option n'est choisie ici.

## 5. Menaces

| # | Menace | Statut dans l'architecture actuelle |
|---|---|---|
| 1 | Non-déterminisme | Déjà présent et **déjà confiné** : le backend de recherche est réseau. Le confinement tient parce que le pipeline ne l'appelle pas. |
| 2 | Opacité | Nouveau. Aucun mécanisme existant ne produit un rapprochement inexplicable. `shared_terms` accompagne aujourd'hui chaque preuve — un cosinus n'a pas d'équivalent. **Menace la plus sérieuse.** |
| 3 | Dérive de modèle | Nouveau. Aucun champ ne porte de version de modèle nulle part dans le dépôt. |
| 4 | Dépendance externe | Précédent existant (API YouTube, Algolia, GitHub), traité par `CollectorError` et dégradation. |
| 5 | Faux rapprochements | Aggrave un défaut mesuré : ADV3 (« rapports de laboratoire » contre « rapports financiers », 0.6111) est déjà accepté par le moteur lexical. Un espace vectoriel les rapprocherait davantage. |
| 6 | Hallucination | Nulle pour un embedding : il ne produit pas de texte. Réelle pour un juge LLM, et elle apparaîtrait au point où le jugement remplacerait l'extrait verbatim — `assert_verbatim()` n'a rien à vérifier sur une justification générée. |
| 7 | Contamination épistémique | **Chemin exact identifié en §4.** Existe pour les sites 1 à 4, absent pour le site 5. |

## 6. Embedding vs LLM juge

| Critère | Embedding | LLM juge |
|---|---|---|
| Déterminisme | oui à modèle et version fixés | non (température, versions serveur) |
| Auditabilité | un vecteur, pas une explication | une justification lisible, mais générée donc invérifiable |
| Explicabilité | faible : « proche » sans dire pourquoi | apparente, et c'est le piège — elle a l'air d'une preuve |
| Risque d'hallucination | **nul** — ne produit pas de texte | réel |
| Dépendance externe | modèle local possible | souvent distant |
| Reproductibilité | par empreinte de modèle + entrée | difficile |
| Testabilité | scores stables, fixtures possibles | fixtures fragiles |
| Compatibilité | compatible au site 5 | incompatible partout où un extrait verbatim est exigé |

Le point structurant n'est pas la qualité mais la **nature de la sortie**. Un
embedding produit un nombre, que l'architecture sait déjà traiter comme un
signal faible. Un LLM produit du texte, et tout texte produit par le système est
précisément ce que `assert_verbatim()` existe pour interdire. Une justification
générée ressemblerait à une preuve sans en être une — le mode d'échec que ce
projet combat depuis le début.

Aucun modèle ni bibliothèque concrète n'est recommandé.

## 7. Invariants futurs

Les dix invariants proposés sont retenus. Sept sont déjà appliqués sous une
autre forme ; trois sont nouveaux. Quatre ajouts découlent de ce que montre le
dépôt.

| | Invariant | État |
|---|---|---|
| I1 | Un score de pertinence n'est pas une preuve | **déjà appliqué** — trois vocabulaires disjoints |
| I2 | Une similarité ne peut créer une information absente de la source | **déjà appliqué** — `assert_verbatim()` |
| I3 | Une source reste traçable jusqu'à son origine | **déjà appliqué** — `origin`, `url`, historique |
| I4 | Une sortie sémantique ne modifie pas directement le Knowledge State | **déjà appliqué au site 5** — `_admit` ne lit aucun score |
| I5 | Une sortie sémantique ne déclenche pas directement une action | **déjà appliqué** — l'humain décide via l'API |
| I6 | La validation épistémique reste indépendante de la pertinence | **déjà appliqué au site 5 ; VIOLÉ aux sites 1 à 4** (§4) |
| I7 | Un changement de modèle ne doit pas être invisible | **nouveau** |
| I8 | La version du backend doit être identifiable | **nouveau** |
| I9 | Les résultats doivent être rejouables avec leur configuration exacte | **nouveau** |
| I10 | Le système fonctionne sans la couche sémantique | **déjà appliqué** — `NOT_EXECUTED` sans backend |
| **I11** | Un signal sémantique ne peut jamais être persisté dans `memory/evidence.json` sous `relevance_score` | ajout — c'est le champ par lequel la contamination transiterait |
| **I12** | Un rapprochement sémantique doit porter les termes ou passages qui le motivent, ou être marqué inexplicable | ajout — parade à la menace 2, sans laquelle une preuve perd sa `shared_terms` |
| **I13** | Aucun score composite mêlant lexical et sémantique | ajout — le projet a proscrit les scores hybrides partout ailleurs |
| **I14** | Le sémantique ne peut qu'ÉLARGIR l'ensemble des candidats, jamais en retirer un qu'une méthode déterministe avait retenu | ajout — sinon une perte de rappel devient inexplicable et non reproductible |

## 8. Contrat conceptuel

Documentaire uniquement. **Non implémenté.**

```
semantic_relevance(problem_statement, source) -> SemanticSignal

SemanticSignal
    score            float
    backend          identifiant du backend
    model_version    version exacte
    input_hash       empreinte de (problem_statement, source)
    status           OK | UNAVAILABLE | ERROR | INVALID
    evidence_hint    passages ayant motivé le rapprochement, ou null
```

Ce que la sortie ne doit **jamais** contenir :

```
aucun claim factuel          aucune preuve
aucune décision              aucune action
aucun texte généré           aucun statut de knowledge state
aucune valeur écrite dans relevance_score
```

`status` est distinct de `score` pour la même raison que `UNKNOWN ≠ FALSE` :
« indisponible » n'est pas « non pertinent ».

## 9. Fail-safe

Le dépôt tranche déjà, à deux endroits :

```
research_engine:483   sans backend → NOT_EXECUTED, jamais une recherche simulée
research_engine:600   collecteur mort → continue, « a dead source is not a
                      reason to invent results »
```

La stratégie cohérente est donc :

```
sémantique indisponible → aucun signal sémantique → le pipeline continue
```

Et non le blocage. Justification tirée des invariants, non d'une préférence :
I10 l'exige, le précédent l'applique, et surtout l'absence de signal doit rester
distinguable d'un signal négatif — c'est `UNKNOWN ≠ FALSE` appliqué à la couche
de perception. Une indisponibilité silencieusement traitée comme « rien de
pertinent » ferait dire au système qu'il n'a rien trouvé alors qu'il n'a pas
cherché : exactement la faute que `NO_RESEARCH_PERFORMED` et
`UNASSESSABLE_NO_COMMON_VOCABULARY` ont été créés pour éviter.

Corollaire : le statut d'indisponibilité doit être **propagé et visible**, pas
absorbé. Un run sans couche sémantique n'est pas comparable à un run avec.

## 10. Verdict

```
SEMANTIC_LAYER_COMPATIBLE_WITH_CONSTRAINTS
```

Compatible, à quatre conditions qui découlent du code et non d'une préférence :

1. **Au site 5 uniquement** (`research_engine._relevant` ou en amont, en
   génération de candidats). Les sites 1 à 4 ouvrent un chemin mécanique vers
   `EPISTEMIC_STRENGTH`.
2. **Jamais persisté dans `relevance_score`** (I11).
3. **Élargissement seul** (I14) : le sémantique propose, il ne retranche pas.
4. **Dégradation ouverte et visible** : indisponible ≠ non pertinent.

Réserve non technique, qui n'appartient pas à cet audit : le refus des
embeddings est écrit dans trois modules du projet. Le lever est un arbitrage de
conception, pas une conséquence de ce rapport.

## Intégrité

```
tests                : 417 passed, 0 failed, 0 skipped
production_changed   : false
fichiers vérifiés    : 30 empreintes SHA-256 identiques avant/après
fichier créé         : benchmark/semantic_architecture_audit.md
installations        : aucune
```
