# PHASE 37 — AUDIT DE PROVENANCE

## RÉSUMÉ EXÉCUTIF

La requête existe à l'entrée de chaque collecteur, elle sert à construire l'appel
HTTP, elle est encore dans la portée locale à l'instant exact où le document est
créé — et elle est perdue là, en un point unique : `normalize_article()`
(`agents/collectors/base.py:95-134`) n'a pas de paramètre pour la recevoir.
Rien en aval ne détruit de provenance : `run_collectors.py` sérialise le
dictionnaire entier, `run_pipeline.py` ne réécrit jamais les articles, et les
corpus de benchmark ont exactement les mêmes 8-9 champs que la mémoire de
production. Les benchmarks n'ont donc rien détruit : la provenance de requête
n'a jamais existé sur un document.
Exploitable sans GOLD aujourd'hui : `phase34_theme_of.json`, produit à la
collecte, et dont le couple (thème, plateforme) est en bijection avec les 9
requêtes listées dans `phase34_corpus_expansion.md:18-28`. Cela reconstruit la
requête — mais en `DERIVED`, jamais en `PRIMARY`.
Insuffisant pour H3 : une cellule de requête est **mono-plateforme par
construction**, donc grouper par requête produit des familles à source unique.
Le minimum manquant n'est pas un champ mais un couple : un `intent_id` partagé
entre plateformes **et** un plan de requêtes assez fin. Une modification du
pipeline est nécessaire ; elle est petite et a déjà deux précédents dans le code.

---

## 1. Question scientifique

> Où la provenance de collecte existe-t-elle actuellement dans le pipeline,
> quelles informations sont conservées ou perdues, et quelle est la quantité
> minimale de provenance nécessaire pour permettre ultérieurement une
> construction de benchmark H3 sans fuite de GOLD ?

## 2. Périmètre inspecté

7 collecteurs, `agents/collectors/base.py`, `run_collectors.py`,
`run_pipeline.py`, `agents/research_engine.py`, `agents/opportunity_consolidation.py`,
`memory/articles.json`, `memory/collected_articles.json`, les 4 corpus versionnés
de `benchmark/phase30bis_corpus/`, les 20 artefacts de travail `/tmp/p2*–p3*`,
et les rapports des Phases 34 à 36.

## 3. READ-ONLY integrity check

```
repository inspectable            : YES
working tree status               : NOT CLEAN (14 fichiers NON SUIVIS, rapports
                                    et corpus des phases 32-36 ; zéro fichier
                                    suivi modifié)
collectors identifiable           : YES (7)
Phase 34 data located             : YES
raw collection artifacts located  : NO  (voir §12 — le script de collecte de la
                                    Phase 34 n'existe pas dans le dépôt)
document structures identifiable  : YES
query → result → document traceable : NO
existing Phase 37 report          : NO
production integrity              : VERIFIED (0 fichier suivi modifié)
```

## 4. Pipeline réel de collecte

```
SOURCES (run_collectors.py:53-73)   1 requête littérale par plateforme, en dur
        ↓  requête = paramètre de fonction
collecteur.collect(query=…)          la requête est une variable locale
        ↓  urlencode → GET
réponse brute                        JSON de l'API, en mémoire seulement
        ↓
normalize_article(**8 kwargs)        ← POINT DE PERTE UNIQUE
        ↓                              aucun paramètre ne peut porter la requête
document {id,source,platform,title,url,date,text,origin?,content_status?}
        ↓  run_collectors.py:120-122  dédoublonnage par id, premier arrivé gagne
memory/collected_articles.json       le dict entier est sérialisé tel quel
        ↓  run_pipeline.py:64         lecture seule, aucune réécriture d'article
corpus / benchmark                   mêmes champs, à l'identique
```

## 5. Collecteurs inspectés

| Collecteur | Paramètre de collecte | Dans la portée au moment de `normalize_article` ? | Transmis ? |
|---|---|---|---|
| `github_collector.py` | `query`, puis `sub_query` | OUI (`:68` boucle, `:90` appel) | NON |
| `hackernews_collector.py` | `query` | OUI (`:39` → `:52`) | NON |
| `youtube_collector.py` | `query` | NON dans `_to_article` — saut supplémentaire (`:96` → `:44`) | NON |
| `reddit_collector.py` | `subreddit` | OUI | **OUI**, via `origin="reddit:r/…"` |
| `meta_ad_library_collector.py` | `search_terms` | OUI (`:48` → `:80`) | NON |
| `apify_collector.py` | `actor_id`, `actor_input` | `actor_id` OUI, `actor_input` NON | `actor_id` **OUI** |
| `base.py` | — | — | contrat sans requête |

Deux précédents déjà présents dans le dépôt, à ne pas réinventer :

- `apify_collector.py:204-212` attache un dict `article["provenance"]` **après**
  `normalize_article()`, avec le commentaire « Additive provenance: extra keys
  are ignored by every downstream consumer ». Il porte `collected_via` et
  `actor_id`, mais pas `actor_input` — donc la campagne, pas la requête.
- `research_engine.py:206-235` définit `ResearchFinding`, qui porte `query`,
  `retrieved_at`, `url`, `source`, avec la docstring « Always carries its
  provenance ». C'est une structure de niveau P3 — mais sur la branche
  recherche, jamais atteinte : `run_pipeline.py:168` appelle
  `consolidate(opportunity, {})`.

**Ces deux précédents prouvent que la conservation de provenance est déjà
compatible avec l'architecture, additive, et sans migration.**

## 6. Structures de données inspectées

Aucune dataclass ni modèle Pydantic pour l'article : c'est un `dict` construit
en un seul endroit, `normalize_article()`. Signature exhaustive
(`base.py:95-99`) :

```
platform, external_id, title, url, text, date, timestamp, source, origin, content_status
```

Recherche exhaustive des noms `query / search_query / search_term / keyword /
campaign / batch / collector / provenance / metadata / theme / topic /
collected_at / rank / page` dans le code de production : les seules occurrences
sont celles du §5 plus les clés d'URL des API. **Aucun champ équivalent sous un
autre nom.**

## 7. Matrice de provenance fichier par fichier

| Fichier | Rôle | Entrée | Sortie | Provenance présente | Provenance perdue | Source de l'information |
|---|---|---|---|---|---|---|
| `agents/collectors/base.py` | crée le document | 10 kwargs | dict 7-9 champs | `url`, `external_id`→`id`, `origin`, `date` | **requête, rang, horodatage de collecte, paramètres** | signature `:95-99`, corps `:119-134` |
| `github_collector.py` | requête + création | `query`, `limit` | articles | idem base | `query`, `sub_query` | `:64`, `:68`, `:90` |
| `hackernews_collector.py` | requête + création | `query`, `limit` | articles | idem base | `query` | `:39-41`, `:52` |
| `youtube_collector.py` | requête + création | `query`, `region_code` | articles | idem base, + `content_status` | `query`, `region_code` | `:96-99`, `:44-56` |
| `reddit_collector.py` | listing + création | `subreddit` | articles | + paramètre de collecte dans `origin` | requête au sens strict (aucune) | `:36` |
| `meta_ad_library_collector.py` | requête + création | `search_terms` | articles | idem base | `search_terms`, `countries` | `:48`, `:80` |
| `apify_collector.py` | actor + création | `actor_id`, `actor_input` | articles + `provenance{}` | `collected_via`, `actor_id`, `author`, `language` | `actor_input` | `:176`, `:194`, `:206-212` |
| `run_collectors.py` | orchestre, dédoublonne, persiste | `SOURCES` | `collected_articles.json` | sérialise le dict entier — **ne perd rien** | conserve la 1re occurrence seulement | `:53-73`, `:120-131` |
| `run_pipeline.py` | consomme | JSON d'articles | dossiers | lecture seule — **ne perd rien** | — | `:64`, `:226-231` |
| `agents/research_engine.py` | branche recherche | `query` | `ResearchFinding` | **`query` + `retrieved_at`** | inatteignable en production | `:206-235`, `:594-595` |
| `memory/collected_articles.json` | mémoire de collecte | — | 33 docs | 8 champs | requête | mesuré |
| `phase34_corpus.json` | corpus benchmark | — | 109 docs | 9 champs | requête | mesuré |
| `phase34_theme_of.json` | étiquette de campagne | — | 109 → A/B/C | **thème** | requête exacte | mesuré, mtime = celui du corpus |
| `phase34_corpus_expansion.md` | rapport | — | prose | **les 9 requêtes littérales** | lien machine vers les documents | `:18-28` |

## 8. Provenance disponible à chaque étape

| Étape | Information disponible | Conservée ? | Où ? |
|---|---|---|---|
| Requête | chaîne exacte, plateforme, limite, sous-requêtes GitHub | OUI, en mémoire | variable locale |
| Réponse | payload complet, rang implicite, total | NON | jamais matérialisée |
| Création document | tout ce qui précède **plus** l'item | **NON** | `normalize_article()` n'a pas de canal |
| Persistance | ce que porte le dict | OUI, intégralement | `collected_articles.json` |
| Corpus | idem | OUI, intégralement | `benchmark/phase30bis_corpus/` |

## 9. Provenance perdue à chaque étape

```
réponse → document       : requête, sous-requête, rang, page, horodatage de collecte,
                           paramètres (regionCode, sort, order, per_page)
document → persistance   : RIEN (le dict entier est écrit)
persistance → corpus     : RIEN (champs identiques, mesuré sur 4 corpus)
```

Perte secondaire, distincte : `run_collectors.py:121` n'ajoute un article que
s'il est absent. Un document retourné par deux requêtes ne garderait donc que
la **première**. Toute provenance future doit être **multi-valuée**, ou le
dédoublonnage doit fusionner les provenances.

## 10. Statut P0–P4 de chaque fichier

```
base.py                        P1   champ : aucun pour la requête
                                    créé dans : normalize_article():119
                                    perdu dans : le même appel — pas de canal
                                    preuve : signature :95-99, 10 kwargs, zéro requête

github_collector.py            P1   champ : sub_query (local)
                                    créé dans : :68 · perdu dans : :90
hackernews_collector.py        P1   champ : query · créé :39 · perdu :52
youtube_collector.py           P1   champ : query · créé :96 · perdu :44 (_to_article)
meta_ad_library_collector.py   P1   champ : search_terms · créé :48 · perdu :80

reddit_collector.py            P2   champ : origin="reddit:r/<sub>" · créé :36
                                    le paramètre de collecte EST le sous-reddit,
                                    donc conservé — cas particulier, non généralisable

apify_collector.py             P2   champ : provenance.actor_id · créé :206
                                    actor_input (la requête réelle) perdu au même endroit

run_collectors.py              P1   ne perd rien, n'ajoute rien
run_pipeline.py                P1   ne perd rien, n'ajoute rien
research_engine.py             P3   champ : ResearchFinding.query :208 + retrieved_at
                                    STRUCTURELLEMENT INATTEIGNABLE :
                                    run_pipeline.py:168 = consolidate(opportunity, {})

memory/*.json                  P1
phase31/34_corpus.json         P1
phase34_theme_of.json          P2
phase34_corpus_expansion.md    P3-DERIVED (prose, aucun lien machine)
```

Aucun niveau supérieur n'est attribué sans le mécanisme concret ci-dessus.

## 11. Analyse de `theme_of`

`phase34_theme_of.json` : 109 clés, 109 documents du corpus, **0 orphelin, 0
manquant**. `mtime` identique à la seconde près à celui de `phase34_corpus.json`
(17:03:22) — les deux ont été écrits par la même opération.

Le rapport de la Phase 34 (`:16-28`) documente 9 requêtes, **avant exécution**,
une par (thème, plateforme). La table croisée mesurée sur le corpus :

```
A : hackernews 15 · github 15 · youtube 15   (45)
B : hackernews  3 · github 15 · youtube 15   (33)
C : hackernews  1 · github 15 · youtube 15   (31)
```

9 cellules non vides, 9 requêtes documentées, une par cellule : la
correspondance **cellule → requête est bijective**.

Réponses aux trois questions du §12 du protocole :

- **Quand `theme_of` est-il créé ?** À la collecte, simultanément au corpus.
- **Était-il disponible avant toute annotation humaine ?** OUI — les requêtes
  étaient documentées avant exécution, et la lecture de plausibilité de la
  Phase 34 est postérieure et porte sur les *partenaires*, pas sur le thème.
- **Est-il assez fin pour identifier la provenance de collecte ?** À la
  granularité du **couple** (thème, plateforme), OUI. Du thème seul, NON.

Classement : `theme_of` est une **provenance de campagne (P2)**, authentique et
antérieure au GOLD. Combiné à la table du rapport, il donne une provenance de
requête **`DERIVED`**, pas `PRIMARY`.

## 12. Traçabilité Phase 34

Chaîne testée :

```
document X → theme_of[X]        OUI   (109/109)
theme_of[X] + platform → cellule OUI   (9 cellules)
cellule → requête originale      OUI, mais uniquement via la table en prose
                                 de phase34_corpus_expansion.md:18-28
```

Trois fragilités à consigner :

1. Le lien cellule → requête n'existe que dans un **fichier Markdown**. Aucun
   artefact machine ne relie un document à sa requête.
2. **Le script de collecte de la Phase 34 n'existe pas dans le dépôt** —
   recherche exhaustive : `theme_of` et `phase34` n'apparaissent que dans des
   `.md` et des `.json`, dans aucun `.py`. Le corpus n'est donc **pas
   régénérable**, et l'attribution des thèmes n'est pas re-vérifiable.
3. `theme_of` est un `dict id → thème`, donc **mono-valué par construction** :
   un document retourné par les requêtes de deux thèmes ne peut porter qu'une
   étiquette, et rien n'indique laquelle a gagné.

## 13. Traçabilité Phases 29–35

Les 20 artefacts `/tmp/p25*–p36*` existent encore et ont été inspectés. Champs
des corpus historiques :

```
p25_decision_corpus.json  62 docs   content_status,date,id,origin,platform,source,text,title,url
p29_corpus.json           67 docs   idem
phase31_corpus.json       71 docs   idem
phase34_corpus.json      109 docs   idem
memory/collected_articles 33 docs   idem sans content_status
memory/articles.json      20 docs   idem sans content_status ni origin
```

**Identiques.** La provenance de requête est absente partout, y compris dans la
mémoire de production. Réponse à la question du §14 du protocole :

```
1. toujours été absente        ← C'EST LE CAS
2. existé puis été perdue      NON
3. conservée ailleurs          NON (sauf theme_of, Phase 34 uniquement)
4. reconstruite ultérieurement NON
```

**Les benchmarks n'ont détruit aucune information.** Le manque est en amont, et
il est d'origine.

## 14. Provenance primaire / dérivée / inférée

```
PRIMARY   url, external_id → id, origin, date de publication, platform,
          content_status, provenance.actor_id (apify), origin=r/<sub> (reddit)
DERIVED   theme_of → requête, via la table de phase34_corpus_expansion.md
          (bijection vérifiée, mais support en prose et corpus non régénérable)
INFERRED  toute reconstitution requête→document pour les phases 25 à 33
```

Conformément au §15 du protocole, la provenance `DERIVED` de la Phase 34 **ne
prouve pas** que le pipeline conservait la requête. Il ne la conservait pas.

## 15. Niveau 1 — existant

`id` déterministe, `url`, `platform`, `source`, `origin` (éditeur dans la
plateforme), `date` de publication, `content_status`, `provenance{}` d'apify,
`ResearchFinding.query` (inatteignable), `theme_of` (hors production).

## 16. Niveau 2 — manquant

Requête exacte · sous-requête effective (GitHub la fabrique et la perd) ·
identifiant d'intention partagé entre plateformes · horodatage de collecte
distinct de la date de publication · rang dans les résultats · paramètres de
collecte · **multi-valuation** (un document, plusieurs requêtes).

## 17. Niveau 3 — nécessaire pour H3

C'est ici que l'audit contredit l'attente initiale.

Une requête est **spécifique à une plateforme** : la table de la Phase 34
comporte 9 requêtes, une par (thème, plateforme). Grouper par requête exacte
produit donc, mécaniquement, des familles **mono-plateforme** :

```
A/github 15 · A/hackernews 15 · A/youtube 15 · B/github 15 · B/hackernews 3
B/youtube 15 · C/github 15 · C/hackernews 1 · C/youtube 15
3186 triplets intra-cellule — tous mono-plateforme
```

Or la question ouverte depuis la Phase 29 est `INTER_SOURCE_RECALL = 0/28` :
relier des documents de **plateformes différentes**. Une famille mono-source
est aussi ce que l'indépendance des preuves écarte (brief §9, rappelé dans
`base.py:105-111` : cinq issues du même dépôt sont une voix, pas cinq).

**Ajouter un champ `query` ne suffit donc pas.** Il faut deux niveaux :

```
intent_id  déclaré AVANT collecte, PARTAGÉ par les requêtes des N plateformes
query      la chaîne exacte envoyée à une plateforme donnée
```

et, séparément du schéma, un **plan de requêtes plus fin**. La Phase 34 avait
3 intentions pour 109 documents (36 docs/intention). Pour que les familles
candidates soient annotables sans explosion combinatoire, il faut des
intentions de l'ordre de 5 à 15 documents toutes plateformes confondues — soit
un ordre de grandeur de 10 à 20 intentions, pas 3.

## 18. Schéma minimal conceptuel

Dérivé de l'audit, pas supposé.

```
OBLIGATOIRE
  intent_id      identifiant de l'intention de recherche, déclaré avant collecte,
                 commun aux requêtes des différentes plateformes
                 → sans lui : pas de famille multi-source GOLD-free
  query          chaîne exacte envoyée (pour GitHub : la SOUS-requête, pas l'OR)
                 → sans elle : intent_id n'est pas vérifiable, on retombe sur
                   une étiquette non auditable comme theme_of
  collected_at   horodatage de collecte, distinct de la date de publication
                 → sépare les exécutions, et distingue une absence d'un échec
  multi-valuation  la provenance est une LISTE d'entrées, pas un scalaire
                 → sans elle, run_collectors.py:121 fige la première requête

UTILE
  rank           rang dans les résultats — permet de contrôler un biais d'ordre
  params         regionCode, sort, order, per_page — reproductibilité
  query_plan_id  identifiant de l'exécution du plan

SUPERFLU pour cette question
  author, language, page, total_results, en-têtes HTTP
```

Rien à créer ex nihilo : `apify_collector.py:206` montre le mécanisme
(dictionnaire additif après `normalize_article`, ignoré en aval), et
`ResearchFinding` montre le vocabulaire (`query` + `retrieved_at`).

## 19. Test de suffisance GOLD-free

> Avec les métadonnées actuellement conservées, peut-on constituer des familles
> candidates GOLD-free à une granularité assez fine pour éviter l'explosion
> combinatoire de la Phase 36 ?

```
NO
```

Justification par les fichiers observés :

- En **production**, aucun document ne porte d'étiquette de regroupement autre
  que `platform`, `source` et `origin` : `NO` sans réserve.
- Sur le **corpus 34**, `theme_of` + la table du rapport reconstruisent la
  requête et ramènent la population de 45 à 15 documents — mais chaque cellule
  est **mono-plateforme**, donc inutilisable pour la question multi-source. Le
  seul regroupement multi-plateforme disponible reste le thème : 31 à 45
  documents, exactement la population qui a produit les 7 176 triplets
  candidats de la Phase 36.

La granularité gagnée et la granularité nécessaire ne sont donc **pas la même
dimension** : on gagne en finesse en perdant l'inter-source.

## 20. Risques de fuite de GOLD

Testé contre le critère du §13 : l'information doit être déterminée **avant**
toute annotation.

```
platform, origin, url, date, content_status   PAS de fuite (produits par la collecte)
theme_of                                       PAS de fuite (requêtes documentées
                                               avant exécution, écrit avec le corpus)
intent_id / query / collected_at (futurs)      PAS de fuite si et seulement si le plan
                                               de requêtes est gelé AVANT la collecte
p29_families.json                              FUITE — construit en lisant pour annoter
phase34_retained_candidates.json               FUITE PARTIELLE — la sélection des
                                               partenaires inclut une lecture de titre
                                               (phase34_corpus_expansion.md:50-57)
```

Point de vigilance : un `intent_id` **rétro-attribué** à des documents déjà
collectés serait `INFERRED`, donc inadmissible. Il n'a de valeur que déclaré
avant la collecte.

## 21. PROTOCOL AMENDMENTS REQUIRED

```
AMENDMENT_ID     : A37-1
RÈGLE ACTUELLE   : Phase 36, filtre structurel « >= 2 plateformes » par famille,
                   hérité de l'indépendance des preuves (brief §9) et de la
                   question INTER_SOURCE_RECALL de la Phase 29. Le
                   pré-enregistrement de la Phase 35 ne l'énonce pas.
PROBLÈME OBSERVÉ : cette règle décide seule du verdict du §19. Une requête est
                   spécifique à une plateforme ; le regroupement par provenance
                   est donc mono-source par construction.
PREUVE           : phase34_corpus_expansion.md:18-28 (9 requêtes, une par couple),
                   table croisée mesurée §11, 3186 triplets intra-cellule §17.
CONSÉQUENCE      : si multi-plateforme est obligatoire → NO, et il faut un
                   intent_id partagé plus un plan de requêtes plus fin.
                   Si mono-plateforme est admissible → PARTIAL, et le corpus 34
                   fournit déjà 9 cellules de <= 15 documents, sans collecte
                   nouvelle.
OPTION(S)        : (1) multi-plateforme obligatoire — fidèle à la question du
                   cycle, impose la Phase 38 ;
                   (2) H3 testable d'abord en intra-plateforme, l'inter-source
                   étant une seconde étape — testable plus tôt, mais ne répond
                   pas à INTER_SOURCE_RECALL ;
                   (3) les deux, en déclarant l'intra-plateforme comme contrôle.
RECOMMANDATION   : option (1). H3 a été formulée pour expliquer un échec
                   inter-source ; un test intra-plateforme mesurerait autre chose.
DÉCISION UTILISATEUR : PENDING
```

```
AMENDMENT_ID     : A37-2
RÈGLE ACTUELLE   : Phase 36 conclut « aucune requête de collecte n'est conservée
                   avec les documents ».
PROBLÈME OBSERVÉ : exact au niveau du document, incomplet au niveau du corpus :
                   pour le corpus 34, la requête est reconstructible
                   bijectivement via (theme_of, platform).
PREUVE           : §11 et §12 du présent rapport.
CONSÉQUENCE      : le constat de la Phase 36 reste valide comme cause de l'échec
                   (le gain de finesse est mono-plateforme), mais sa formulation
                   laisse croire que rien n'est reconstructible.
OPTION(S)        : (1) noter au dossier que la provenance est DERIVED et
                   mono-plateforme, sans rouvrir la Phase 36 ;
                   (2) rouvrir la Phase 36.
RECOMMANDATION   : option (1). La conclusion BENCHMARK INSUFFISANT ne change pas.
DÉCISION UTILISATEUR : PENDING
```

```
AMENDMENT_ID     : A37-3
RÈGLE ACTUELLE   : aucune — le corpus de la Phase 34 est traité comme un artefact
                   stable et vérifié.
PROBLÈME OBSERVÉ : le script qui l'a produit n'existe pas dans le dépôt. Le corpus
                   n'est pas régénérable et l'attribution des thèmes n'est pas
                   re-vérifiable indépendamment.
PREUVE           : recherche exhaustive — « theme_of » et « phase34 » n'apparaissent
                   dans aucun fichier .py du dépôt.
CONSÉQUENCE      : `theme_of` est une provenance P2 crédible (horodatage identique
                   au corpus, requêtes documentées avant exécution) mais
                   invérifiable par ré-exécution.
OPTION(S)        : (1) l'accepter en le déclarant non reproductible ;
                   (2) exiger que toute collecte future versionne son script.
RECOMMANDATION   : option (2) pour l'avenir, option (1) pour le passé.
DÉCISION UTILISATEUR : PENDING
```

## 22. Recommandation de Codex

La Phase 38, si elle est autorisée, tient en un changement additif et étroit :
un paramètre optionnel `provenance` sur `normalize_article()`, renseigné par
chaque collecteur avec `{intent_id, query, collected_at}` — la **sous-requête**
pour GitHub, un fil supplémentaire jusqu'à `_to_article` pour YouTube — et une
fusion de provenance dans le dédoublonnage de `run_collectors.py:121`.

Ce n'est pas suffisant en soi. Il faut aussi un **plan de requêtes** déclaré et
gelé avant collecte, d'une granularité d'un ordre de grandeur plus fine que
celle de la Phase 34. Sans lui, le champ existera et le problème du §19
restera entier.

Ces deux points sont une recommandation. Ils ne deviennent pas une règle.

## 23. Décisions nécessitant validation humaine

```
A37-1  multi-plateforme obligatoire pour une famille H3 ?   PENDING
A37-2  formulation du constat de la Phase 36                 PENDING
A37-3  exigence de reproductibilité des collectes            PENDING
       autorisation d'ouvrir une Phase 38 d'implémentation   PENDING
```

Aucune de ces questions n'est tranchée dans ce rapport.

## 24. Conclusion

```
PROVENANCE_GAP                  = CONFIRMED
QUERY_PROVENANCE_AVAILABLE      = NO   (production)
                                  PARTIAL, DERIVED, mono-plateforme (corpus 34)
H3_GOLD_FREE_GROUPING_POSSIBLE  = NO
MINIMAL_PROVENANCE_SCHEMA       = obligatoire : intent_id, query, collected_at,
                                    provenance multi-valuée
                                  utile      : rank, params, query_plan_id
                                  superflu   : author, language, page, total
IMPLEMENTATION_REQUIRED         = YES
IMPLEMENTATION_SCOPE            = conceptuel : paramètre additif sur
                                  normalize_article(), renseigné par chaque
                                  collecteur ; fusion de provenance au
                                  dédoublonnage ; plan de requêtes gelé avant
                                  collecte, granularité 10-20 intentions.
                                  Aucune migration, aucun changement d'architecture.
PROTOCOL_AMENDMENT_REQUIRED     = YES  (A37-1, A37-2, A37-3)
USER_VALIDATION_REQUIRED        = YES
H3_TEST_ALLOWED                 = NO
```

```
PHASE 37 = AUDIT ONLY
PRODUCTION_CHANGED   = FALSE
COLLECTORS_CHANGED   = FALSE
CORPUS_CHANGED       = FALSE
BENCHMARK_CHANGED    = FALSE
THRESHOLDS_CHANGED   = FALSE
PROTOCOL_CHANGED     = FALSE
H3_EXECUTED          = FALSE
EMBEDDINGS_EXECUTED  = FALSE
```

**STOP.** Aucune Phase 38 n'est lancée.
