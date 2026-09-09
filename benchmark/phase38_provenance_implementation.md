# PHASE 38 — IMPLÉMENTATION DE LA PROVENANCE PRIMAIRE

```
PRIMARY_PROVENANCE_IMPLEMENTED = YES
tests : 463 → 490   (+27, 0 échec)
mutants : 3/3 tués, 3/3 restaurés
fichiers modifiés : 8, tous dans le périmètre autorisé
```

---

## 1. Décisions D38-11 à D38-15 appliquées

| Décision | Application concrète | Où |
|---|---|---|
| **D38-11** — run id unique par exécution | `new_run_id()` = horodatage UTC + 8 hexadécimaux d'UUID. `intent_id` et `query_id` sont déclarés dans le plan et stables ; seul le run id bouge. | `run_collectors.py` |
| **D38-12** — historique inchangé | `normalize_article` n'écrit la clé `provenance` **que si** une provenance est fournie. Aucun `PROVENANCE_ABSENT`, aucun `None` sérialisé. Testé par T3. | `base.py` |
| **D38-13** — pas d'extension sur document déjà présent | La fusion au dédoublonnage ne s'applique qu'aux documents ajoutés **pendant l'exécution en cours** (`collected_this_run`). Un document déjà sur disque est laissé strictement intact. | `run_collectors.py` |
| **D38-14** — aucune collecte réseau | Les 6 collecteurs sont exercés par injection de charges utiles. Zéro appel HTTP dans toute la phase. | `tests/test_provenance.py` |
| **D38-15** — Reddit non câblé | Voir §7. Le principe a été appliqué aussi au flux HN et au *trending* YouTube, qui relèvent du même cas. | §7 |

### Mesure de conformité D38-13 à signaler

La suite de tests réécrit `memory/evidence_quality.json` et `memory/opportunities.json` — comportement **préexistant** de tests qui appellent `run_pipeline.run()`, sans rapport avec la Phase 38. Mesuré avant toute modification. J'ai restauré `memory/` par `git checkout` après **chaque** exécution de la suite. État final : `0` écart. Le nouveau test T10 ne contribue pas à cet effet : il redirige `run_pipeline.MEMORY` vers un `tmp_path`.

---

## 2. Diff conceptuel par fichier

### `agents/collectors/base.py` — le point de perte, réparé

Trois ajouts, aucun retrait.

```python
PROVENANCE_FIELDS = ("intent_id","query_id","query","platform",
                     "collection_run_id","collected_at")

def build_provenance(*, …) -> dict      # refuse un champ vide (ValueError)
def merge_provenance(existing, incoming) -> list
def normalize_article(…, provenance: Optional[dict] = None)
    → if provenance: article["provenance"] = [provenance]
```

*Justification.* La Phase 37 a localisé la perte à `:95-99` : la signature ne pouvait pas recevoir la requête. C'est le seul endroit à réparer, et le seul réparé.

`build_provenance` **lève** sur un champ manquant plutôt que de le combler. Une provenance à moitié remplie a l'air reconstructible et ne l'est pas — c'est exactement le piège dans lequel la Phase 36 est tombée avec `theme_of`.

La provenance est attachée comme **liste** dès le départ (registre STEP 3), même quand elle ne contient qu'une entrée : un événement de collecte est un élément, pas la valeur entière du champ.

### `agents/collectors/github_collector.py` — les deux pièges

```python
sub_provenance = dict(provenance, query=sub_query) if provenance else None
…
known = merged.get(article["id"])
if known is None:      merged[article["id"]] = article
elif sub_provenance:   known["provenance"] = merge_provenance(…)
```

*Justification.* La chaîne du caller n'est **jamais envoyée** à GitHub : `_expand_or_query` la décompose et chaque partie est demandée séparément. Enregistrer la requête du caller attribuerait un document à une requête qui n'a jamais été exécutée. Et `merged.setdefault` supprimait la seconde réponse sans trace — la même disparition silencieuse que celle mesurée en Phase 37 §9.

Sans provenance, la branche `elif` ne s'exécute pas : le comportement est identique à l'ancien `setdefault`. Testé.

### `agents/collectors/youtube_collector.py` — un seul point de construction

`_to_article` reçoit la provenance ; `_search` la lui passe **dans ses deux branches** (extrait tronqué et description complète issue de `_full_snippets`). Aucun second mécanisme.

### `agents/collectors/hackernews_collector.py`, `meta_ad_library_collector.py`

Propagation directe de la requête réellement envoyée. Aucun contenu de requête modifié.

### `agents/collectors/apify_collector.py` — conversion, pas duplication

Le dict `article["provenance"]` existant devient une **entrée de la liste**, et `actor_input` — absent jusqu'ici — y est ajouté :

```python
execution = {"collected_via":"apify","actor_id":…,"actor_input":…,
             "author":…,"language":…}
article["provenance"] = merge_provenance(article.get("provenance"), [execution])
```

*Décision à signaler.* `actor_input` est un **dictionnaire structuré**, pas une chaîne de recherche. Le sérialiser dans le champ `query` déguiserait un mécanisme d'exécution en recherche topique — la fausse symétrie que D38-15 rejette pour Reddit. Il reste donc dans l'entrée d'exécution, distincte de l'entrée de plan. Un document Apify collecté sous un plan porte deux entrées : *ce qui était cherché* et *comment cela a été exécuté*.

### `run_collectors.py` — le plan

`SOURCES` devient une liste de `Source(name, collect, kwargs, intent_id=None, query_id=None)`. `Source(*source)` accepte encore un 3-uplet nu, donc les appelants existants sont inchangés.

**Les requêtes sont littéralement inchangées.** Seuls un `intent_id` et un `query_id` leur ont été attachés. La chaîne de requête est lue depuis `kwargs` et non recopiée dans le plan : une seule source de vérité, donc la provenance enregistrée ne peut pas diverger de la requête envoyée.

La conception d'un plan plus fin (la Phase 37 a conclu que 3 intentions pour un corpus entier est bien trop grossier) appartient à la Phase 39 et n'est **pas** faite ici.

### `tests/test_apify_collector.py` — 4 assertions

`article["provenance"]["author"]` → `article["provenance"][0]["author"]`. Seule l'indexation change ; aucune assertion n'est affaiblie ni supprimée. C'est le cas « signature réellement incompatible » prévu au §3 du protocole.

---

## 3. Preuve intent → document, sur sortie réelle

Exécution de `run_collectors.run()` avec backends injectés, écriture redirigée hors du dépôt :

```
PLAN
   hackernews  intent=INT-MANUAL-WORK  query_id=Q-HN-MANUAL-01
   github      intent=INT-MANUAL-WORK  query_id=Q-GH-MANUAL-01

document : hackernews_10e86e888d88   « Manual spreadsheet work »
   entrée 1  intent_id         INT-MANUAL-WORK
             query_id          Q-HN-MANUAL-01
             query             spend hours manually spreadsheet
             platform          hackernews
             collection_run_id run-20260907T211343Z-b0dbef30
             collected_at      2026-09-07T21:13:43Z

document : github_833587332617      « Doing it by hand every week »
   entrée 1  query  is:issue in:title,body "by hand"
   entrée 2  query  is:issue in:title,body "manually"
   entrée 3  query  is:issue in:title,body "so much time"
             (mêmes intent_id, query_id, collection_run_id)
```

Trois faits que cette sortie établit, et qui sont le but de la phase :

1. **La chaîne est reconstructible depuis le document seul.** Aucun fichier annexe, aucune table en prose — le défaut exact relevé en Phase 37 §12 pour `theme_of`.
2. **Une issue GitHub porte trois entrées** — les trois sous-requêtes que la requête OR de production produit réellement. `setdefault` en aurait gardé une.
3. **Les deux documents partagent le même `intent_id` sur deux plateformes.** C'est la propriété que la Phase 37 §17 avait identifiée comme manquante : une famille multi-source devient identifiable depuis la provenance, sans GOLD, sans lecture.

Un seul `collection_run_id` pour toute l'exécution (D38-11).

---

## 4. Tests

```
avant  : 463 passed
après  : 490 passed        (+27, aucun échec, aucun skip)
```

Progression étape par étape, suite complète relancée à chaque fois :

| Étape | Résultat |
|---|---|
| STEP 1 carrier | 463 passed — aucun collecteur touché |
| STEP 2 builder | 463 passed |
| STEP 3 fusion | 19 tests de provenance verts **avant** tout câblage |
| STEP 4A Hacker News | 482 passed |
| STEP 4B Meta Ad Library | 482 passed |
| STEP 4C GitHub | 482 passed |
| STEP 4D YouTube | 482 passed |
| STEP 4F Apify | 2 échecs attendus → 4 assertions réindexées → 482 passed |
| STEP 5 plan | 482 passed |
| STEP 6 dédoublonnage | 482 passed |
| T7–T10 | 490 passed |

**Deux erreurs de ma part, dans les tests, pas dans le code :**

- T7 : j'avais écrit les sous-requêtes attendues sans les qualificatifs. `_expand_or_query` fait `" ".join(qualifiers + group)`, donc la valeur correcte est `is:issue in:title,body "by hand"`. Corrigé en relisant le code, pas en recopiant la sortie.
- T10 : les dossiers portent un horodatage de génération qui diffère entre deux exécutions. La comparaison neutralise désormais les horodatages ISO — l'assertion porte sur la provenance et sur rien d'autre.

Un identifiant cyrillique s'était glissé dans un nom de fonction de test ; corrigé.

---

## 5. Mutations

Mutation Python avec restauration en `try/finally`. Aucun PowerShell.

| Mutation | Attendu | Résultat |
|---|---|---|
| attachement supprimé (`base.py`) | T2/T6/T7 | **T2 2 failed · T6 2 failed · T7 1 failed · T8 1 failed** |
| `sub_query` → requête caller | T7 | **T7 1 failed · T8 1 failed** |
| `merged.setdefault` restauré | T8 | **T8 1 failed · T7 1 failed** |
| après restauration | tout vert | **T2/T6/T7/T8 passed** |

Deux couplages non prévus, tous deux corrects :

- Le mutant 2 tue **aussi** T8 : avec la requête du caller, les entrées des sous-requêtes deviennent strictement identiques et la fusion les réduit à une seule. La perte d'information est donc doublement détectée.
- Le mutant 3 tue **aussi** T7 : sans fusion, la seconde provenance n'arrive jamais jusqu'à l'assertion.

Aucun mutant équivalent. Aucun mutant laissé dans le dépôt (vérifié par empreintes après restauration).

---

## 6. Éléments volontairement absents

- **Historique sans provenance** — les 33 documents de `memory/collected_articles.json` et les corpus des Phases 25 à 34 restent tels quels. Leur absence de provenance est un énoncé vrai sur la façon dont ils ont été collectés.
- **Aucune migration de `memory/*.json`** — 0 écart en fin de phase.
- **Aucune collecte réelle** — zéro appel réseau.
- **Le plan de 10 à 20 intentions n'est pas conçu** — Phase 39.
- **Aucun benchmark H3, aucune famille, aucune annotation GOLD.**
- **Aucun embedding.**
- **Reddit** — voir ci-dessous.

---

## 7. Known limitation — Reddit

Le collecteur Reddit **ne porte pas de provenance de requête topique** dans cette phase (décision D38-15, option 2).

`subreddit` est un mécanisme de sélection par **communauté**, pas par **sujet**. Aucune chaîne de recherche n'est envoyée : l'URL est un listing `/r/<sub>/new.json`. L'inscrire comme `query` créerait une fausse symétrie entre sélection par sujet et sélection par tribune — et cette asymétrie serait **invisible dans la provenance**. Une future famille candidate recevrait, du côté Reddit, des documents choisis par lieu pendant que GitHub et YouTube en fournissent choisis par sujet, ce qui contaminerait la construction GOLD-free et l'évaluation de `INTER_SOURCE_RECALL`.

Aucune représentation de substitution n'a été fabriquée. Aucun champ hors schéma n'a été introduit. Le comportement de collecte de Reddit est inchangé.

**Le même raisonnement a été appliqué à deux autres modes**, qui relèvent exactement du même cas :

| Mode | Sélectionne par | Provenance de requête |
|---|---|---|
| `hackernews._feed` (firehose) | récence | non câblé |
| `youtube._trending` | audience | non câblé |
| `reddit.collect` (listing) | communauté | non câblé (D38-15) |

Ce n'est pas une extension de D38-15 à de nouveaux cas de ma décision : c'est la même distinction sujet / non-sujet, appliquée là où elle se présente. Les trois modes sont commentés dans le code avec cette raison.

Une évolution future pourra donner à Reddit une véritable requête de recherche topique (l'API de recherche Reddit existe). Hors périmètre Phase 38.

---

## 8. Intégrité

```
PRIMARY_PROVENANCE_IMPLEMENTED = YES
PRODUCTION_BEHAVIOR_CHANGED    = FALSE
RELEVANCE_ENGINE_CHANGED       = FALSE
THRESHOLDS_CHANGED             = FALSE
BASELINE_CHANGED               = FALSE
HISTORICAL_CORPUS_CHANGED      = FALSE
GOLD_USED                      = FALSE
H3_EXECUTED                    = FALSE
EMBEDDINGS_EXECUTED            = FALSE
NETWORK_COLLECTION_EXECUTED    = FALSE
PROTOCOL_CHANGED               = FALSE
```

Vérifications effectuées :

- 79 empreintes SHA-256 relevées avant travaux, recomparées après : **8 fichiers modifiés**, tous dans le périmètre du §3, **0 violation**.
- Fichiers interdits (`evidence_engine`, `research_engine`, `problem_clustering`, `opportunity_validation`, `evidence_update`, `evidence_quality_gate`, `run_pipeline.py`, `api/`, `memory/*.json`, `benchmark/phase30bis_corpus/*`) : **aucun modifié**.
- Seuils relus littéralement : `MIN_SHARED_CONTENT_WORDS = 2`, `MIN_RELEVANCE = 0.12`, `DUPLICATE_TEXT_SIMILARITY = 0.6`, `MIN_PROBLEM_COVERAGE = 0.30`, `RELEVANCE_FLOOR = 0.12`. **Inchangés.**
- `memory/` : **0 écart**.
- Suite complète finale : **490 passed**.

*Réserve honnête sur `PRODUCTION_BEHAVIOR_CHANGED = FALSE`.* Deux comportements changent réellement lorsqu'une provenance est fournie : GitHub fusionne au lieu d'écraser, et `run_collectors` fusionne pour les documents ajoutés dans l'exécution en cours. Sans provenance — c'est-à-dire pour tout appelant existant — le comportement est strictement identique, et T8 le vérifie. La sortie du pipeline est inchangée, prouvée par T10 sur le corpus réel.

---

```
PHASE 38 = COMPLETE
```

Aucune action de Phase 39 n'a été lancée.
