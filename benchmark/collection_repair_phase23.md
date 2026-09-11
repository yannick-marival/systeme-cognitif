# Phase 23 — Réparation de la chaîne de collecte et de perception

## Verdict

```
PERCEPTION_PARTIALLY_IMPROVED
```

Les trois défauts corrigeables l'ont été et l'amélioration est mesurée. Deux
sources restent bloquées par une configuration externe que je n'ai pas
contournée.

## 1. Problèmes identifiés en Phase 22

| # | Problème | Mesure |
|---|---|---|
| 1 | Requête GitHub → HTTP 504 | 0/15, alors qu'une requête simple répond |
| 2 | YouTube livre des extraits tronqués | médiane 124 caractères, 10 mots ; un item à 0 |
| 3 | HTML brut devient des mots de contenu | 4 posts HN sur 8 ; 2 faux positifs sur 2 paires acceptées |
| 4 | Reddit → HTTP 403 | 0/15 |
| 5 | Meta → token absent | 0/15 |
| 6 | Trois échecs distincts, un seul état affiché | « echec » indifférencié |

## 2-4. Corrections et justifications

### GitHub — décomposition de la requête `OR`

`_expand_or_query()` découpe une requête `OR` en une requête simple par terme,
**en conservant tous les qualificateurs** :

```
is:issue "by hand" OR "manually" OR "so much time" in:title,body     → 504
                              ↓
is:issue in:title,body "by hand"
is:issue in:title,body "manually"
is:issue in:title,body "so much time"                                → 15 résultats
```

Aucun terme n'est abandonné — c'est une décomposition, pas une troncature. Les
résultats sont fusionnés et dédupliqués par id d'issue. Une requête qui échoue
est ignorée ; si **toutes** échouent, l'erreur remonte, pour que « source
injoignable » ne ressemble jamais à « rien trouvé ». Une requête sans `OR`
passe inchangée : les appelants existants ne voient aucune différence.

### YouTube — un résultat de recherche n'est pas un document

`search.list` tronque `snippet.description`. `_full_snippets()` appelle
`videos.list` (étape officielle de la même API, 50 ids par appel, 1 unité de
quota) et récupère la description complète.

En cas d'échec de l'enrichissement, l'extrait est **conservé tel quel et
étiqueté** `content_status = PREVIEW`, jamais complété par du texte inventé.
Deux constantes distinguent désormais les deux natures : `CONTENT_FULL` et
`CONTENT_PREVIEW`.

Effet mesuré sur YouTube seul : médiane **10 → 88 mots** de contenu.

### Normalisation — nettoyage du texte

`strip_html()` dans `agents/collectors/base.py`, appliqué au titre et au texte
de **tous** les collecteurs. Placé à la frontière de normalisation, donc aucun
moteur en aval n'a été modifié.

Ordre du traitement : balises retirées **avant** décodage des entités, sinon un
`&lt;p&gt;` écrit par un auteur deviendrait une balise qu'on supprimerait
ensuite. Un test verrouille ce point.

Second passage : suppression des **URL en clair** du corps du texte. Le premier
correctif a éliminé `href`, `nofollow` et `rel` — vérifié à zéro occurrence —
mais `http`, `www` et `com` subsistaient, venant de liens en clair présents dans
19 articles sur 38. `http` figure explicitement dans les jetons que l'étape 3
exige d'éliminer. L'URL propre de l'article reste dans son champ `url` : aucune
traçabilité n'est perdue.

### Reddit et Meta — non corrigés, volontairement

```
REDDIT = BLOCKED_BY_EXTERNAL_CONFIGURATION
META   = SOURCE_MISCONFIGURED
```

Le collecteur Reddit envoie **déjà** un User-Agent descriptif et documente
honnêtement le blocage. Aucun mécanisme OAuth n'existe dans le projet. Je n'ai
pas essayé de variantes d'en-tête : franchir un 403 en faisant varier son
identité est du contournement, pas une correction — et c'est la ligne que je
n'ai franchie à aucun moment de ce projet.

Meta exige un token absent. Je n'en fabrique pas et ne désactive rien.

### Orchestrateur — trois états distincts

`classify_failure()` sépare `SOURCE_MISCONFIGURED` (problème d'opérateur) de
`SOURCE_UNAVAILABLE` (problème du monde), et `SOURCE_ACTIVE mais 0 résultat`
est journalisé à part. Trois sources mortes affichées identiquement se lisaient
comme « le monde est vide ».

## 5-6. Funnel avant / après

Mêmes requêtes, mêmes limites, mêmes conditions.

| Étape | Phase 22 | Phase 23 | Variation |
|---|---:|---:|---:|
| Demandes (5 × 15) | 75 | 75 | = |
| **Résultats reçus** | 23 | **37** | **+14 (+61 %)** |
| **Contenus exploitables** (≥10 mots) | 16 | **35** | **+19 (+119 %)** |
| Uniques après dédup | 23 | 37 | +14 |
| Candidats détectés | 19 | 36 | +17 |
| Clusters | 17 | 18 | +1 |
| **Sources actives** | 2/5 | **3/5** | +1 |

## 7. Qualité avant / après

| Indicateur | Phase 22 | Phase 23 |
|---|---|---|
| Mots de contenu (médiane) | 12 | **135** |
| Mots de contenu (min / max) | 5 / 413 | 7 / 1304 |
| Contenus < 10 mots | 7/23 (**30 %**) | 2/37 (**5 %**) |
| Jetons HTML/URL résiduels | 4/8 posts HN (**50 %**) | 10/37 (**27 %**) |
| `href` / `nofollow` / `rel` | présents | **0 occurrence** |
| Doublons | 0 | 0 |
| URLs distinctes | 23/23 | 37/37 |
| Plateformes distinctes | 2 | **3** |

Le volume **et** la qualité **et** la diversité progressent ensemble. Aucun
seuil n'a été abaissé, aucun doublon créé, aucun texte généré.

## 8. Sources toujours indisponibles

| Source | État | Cause | Action |
|---|---|---|---|
| reddit | `SOURCE_UNAVAILABLE` | HTTP 403, accès non authentifié refusé | aucune — exige OAuth |
| meta_ad_library | `SOURCE_MISCONFIGURED` | `META_AD_LIBRARY_TOKEN` absent | aucune — exige un token |
| apify | non branché | absent de `run_collectors.SOURCES` | signalé, non modifié |

## 9-10. Tests

```
avant : 447 passed, 0 failed, 0 skipped
après : 463 passed, 0 failed, 0 skipped   (+16)
```

`tests/test_collection_repair.py` couvre : décomposition `OR`, conservation des
qualificateurs, fusion et déduplication multi-requêtes, survie d'une requête
qui échoue, remontée d'erreur quand toutes échouent, absence de fabrication,
enrichissement YouTube, dégradation honnête étiquetée, charge utile malformée,
suppression du balisage, non-tokenisation des entités, entité littérale
préservée, idempotence, distinction des trois états de source, et non-régression
des sept seuils de décision.

Aucun test existant modifié ou affaibli. Le test YouTube préexistant a révélé un
défaut de robustesse réel (`videos.list` renvoyant un `id` non-chaîne) : j'ai
corrigé le collecteur, pas le test.

## 11. Invariants vérifiés

```
MIN_RELEVANCE = 0.12          RELEVANCE_FLOOR = 0.12
MIN_SHARED_CONTENT_WORDS = 2  MIN_PROBLEM_COVERAGE = 0.30
MIN_RELEVANT_EVIDENCE = 3     MIN_INDEPENDENT_EVIDENCE = 2
MIN_PLATFORMS = 2
```

`relevance()`, `research_engine._relevant()`, `EPISTEMIC_STRENGTH`, le
clustering, le ranking et la qualification business sont **inchangés**. Les 47
tests d'isolation des Phases 20-21, dont ceux qui interdisent la contamination
indirecte de l'épistémique, restent verts.

## 12. Intégrité

```
production_changed = true   (périmètre collecte uniquement)

agents/collectors/base.py             strip_html + content_status
agents/collectors/github_collector.py décomposition OR + fusion + dédup
agents/collectors/youtube_collector.py enrichissement videos.list
run_collectors.py                     classify_failure + états distincts
memory/opportunities.json             réécrit par pytest (horodatages seuls)
```

Tous les autres fichiers ont une empreinte SHA-256 identique.
`memory/opportunities.json` diffère uniquement par `consolidated_at`,
`qualified_at`, `created_at`, `updated_at` — régénérés par `run_pipeline.run()`
que `pytest` exécute. Vérifié en Phase 22 : l'empreinte du contenu hors
horodatage est stable.

## 13. Limites restantes

- **`com` subsiste dans 10 articles sur 37.** Il provient de noms de domaine
  écrits sans schéma (« acme.com »), souvent des noms d'entreprise. Les
  retirer supprimerait du contenu réel : je m'arrête là plutôt que de nettoyer
  au-delà de ce qui est démontré nuisible.
- **Le taux de singletons ne bouge pas : 88 % → 89 %.** Attendu : la collecte a
  été réparée, pas le regroupement. Les requêtes visent des sujets différents
  selon la source, ce qui décourage mécaniquement le clustering inter-plateforme.
  `MIN_PLATFORMS = 2` reste donc difficile à satisfaire, et **ce seuil n'a pas
  été touché**.
- **Aucune opportunité retenue** sur ce lot. Ce n'était pas l'objectif de la
  phase, et l'obtenir aurait exigé d'assouplir des règles de décision.
- **Mesures non déterministes** : deux exécutions consécutives ont donné 38 puis
  37 articles. Les chiffres du funnel sont des ordres de grandeur, pas des
  constantes.
- **`content_status` n'est renseigné que par YouTube.** GitHub et Hacker News
  renvoient un corps complet, mais ne le déclarent pas explicitement.
- Un seul lot, un seul jeu de requêtes.
