# Phase 18 — notes d'annotation du corpus réel

## Règle d'annotation appliquée

> Le document parle-t-il de produire, exporter ou automatiser des rapports
> financiers/comptables, ou de la pénibilité de le faire à la main ?

Décidée par **lecture du contenu**, avant tout calcul. Aucun label ne dépend
de Jaccard ni d'Option D. Les statistiques (`buried_stats`) sont calculées
après le gel des labels et n'ont servi à aucune décision d'annotation.

## Provenance

Deux sources, dans cet ordre :

1. `memory/collected_articles.json` (33 documents déjà stockés) — **aucun**
   candidat `TP_LONG` ou `TP_BURIED` exploitable. Les 16 documents de plus de
   100 mots sont des issues GitHub gabarisées portant sur la QA de chapitres
   d'un manuel de comptabilité ; la meilleure phrase de chacun partage au
   maximum 3 mots sur 13 avec l'énoncé, et aucune ne traite du sujet.
2. Collecte ciblée sur l'énoncé S1 via les collecteurs du projet
   (`github_collector`, `hackernews_collector`), 5 requêtes dérivées de S1 —
   51 documents distincts, dont 47 de plus de 100 mots.

Aucune collecte générale du web. Aucun texte modifié, allongé ou inséré.

## Vérification de non-troncature

Les textes de `collected_articles.json` font 6 200 à 7 458 caractères : les
collecteurs ne tronquent pas. Re-télécharger les URLs déjà stockées
n'apporterait aucun contenu supplémentaire — c'est pourquoi cette voie a été
écartée plutôt que tentée.

## Le résultat qui compte

| id | famille | mots | phrases | couverture locale du gold | Jaccard global |
|---|---|---:|---:|---:|---:|
| `real_001` | TP_LONG | 622 | 194 | 0.1538 | 0.0128 |
| `real_002` | TP_LONG | 180 | 28 | 0.0769 | 0.0266 |
| `real_003` | TP_BURIED | 284 | 98 | 0.1538 | 0.0241 |
| `real_004` | TP_BURIED | 193 | 35 | **0.3077** | 0.0404 |
| `real_005` | TP_LONG | 585 | 321 | 0.0769 | 0.0101 |
| `real_006` | TP_LONG | 345 | 132 | 0.1538 | 0.0229 |

**Une seule phrase gold réelle sur six atteint 0.30.** Médiane : 0.1538.

Dans le benchmark synthétique de la Phase 17, les phrases gold de `TP_LONG`
atteignaient jusqu'à 1.0000 — parce que je les avais construites à partir de
textes qui reformulent l'énoncé. Une phrase réellement écrite par un humain
sur ce sujet couvre environ **15 %** de l'énoncé, pas 30 % et encore moins
100 %.

## Ce que cela implique

Le `TP_LONG` à 40 % de rappel mesuré en Phase 17 est un artefact de
construction. Sur des phrases réelles, le seuil de 0.30 est au-dessus de ce
que le langage naturel produit habituellement.

Le Jaccard global, lui, s'effondre bien à 0.0101–0.0404 sur ces documents :
son défaut est confirmé sur données réelles. Les deux moteurs échoueraient
donc sur la quasi-totalité de ces six cas, pour des raisons opposées.

Ceci n'est pas un scoring : c'est la statistique d'annotation exigée par
l'étape 5. Le scoring formel relève d'une phase ultérieure.

## Biais résiduel

Cas et labels produits par le même agent dont le correctif est jugé. Le champ
`annotator` permet de ventiler le jour où un annotateur indépendant
relabellise. Les 13 cas réels sont peu nombreux mais non fabriqués : leur
texte est celui de documents publics identifiables par URL.
