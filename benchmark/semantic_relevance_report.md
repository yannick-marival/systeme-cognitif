# Phase 19 — Prototype sémantique isolé : rapport expérimental

## 1. Hypothèse

> Une représentation sémantique permet-elle de détecter une relation pertinente
> entre un `problem_statement` et un contenu lorsque la formulation et le
> vocabulaire diffèrent suffisamment pour que les méthodes lexicales échouent ?

Motivée par la Phase 18 : sur six vrais positifs réels, les phrases justifiant
la pertinence couvrent **15 % de l'énoncé en médiane** (min 0.0769, max 0.3077),
tandis que le Jaccard global s'effondre à 0.0101–0.0404. Les deux méthodes
lexicales échouent sur les mêmes documents, par des mécanismes opposés.

**L'hypothèse n'a pas pu être testée.**

## 2. Backend

Aucun backend sémantique n'est disponible localement. Recherche exhaustive,
en lecture seule, sans installation ni téléchargement :

**Bibliothèques d'embedding** — toutes absentes :

```
sentence_transformers  torch      transformers  tensorflow  gensim
spacy                  sklearn    numpy         scipy       fasttext
flair                  onnxruntime tokenizers   huggingface_hub
openai                 anthropic  chromadb      faiss       annoy    hnswlib
```

L'absence de `numpy` et de `sklearn` est notable : même une analyse sémantique
latente (LSA/TF-IDF + SVD), qui aurait été un repli défendable, est hors
d'atteinte sans réimplémenter une décomposition matricielle — ce qui serait
une nouvelle heuristique écrite pour l'occasion, pas une représentation
sémantique éprouvée.

**Poids de modèles** — aucun. Caches `~/.cache/huggingface`, `~/.cache/torch`,
`~/.ollama`, `~/.lmstudio`, `~/.keras` : tous absents. Aucun fichier `.gguf`,
`.safetensors`, `.onnx` ou `.bin` de plus de 10 Mo.

**Runtime local** — aucun. `ollama`, `llama-server`, `llamafile`, `lms` :
absents du PATH.

**Infrastructure dans le dépôt** — aucune. Une seule occurrence du mot
« embedding » dans tout le code, et c'est une interdiction :

```
agents/evidence_update.py:40   NO LLM, no embeddings, no ML, no new network access
```

`requirements.txt` déclare quatre dépendances : `pytest`, `fastapi`,
`uvicorn`, `httpx`.

## 3. Corpus

Non utilisé. Les corpus étaient prêts et sont restés intacts :

| Jeu | n | réels | synthétiques | ambigus |
|---|---:|---:|---:|---:|
| `results.json` (benchmark principal) | 100 | 35 | 65 | 10 |
| `real_candidates.json` (challenge set) | 13 | 13 | 0 | 4 |

Aucune étiquette réécrite, aucun fichier de benchmark modifié.

## 4. Résultats

| Méthode | Precision | Recall | F1 | ROC-AUC | PR-AUC |
|---|---|---|---|---|---|
| Jaccard | 93.3 % | 25.5 % | 40.0 % | — | — |
| Option D | 100.0 % | 36.4 % | 53.3 % | — | — |
| **Semantic** | **non mesuré** | **non mesuré** | **non mesuré** | **non mesuré** | **non mesuré** |

Les valeurs Jaccard et Option D sont reprises de la Phase 17 ; elles n'ont pas
été recalculées. La ligne sémantique est vide parce qu'aucun score n'a été
produit. Elle n'est pas remplie par estimation.

## 5. Cas récupérés

Aucun. Rien n'a été exécuté.

## 6. Faux positifs

Aucun. Rien n'a été exécuté.

## 7. Cas réels

`real_001` à `real_006` n'ont pas été soumis à une méthode sémantique. Leurs
statistiques lexicales, établies en Phase 18, restent la seule mesure
disponible :

| id | mots | couverture locale du gold | Jaccard global |
|---|---:|---:|---:|
| `real_001` | 622 | 0.1538 | 0.0128 |
| `real_002` | 180 | 0.0769 | 0.0266 |
| `real_003` | 284 | 0.1538 | 0.0241 |
| `real_004` | 193 | **0.3077** | 0.0404 |
| `real_005` | 585 | 0.0769 | 0.0101 |
| `real_006` | 345 | 0.1538 | 0.0229 |

## 8. Robustesse à la longueur

Non testée pour la sémantique. Les mesures lexicales antérieures tiennent :
le Jaccard décroche au-delà d'environ 30 mots de contenu ; la couverture par
phrase d'Option D est indifférente à la longueur du document mais dépend de la
densité lexicale de la phrase porteuse.

## 9. Limites

La limite dominante est l'absence de backend, qui rend les autres théoriques.
Restent, pour mémoire, celles déjà établies : corpus de 100 cas dont 65 %
synthétiques, familles `TP_LONG` / `TP_BURIED` / `TN_KITCHEN_SINK` entièrement
synthétiques dans le benchmark principal, six vrais positifs réels seulement,
et cas comme labels produits par le même agent dont le correctif est jugé.

## 10. Verdict

```
BLOCKED_NO_LOCAL_SEMANTIC_BACKEND
```

---

## Point de décision à trancher avant toute Phase 20

Débloquer cette phase suppose une installation ou un téléchargement, tous deux
interdits ici. Mais la décision n'est pas seulement pratique : elle heurte une
contrainte fondatrice du projet, écrite dans trois modules —

```
agents/evidence_update.py:40      NO LLM, no embeddings, no ML, no new network access
agents/experiment_validation.py:36  NO LLM HERE, by design
agents/research_engine.py:31      NO LLM HERE
```

— et le déterminisme qui en découle est ce qui rend le pipeline reproductible
et auditable.

Autrement dit : même si l'hypothèse sémantique se vérifiait, l'adopter en
production reviendrait à lever une règle que toute l'architecture épistémique
présuppose. C'est un arbitrage de conception, pas un choix technique, et il
appartient au propriétaire du projet.

Ce rapport ne recommande aucune option, ne propose aucun moteur hybride et
n'engage aucune suite.

## Intégrité

```
tests                     : 417 passed, 0 failed, 0 skipped
production_changed        : false
fichiers protégés         : 8 empreintes SHA-256 identiques avant/après
fichiers créés            : benchmark/semantic_relevance_report.md (ce fichier)
installations             : aucune
téléchargements           : aucun
appels réseau             : aucun
```
