# Benchmark de pertinence — Jaccard vs Option D

Mesure comparative à **paramètres figés**. Ne modifie aucun code de production.

## Reproduire

```bash
python benchmark/build_benchmark.py        # construit + annote + fige les labels
python benchmark/run_relevance_benchmark.py # execute les deux algorithmes + metriques
```

Aucune dépendance réseau. Déterministe : deux exécutions donnent le même résultat.

## Ordre imposé

`build` écrit les cas **et** leurs labels, puis leur empreinte dans `label_commit.txt`.
`run` revérifie ces empreintes avant de scorer et s'interrompt si un label a bougé.
C'est ce qui rend « annoté avant de regarder » vérifiable plutôt que déclaré.

## Données

| Élément | Valeur |
|---|---|
| Sources | `memory/articles.json` (20), `memory/collected_articles.json` (33) |
| Cas | 100 (35 réels, 65 synthétiques) |
| Énoncés | S1 = pipeline (`opp_cluster_0001`, 13 mots) · S2 = verbatim de `a20` |
| Langue | anglais (celle de toutes les données réelles) |
| Réseau | aucun |

## Algorithmes, paramètres figés

```
Jaccard   evidence_engine.relevance() ≥ 0.12  ET  ≥ 2 mots partagés  (titre + corps)
Option D  research_engine._relevant() : ∃ phrase, couverture ≥ 0.30 ET ≥ 2 mots partagés
```

Les deux appellent les fonctions de production telles quelles.

## Limite majeure

`TP_LONG`, `TP_BURIED` et `TN_KITCHEN_SINK` — 50 cas sur 100 — sont **entièrement
synthétiques**, parce que le dépôt ne contient aucun document long *et* pertinent :
les 16 documents de plus de 100 mots portent tous sur la QA de chapitres d'un livre.
Or `TP_LONG` et `TP_BURIED` sont précisément les familles où Option D est censée
gagner. La famille qui la favorise est donc celle qui a été fabriquée. Le
rembourrage utilise de la vraie prose (corps d'issues GitHub sans rapport), jamais
du texte généré, mais cela ne supprime pas le biais.

Les cas ont été écrits et annotés par le même agent dont le correctif est jugé,
après qu'il ait mesuré les deux moteurs. `annotator` est enregistré par cas pour
permettre de ventiler les résultats le jour où un annotateur indépendant relabellise.

## Fichiers

| Fichier | Rôle |
|---|---|
| `case_matrix.json` | spécification des familles et prédictions déclarées à l'avance |
| `annotation_schema.json` | schéma JSON d'un enregistrement annoté |
| `build_benchmark.py` | génération + annotation + gel |
| `relevance_benchmark.json` | les 100 cas annotés |
| `label_commit.txt` | empreintes SHA-256 des labels |
| `run_relevance_benchmark.py` | scoring + métriques |
| `results.json` | cas + scores des deux moteurs |
