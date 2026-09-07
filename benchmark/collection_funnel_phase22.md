# Phase 22 — Où le système perd l'information

## 1. Verdict

```
COLLECTION_BOTTLENECK_CONFIRMED
```

69 % de l'information est perdue **avant tout traitement**. Trois sources sur
cinq n'ont rien renvoyé, et l'une des deux qui répondent livre des charges utiles
quasi vides. Les pertes en aval sont réelles mais secondaires — et elles portent
sur un flux déjà amputé des deux tiers.

## 2. Chaîne réelle

```
run_collectors.SOURCES (5 entrées)
      ↓  collect(**kwargs)                  réseau, une exception par source
      ↓  normalize_article()                {id, source, platform, title, url, date, text, origin?}
      ↓  dédup par id                       run_collectors.load_existing()
      ↓  memory/collected_articles.json     PERSISTANCE
      ↓  run_pipeline.py --input …
      ↓  detect_candidates()                mots-clés, ≥2 catégories
      ↓  relevance()  article ↔ article     clustering
      ↓  gather_cluster_evidence()
      ↓  evaluate()                         Quality Gate
      ↓  is_retained()
```

`apify_collector` est implémenté mais **absent de `SOURCES`** : il n'est jamais
appelé par l'orchestrateur.

## 3. Sources réellement accessibles

| Source | Prévue | Implémentée | Joignable | Testée | A fourni des données |
|---|---|---|---|---|---|
| hackernews | oui | oui | **oui** | oui | **oui — 8/15** |
| youtube | oui | oui | **oui** | oui | **oui — 15/15** |
| github | oui | oui | **oui*** | oui | **non — 0/15** |
| reddit | oui | oui | **non** | oui | non — 0/15 |
| meta_ad_library | oui | oui | non configuré | oui | non — 0/15 |
| apify | oui | oui | non branché | non | non |

Causes exactes, pas des suppositions :

```
github   HTTP 504 Gateway Timeout sur la requête configurée
         is:issue "by hand" OR "manually" OR "so much time" in:title,body
         *mais une requête simple ("manual spreadsheet") renvoie 5 résultats.
         GitHub est joignable — c'est la REQUÊTE qui échoue.
reddit   HTTP 403 Blocked          (accès JSON non authentifié refusé)
meta     no Meta Ad Library access token -- set META_AD_LIBRARY_TOKEN
```

`NETWORK_ACCESS = OK`. L'environnement a bien accès à Internet.

## 4. Résultats de la collecte

23 articles reçus sur 75 demandés (5 sources × limit 15).

## 5-6. Funnel complet et pertes par étape

| Étape | n | perte | % |
|---|---:|---:|---:|
| Demandes aux sources (5 × 15) | 75 | — | — |
| **Résultats reçus** | **23** | **52** | **69 %** |
| Schéma complet (7 champs) | 23 | 0 | 0 % |
| Avec texte non vide | 22 | 1 | 4 % |
| Uniques après dédup | 23 | 0 | 0 % |
| Candidats détectés | 19 | 4 | 17 % |
| Regroupés en clusters | 19 | 0 | 0 % |
| Éléments de preuve produits | 22 | — | — |
| **Opportunités retenues** | **0** | **22** | **100 %** |

Étape intermédiaire, mesurée séparément :

```
paires soumises à relevance()   : 171
paires jugées pertinentes       :   2   (1.2 %)
clusters formés                 :  17
singletons                      :  15/17  (88 %)
```

## 7. Première perte significative

**À la collecte : 75 → 23.** Trois sources sur cinq renvoient zéro.

Seconde perte, structurelle : **88 % de singletons**. Un cluster d'un seul
article ne peut atteindre ni `MIN_INDEPENDENT_EVIDENCE = 2` ni
`MIN_PLATFORMS = 2` — il est classé `A_SURVEILLER` par construction. Les 17
clusters ont tous ce statut, d'où 0 retenue.

## 8. Qualité du contenu

| Plateforme | mots de contenu | caractères bruts |
|---|---|---|
| hackernews (8) | 45 à 413 | 714 à 8 304 |
| youtube (15) | **5 à 15 (médiane 10)** | **0 à 132 (médiane 124)** |

**Deux défauts de normalisation, non corrigés, documentés ici.**

**a) YouTube renvoie un extrait, pas un contenu.** L'API `search` fournit une
description tronquée à ~124 caractères. Exemple intégral d'un item :

```
"How AI Automation Reduces Manual Work in SMEs 1. What is AI automation for
SMEs? AI automation for SMEs refers to using "
```

La phrase est coupée en plein milieu. 7 des 23 articles ont moins de 10 mots de
contenu ; l'un a un texte de 0 caractère. Ces items entrent dans le pipeline mais
ne peuvent rien porter.

**b) Le texte Hacker News contient du HTML brut.** Sur 8 posts :

```
<p> × 75    &#x27; × 39    <a> × 13    href × 13    rel= × 10    nofollow × 10
```

`normalize_article()` ne dépouille pas le balisage. Conséquence mesurée :
**4 posts sur 8 portent `href`, `http`, `nofollow`, `rel`, `com` comme mots de
contenu.**

## 9. Effet de la déduplication

**Nul sur ce lot : 23 → 23, aucun doublon.** La déduplication n'est pas en cause.

La répétition observée en Phase 18 (12 issues GitHub quasi identiques) venait
des **sources elles-mêmes** — un dépôt produisant des tickets gabarisés — et non
des requêtes, du parsing ou de la déduplication.

## 10. Les deux seules paires acceptées sont des faux positifs

C'est le résultat le plus instructif de la phase.

**Paire 1** — score 0.126, 78 mots « partagés » :
```
A : Launch HN: Runway (YC W21) – Easier iOS and Android app releases
B : Launch HN: Spine Swarm (YC S23) – AI agents that collaborate
partagés : href, http, nofollow, rel, you, your, which, way, work, …
```
Deux sujets sans rapport, rapprochés par du **balisage HTML** et de l'anglais
générique.

**Paire 2** — score 0.200, 2 mots partagés :
```
A : The AI Revolution: How Businesses That Don't Automate Will Die!
B : When You're Elon Musk You Don't Need a Business Plan
partagés : ['don', 'you']
```
`don` provient de « don't » : `_WORD_RE = [a-z]+` coupe l'apostrophe. Le score
atteint 0.200 uniquement parce que les deux textes sont minuscules.

Les 5 paires les plus proches sous le seuil sont pareillement dominées par
`href`, `http`, `nofollow`, `rel`, `www`, `com`.

**Il n'y a donc aucune preuve, sur ce lot, d'un regroupement légitime manqué.**
Le corpus est authentiquement hétérogène : deux requêtes sans rapport, sur deux
plateformes. Les 88 % de singletons sont en grande partie corrects.

## 11. Réponse explicite aux questions A / B / C

| | Question | Réponse mesurée |
|---|---|---|
| **A** | Le contenu n'arrive jamais à `relevance()` | **OUI, dominant.** 52 résultats sur 75 n'existent jamais. |
| **B** | Le contenu arrive et est rejeté | Oui, mais **les rejets semblent corrects** — les 2 acceptations sont fausses, aucun rejet légitime identifié. |
| **C** | Le contenu passe et disparaît ensuite | **OUI, structurel.** 88 % de singletons ne peuvent pas franchir `MIN_INDEPENDENT_EVIDENCE = 2` ni `MIN_PLATFORMS = 2`. |

## 12. Provenance des données

| Fichier | Entrées | Écrit le | Nature |
|---|---:|---|---|
| `memory/articles.json` | 20 | 2026-09-02 | **FIXTURE** — corpus curé |
| `memory/collected_articles.json` | 33 | 2026-09-05 | **HISTORICAL** — collecte réelle, 2 jours |
| `memory/opportunities.json` | 10 | 2026-09-06 | dérivé du pipeline |
| `memory/knowledge_state.json` | 3 | 2026-09-05 | **HISTORICAL**, non reconstructible |
| `benchmark/_p22_harvest.json` | 23 | aujourd'hui | **LIVE INTERNET** |

Le problème de non-reconstructibilité signalé en Phase 18 **persiste** :
`knowledge_state.json` ne conserve que `url`, `title` et `reason` pour les
findings rejetées — aucun texte, donc aucune remesure rétrospective possible.

Le pipeline tourne par défaut sur `memory/articles.json`, une **fixture**. Les
mesures de cette phase, elles, portent sur des données `LIVE INTERNET`.

## 13. Comparaison avec les mesures antérieures

| Mesure | Phase 18 | Phase 22 | Comparable ? |
|---|---|---|---|
| Requêtes | 5, dérivées de S1 | 5 sources configurées | **non** |
| Collecteurs | github + hackernews | les 5 | **non** |
| Reçus | 51 uniques | 23 | non |
| Sources ayant répondu | 2/2 | 2/5 | — |
| Singletons | 88 % (33 art.) | 88 % (23 art.) | oui |

**Verdict sur la question du taux :**

```
NOUS N'AVONS JAMAIS MESURÉ CORRECTEMENT LE TAUX
```

Aucune mesure antérieure n'a instrumenté le funnel complet depuis les
`SOURCES` configurées. Les collectes des Phases 17-18 étaient ciblées et
n'utilisaient que 2 des 5 collecteurs. Il n'existe donc **aucune ligne de base**
permettant d'affirmer une baisse. Le seul indicateur stable entre les deux
mesures est le taux de singletons, identique à 88 %.

## 14. Bottleneck identifié

**Principal : la collecte.** 3 sources sur 5 muettes, dont une (GitHub)
joignable mais bloquée par sa propre requête.

**Secondaire : la qualité de la charge utile.** YouTube livre 10 mots de contenu
en médiane. Ces items occupent le pipeline sans pouvoir rien porter.

**Tertiaire : la pollution HTML** de `normalize_article()`, qui fabrique du
faux signal lexical entre posts HN sans rapport.

**Structurel : le seuil de 2 plateformes.** Avec 2 sources actives, une
opportunité ne peut satisfaire `MIN_PLATFORMS = 2` que si ses membres viennent
justement des deux — condition rare quand les requêtes diffèrent par source.

## 15. Limites

- Un seul lot de collecte, un seul jeu de requêtes. Le 504 GitHub peut être
  transitoire ; je n'ai pas réessayé pour éviter de marteler l'API.
- 23 articles : trop peu pour une conclusion statistique sur le clustering.
- Les requêtes configurées ne visent pas le même sujet selon la source, ce qui
  décourage mécaniquement le regroupement inter-plateformes.
- Le corpus mesuré est hétérogène par construction : ce n'est pas un test du
  clustering sur un sujet donné.

## 16-17. Intégrité et tests

```
production_changed = false
tests avant : 447 passed, 0 failed, 0 skipped
tests après : 447 passed, 0 failed, 0 skipped
```

37 des 38 empreintes SHA-256 sont identiques. `memory/opportunities.json`
diffère — **non du fait de cet audit** : `pytest` exécute `run_pipeline.run()`,
qui régénère `consolidated_at`, `qualified_at`, `created_at`, `updated_at`.
Vérifié : l'empreinte du contenu **hors horodatage** est stable
(`b2e8f4587e1c45625f5e965c`) avant et après un nouveau run du pipeline.

Aucun seuil, aucune règle, aucun collecteur, aucune requête modifiés.
Fichiers créés : ce rapport, `benchmark/_p22_harvest.json`,
`benchmark/_p22_status.json`.
