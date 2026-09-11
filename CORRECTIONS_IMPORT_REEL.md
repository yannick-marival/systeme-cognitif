# Corrections import réel — 2026-09-11

## Objectif

Deux blocages ont été corrigés sans modifier les règles épistémiques du Cognitive Kernel :

1. import volumineux Source/Observation rendu performant et idempotent ;
2. compteurs eBay `created_listing_count` bornés comme observations transversales, jamais comme série historique d'offre.

## Correction 1 — import Kernel

- `CognitiveKernel.batch()` diffère l'écriture disque et persiste atomiquement un lot une seule fois.
- Une exception dans un lot annule uniquement les événements non persistés de ce lot.
- Chaque capture importée reçoit une empreinte déterministe `ingest_fingerprint`.
- Une relance exacte réutilise les `source_id` / `observation_id` existants et n'ajoute aucun événement.
- Compatibilité avec les observations réelles déjà importées avant l'ajout de l'empreinte lorsqu'un `source_record_id` est disponible.
- Le rapport CLI distingue maintenant captures traitées, créations et réutilisations.

## Correction 2 — temporalité eBay

Les enregistrements `created_listing_count` sont des classes d'âge calculées à partir des annonces encore observables/rankées lors d'une collecte actuelle. Ils sont donc soumis notamment au biais de survie et au biais de ranking/top-K.

Le moteur les marque désormais :

- `time_series_eligible = false`
- `temporal_role = CROSS_SECTIONAL_LISTING_AGE_BUCKET`

`opportunity_engine.temporal.summarize()` refuse d'en calculer une vitesse et `detect_timing_gap()` refuse une supply velocity portant cette restriction.

Le readiness report expose aussi explicitement :

`MARKETPLACE_TEMPORAL_MODE: CROSS_SECTIONAL_ONLY`

Cette restriction ne rend pas le dataset eBay invalide : il reste utilisable comme observation actuelle de l'offre et pour ses champs directs, mais pas comme historique de croissance de l'offre.

## Validation exécutée

- Suite complète : **574 tests réussis, 0 échec**.
- Triplet réel : 265 Search Trend + 205 Marketplace + 1711 Community.
- Premier import réel : 2181 Sources + 2181 Observations, environ **1.55 s** dans l'environnement de test.
- Deuxième import exact : **0 création**, **2181 réutilisations**, aucun événement supplémentaire, environ **1.48 s**.
- Journal après les deux exécutions : **4362 événements** (2181 Sources + 2181 Observations), donc aucune duplication inter-run.

## Fichiers de code modifiés

- `cognitive_kernel/kernel.py`
- `opportunity_engine/sensors.py`
- `opportunity_engine/real_data_exports.py`
- `opportunity_engine/real_data_validation.py`
- `opportunity_engine/temporal.py`
- `opportunity_engine/asymmetry.py`
- `run_opportunity_engine.py`
- `tests/test_real_data_imports.py`
- `tests/test_real_import_safety_fixes.py`
- `OPPORTUNITY_ENGINE_LIMITATIONS.md`
- `ARCHITECTURE_COGNITIVE_PERSISTENCE.md`

Aucun secret ni fichier `.env` n'est inclus dans l'archive corrigée.
