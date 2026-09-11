# PHASE 41B — AUDIT SÉMANTIQUE ET ARCHITECTURAL DE `origin`

Audit en lecture seule. Aucun fichier de production, de collecteur, de
benchmark, de GOLD ou de seuil n'a été modifié pour produire ce document
(vérifié par `git status`, §9). Aucun résultat GOLD n'a été ouvert. Aucune
performance H3 n'a été recalculée.

## 1. Objet

Déterminer si le champ `origin`, déjà présent dans l'architecture de
production, peut servir de primitive fiable pour l'indépendance
inter-source exigée par l'Invariant III et le critère A8 de la Phase 41A --
sans supposer la réponse, et sans la construire pour qu'elle soit positive.

## 2. Question centrale

> Que garantit réellement `origin` dans l'architecture actuelle, et dans
> quelle mesure cette garantie est-elle suffisante pour servir de primitive
> d'indépendance inter-source dans une future métrique H3 ?

## 3. Cartographie du code — cycle de vie complet de `origin`

Reconstitué par lecture directe, aucune modification.

| Étape | Constat |
|---|---|
| **1. Définition** | Aucun type formel, aucun enum. `origin` est une convention de chaîne libre, définie **indépendamment par 6 fonctions différentes**, une par collecteur -- pas de schéma central. |
| **2. Création** | Voir §4 pour le détail par collecteur. |
| **3. Attribution** | Passé en kwarg optionnel à `normalize_article()` (`agents/collectors/base.py:164-167`). |
| **4. Propagation** | Stocké tel quel sur le dict article. `run_collectors.py` ne le touche jamais (seule la clé `provenance` est fusionnée, §6 Phase 38). `run_pipeline.py` ne réécrit jamais un article. |
| **5. Stockage** | Persisté en JSON comme chaîne, **omis** (pas `null`) quand absent -- `agents/collectors/base.py:208-209` : `if origin: article["origin"] = origin`. |
| **6. Normalisation** | **Aucune normalisation centrale.** Chaque collecteur applique sa propre convention locale (minuscules, retrait de `www.`, gabarit de préfixe) -- aucune fonction commune ne les unifie. |
| **7. Consommation** | Lu à **un seul endroit** en production : `agents/evidence_engine.py:164`, `article.get("origin")`, dans `build_source_families()`. |
| **8. Regroupement** | Union-find : deux articles de même `origin` fusionnent dans une même « famille » (id = le membre le plus ancien par date). Consommé en aval par `agents/problem_clustering.py:106` (`gather_cluster_evidence`). |
| **9. Qualité / déduplication** | Utilisé pour marquer `source_type` (« direct » vs autre) dans `problem_clustering.py`. **Mais** un second mécanisme, parallèle et indépendant, existe : `agents/opportunity_consolidation.py:153-` (`_families_for`) appelle `agents/evidence_update.py:255` (`independent_families()`), qui **n'utilise jamais `origin`** -- il recalcule une indépendance à partir de `_domain(url)` (§7 ci-dessous, découverte majeure). |
| **10. Absent / vide / ambigu** | `article.get("origin")` renvoie `None` ; le test `if origin:` en écarte silencieusement `None` et `""` -- l'article reste hors de tout regroupement, traité comme unique par défaut. Comportement testé explicitement : `tests/test_evidence_engine.py::test_articles_without_origin_stay_independent`. Aucune erreur, aucun avertissement. |

### Détail §2/§3 par collecteur

| Collecteur | Construction de `origin` | Fichier |
|---|---|---|
| GitHub | `f"github:{owner}/{repo}"` extrait de `html_url` | `github_collector.py:127-135` |
| Hacker News | `f"domain:{host}"` si l'URL pointe hors HN, sinon `f"hn_author:{author}"` | `hackernews_collector.py:23-30` |
| YouTube | `f"youtube:{channel}"` (nom ou id de chaîne) | `youtube_collector.py:60` |
| Reddit | `f"reddit:r/{subreddit}"` | `reddit_collector.py:36` |
| Meta Ad Library | `f"meta_page:{page_id ou page_name}"` | `meta_ad_library_collector.py:88` |
| Apify | `f"domain:{host}"` extrait de l'URL réelle de la page | `apify_collector.py:160-173` |

**Constat immédiat** : `origin` n'est pas un espace de noms unique. C'est
**cinq conventions différentes**, préfixées pour rester mutuellement
exclusives entre plateformes internes (`github:`, `youtube:`, `reddit:r/`,
`meta_page:`), plus **une convention partagée** (`domain:`) entre les
collecteurs qui dérivent l'origine d'une URL externe (Hacker News, Apify).
C'est le seul point où deux collecteurs différents peuvent, par
construction, produire la **même** chaîne `origin` pour deux documents
collectés par deux chemins différents.

**Découverte de portée architecturale, non anticipée en Phase 41A** :
`origin` n'est PAS le mécanisme d'indépendance unique de la production. Il
en existe **deux**, non intégrés :

```
build_source_families()      (evidence_engine.py)   -- clé = origin (exact)
                                                          + similarité de TEXTE (>= 0.6)
independent_families()       (evidence_update.py)    -- clé = _domain(url) (recalculé,
                                                          PAS origin) + copie de texte EXACTE
```

Le second, `independent_families()`, est celui réellement utilisé par le
chemin de consolidation des opportunités
(`opportunity_consolidation._families_for()`). Il ne lit **jamais**
`origin`. Pour GitHub, `_domain(url)` renvoie systématiquement
`"github.com"` -- **tous les tickets GitHub, de tous les dépôts, sans
exception, seraient regroupés en UNE seule famille** par ce second
mécanisme, alors que `build_source_families()` les distingue correctement
par dépôt. C'est une incohérence de granularité **entre deux mécanismes
d'indépendance déjà en production**, indépendante de toute future métrique
H3, et qui n'avait pas été signalée avant cet audit.

## 4. Sémantique exacte de `origin = X`

### 4.1 Identité technique

**Deux documents ayant le même `origin` sont-ils nécessairement issus de la
même source technique ?**

**OUI, à l'intérieur d'une même plateforme, par construction.** Chaque
collecteur construit `origin` de façon déterministe à partir d'un
identifiant technique réel (nom de dépôt, id de chaîne, nom de sous-forum,
hôte d'URL). Deux documents GitHub avec `origin="github:acme/tools"`
proviennent nécessairement du même dépôt -- confirmé par lecture du code
(`_repo_from_url`) et par le test de régression
`test_same_origin_articles_are_one_family_not_independent_sources`.

**Ce n'est PAS un système d'identité unifié entre plateformes.** Un même
organisme réel opérant à la fois un dépôt GitHub et une chaîne YouTube
produirait deux chaînes `origin` sans aucun rapport syntaxique
(`github:orga/repo` vs `youtube:NomDeChaîne`) -- rien dans le code ne relie
les deux. Ce n'est pas un défaut : aucune des six fonctions ne prétend
résoudre ce problème.

### 4.2 Identité documentaire

**Deux documents ayant des `origin` différents sont-ils nécessairement
indépendants ?**

**NON.** Deux mécanismes distincts, non fondés sur `origin`, existent déjà
pour rattraper une partie des cas où des origines différentes ne
garantissent pas l'indépendance documentaire :
- `build_source_families()` fusionne aussi par similarité de texte
  (`SequenceMatcher.ratio() >= DUPLICATE_TEXT_SIMILARITY = 0.6`),
  indépendamment de `origin` ;
- `independent_families()` fusionne par texte **exactement** identique
  (`by_exact_text`).

Une republication **reformulée** d'un même contenu original, sous deux
origines différentes, avec une similarité de texte insuffisante pour
franchir 0.6, ne serait rattrapée par **aucun** des deux mécanismes.

### 4.3 Identité épistémique — la question centrale

**Deux `origin` différents correspondent-ils nécessairement à deux voix
indépendantes concernant la proposition étudiée ?**

**NON DÉMONTRÉ, et aucun texte du code ne le prétend.** Recherche
exhaustive des commentaires et docstrings touchant `origin` : la formulation
constante est **« same origin = one voice »** (`build_source_families()`
docstring, `base.py:176-181`). **La réciproque -- « different origin =
independent voice » -- n'apparaît nulle part.** C'est une asymétrie logique
réelle et déjà présente dans le code : `origin` encode une condition
**nécessaire** à l'indépendance (deux voix identiques ne peuvent pas être
indépendantes), jamais une condition **suffisante**.

Trois raisons structurelles, indépendantes les unes des autres, empêchent
`origin` d'établir une indépendance épistémique :

1. `origin` encode l'identité du **publieur**, pas l'origine de
   l'**information**. Deux publieurs distincts peuvent tous deux relayer,
   sans le créditer, un même fait appris d'une troisième source commune --
   le problème classique de la « cause commune non observée », auquel
   aucune vérification d'identité de publieur ne peut répondre.
2. Aucune vérification n'existe entre le **contenu spécifique** partagé
   avec le pivot (les mots que `O_agg` compterait) et l'**indépendance du
   processus** qui a produit ce contenu.
3. Le cas F de la matrice (§5) -- une même source primaire relayée sous
   deux identités techniques différentes -- n'est intercepté par aucun
   mécanisme du dépôt, ni `origin`, ni la similarité de texte (si le
   relais est reformulé).

**Ne pas confondre `technical provenance` et `epistemic independence` :**
`origin` établit la première avec un niveau de confiance élevé (§4.1). Il
n'établit jamais la seconde, et rien dans son historique de conception
(brief §9, cité dans le code : « five issues from the same repo... are one
voice ») ne prétendait le faire -- son objectif documenté était de corriger
un cas précis (un bot déposant des tickets répétitifs dans un seul dépôt),
pas de fournir une théorie générale de l'indépendance des preuves.

## 5. Matrice des cas

| Cas | `origin` | `platform` | Ce que le système permet réellement d'affirmer |
|---|---|---|---|
| A | identique | identique | Même origine technique, garanti par construction (§4.1). `build_source_families` les fusionne. |
| B | identique | différente | Réalisable **uniquement** entre collecteurs partageant la convention `domain:` (Hacker News, Apify) -- pas entre GitHub/YouTube/Reddit, dont les préfixes sont mutuellement exclusifs. Quand elle se produit, c'est un signal fort et intentionnel de même publieur externe. |
| C | différent | identique | Sources distinctes **au sens technique** (ex : deux dépôts GitHub différents) -- c'est le cas nominal que le mécanisme a été conçu pour distinguer, confirmé par test de régression. |
| D | différent | différente | Indépendance **technique** probable, mais rien de plus (§4.3). C'est le cas par défaut, le plus fréquent (mesuré : 0 collision cross-plateforme sur les 246 documents Phase 39, §10). |
| E | différent, même texte | différente | **Rattrapé, mais pas par `origin`** : la similarité de texte (`build_source_families`) ou l'égalité exacte (`independent_families`) fusionne ces cas indépendamment de `origin`. Le libellé « indépendance non démontrée » du prompt est plus pessimiste que le comportement réel du code sur ce cas précis. |
| F | différent, même source primaire (reformulée) | différente | **Non rattrapé par aucun mécanisme existant.** Ni `origin`, ni la similarité de texte (si la reformulation fait chuter le ratio sous 0.6) ne détectent ce cas. C'est la limite la plus sérieuse identifiée dans cet audit. |
| G | même, documents différents | identique | Une seule voix, confirmé par construction et par test (`g1`/`g2` du fixture de régression). |
| H | différents, contenus indépendants | différente | **Compatible avec** une corroboration indépendante -- absence de tout signal de non-indépendance connu du système. Ce n'est pas une **démonstration positive** d'indépendance épistémique (§4.3), seulement l'absence de raison de la rejeter. |

## 6. Origin et duplication — provenance vs indépendance

| Phénomène | Intercepté ? | Par quel mécanisme |
|---|---|---|
| Duplication exacte | Oui | `origin` (même origine) OU similarité de texte (deux mécanismes redondants) |
| Quasi-duplication | Partiellement | `build_source_families` (seuil 0.6) ; **PAS** `independent_families` (exige un texte identique) -- incohérence entre les deux mécanismes déjà en production |
| Syndication verbatim | Oui, si le texte reste proche | Similarité de texte, **pas** `origin` |
| Republication reformulée | **Non** | Aucun mécanisme |
| Miroir de site | Probablement, si le texte est quasi-identique | Similarité de texte ; `origin` ne le détecterait pas (domaines différents) |
| Agrégation d'un contenu (citation) | Partiellement, selon le degré de reformulation | Similarité de texte, borne inconnue au-delà du seuil |
| Reprise d'une même source primaire par plusieurs plateformes | **Non** | Aucun mécanisme (cas F) |

**Frontière explicite requise par la mission** : `origin` répond à la
question *« quelle unité de publication technique a produit ce document
précis ? »*. Il ne répond jamais à la question *« ce document est-il
arrivé à sa conclusion de façon indépendante d'un autre ? »*. Ce n'est pas
un problème que `origin` a échoué à résoudre -- c'est un problème qu'il n'a
jamais été conçu pour résoudre, et qu'aucune ligne de code ni de
documentation du dépôt ne prétend résoudre.

## 7. Origin et H3 — usage possible, sans formule

**`distinct(origin)` peut-il approximer `distinct independent sources` ?**

**Oui, comme condition nécessaire (filtre), jamais comme condition
suffisante.** Exiger que les documents contribuant à une famille candidate
aient des `origin` deux à deux distincts éliminerait mécaniquement le cas
D de l'Invariant III de la Phase 41A (« une seule source extrêmement
redondante ») -- une amélioration réelle et démontrable par rapport à
`O_agg`, qui ignore ce champ entièrement (constat de la Phase 41A, confirmé
inchangé par cet audit).

**Hypothèses nécessaires si cette approximation est retenue**, à énoncer
explicitement dans tout futur pré-enregistrement, plutôt qu'à laisser
implicites :
```
H1. Deux documents d'origin distincts, dans le corpus et la fenêtre de
    collecte considérés, ne partagent pas de source primaire commune non
    créditée (hypothèse NON vérifiable depuis origin seul -- cas F).
H2. Les conventions de construction de origin par les collecteurs utilisés
    restent stables et ne changent pas de granularité entre deux exécutions
    (une modification future d'un collecteur pourrait changer la
    granularité de origin sans que rien ne le signale automatiquement).
H3. L'absence de origin (article.get("origin") == None) est traitée comme
    une origine INCONNUE, pas comme une preuve d'indépendance -- un usage
    naïf de distinct(origin) pourrait, par erreur, compter deux documents
    sans origin comme "distincts" alors que le systeme ne sait rien de leur
    relation.
```

**Si insuffisant seul, quelle propriété supplémentaire manquerait ?** Une
vérification, au niveau de la **paire** de documents contribuant
effectivement au signal partagé avec le pivot (pas seulement au niveau de
la famille entière), combinant `distinct(origin)` avec une mesure de
dissimilarité de contenu **entre ces deux documents précis** -- une
réutilisation, à une granularité plus fine, du mécanisme de similarité de
texte déjà existant (`DUPLICATE_TEXT_SIMILARITY`), plutôt qu'un nouveau
mécanisme. **Aucune formule n'est choisie ici.**

## 8. Évaluation contre les invariants de la Phase 41A

| Invariant / Critère | Statut | Justification |
|---|---|---|
| **Invariant III** (dimension inter-source) | **PARTIELLEMENT SATISFAIT** | `origin` distingue correctement même-voix (cas A/G) de voix-techniquement-distinctes (cas C), avec une preuve de code et un test de régression. Il ne couvre pas le cas F (§4.3, §5) -- il traite une **condition nécessaire**, jamais la condition suffisante que l'invariant exige au sens fort (« véritable contribution inter-source »). |
| **Invariant IV** (symétrie expérimentale) | **NON APPLICABLE** | Cet invariant porte sur la construction symétrique des familles ET des contrôles au regard du filtre pairwise -- un axe orthogonal à `origin`. `origin` ne contribue ni positivement ni négativement à cette exigence ; ce n'est pas son domaine. |
| **Invariant VIII** (décomposition du signal) | **PARTIELLEMENT SATISFAIT** | `origin` est une clé de regroupement immédiatement exploitable pour une décomposition par source (peuplée à 100% sur les 246 documents Phase 39, §10) -- un ingrédient nécessaire et disponible. La décomposition elle-même (mesure de concentration, contribution marginale par origine) n'existe dans aucun code de production : `origin` fournit la clé, pas le mécanisme. |
| **A4** (inter-source dependence) | **PARTIELLEMENT SATISFAIT** | Même constat que l'Invariant III -- nécessaire, pas suffisant. |
| **A8** (source independence) | **PARTIELLEMENT SATISFAIT** | Même constat, à la granularité du critère : `origin` opérationnalise une partie concrète et déjà codée de l'indépendance (identité de publieur), pas sa totalité (indépendance épistémique, §4.3). |
| **A9** (interpretability) | **SATISFAIT** | `origin` est une chaîne simple, toujours inspectable, peuplée à 100% dans les données disponibles, produite par une logique courte et auditable (~10 lignes par collecteur). Une décomposition construite sur `origin` serait, sur ce plan précis, hautement interprétable -- c'est le seul critère pleinement acquis sans réserve. |

## 9. Garanties et limites

### GARANTIES DÉMONTRÉES (établies par lecture du code et/ou test de régression)

```
- Même origin, même plateforme => même unité de publication technique
  (preuve : construction déterministe + test de régression)
- Absence de origin => traité comme indépendant par défaut, sans erreur
  (preuve : garde `if origin:` + test dédié)
- Aucune collision de chaîne origin entre plateformes à namespace interne
  (github:/youtube:/reddit:r:/meta_page:) -- mutuellement exclusives par
  construction du préfixe
- Sur le corpus Phase 39 (246 documents, lecture purement descriptive,
  aucun GOLD) : origin peuplé à 100% ; 0 collision cross-plateforme
  observée ; forte diversité d'origines (109 distinctes sur 120 documents
  GitHub, 112 sur 118 YouTube)
- origin est une condition NÉCESSAIRE (mais non suffisante, voir limites)
  à l'indépendance : le code n'affirme jamais la réciproque
```

### LIMITES / HYPOTHÈSES (nécessitent une validation externe, jamais garanties par le code seul)

```
- origin ne garantit AUCUNE indépendance épistémique vis-à-vis d'une
  proposition spécifique (§4.3) -- c'est une hypothèse à énoncer
  explicitement dans tout futur pré-enregistrement (§7, H1-H3), pas une
  propriété du champ lui-même
- le cas F (même source primaire, origines différentes, contenu reformulé)
  n'est intercepté par AUCUN mécanisme du dépôt -- ni origin, ni la
  similarité de texte
- deux mécanismes d'indépendance PARALLÈLES et NON INTÉGRÉS coexistent en
  production (origin-based vs domain-based), avec une granularité
  incohérente pour GitHub (par dépôt vs par plateforme entière) -- un fait
  architectural découvert par cet audit, indépendant de toute question H3
- l'absence de normalisation centrale entre collecteurs signifie qu'un
  futur septième collecteur pourrait introduire une convention de origin
  incompatible sans qu'aucun garde-fou automatique ne le détecte
- la mesure "0 collision cross-plateforme" (§9, garanties) est descriptive
  du corpus Phase 39 uniquement -- elle ne se généralise pas
  automatiquement à un futur corpus de collecte
```

## 10. Audit des données Phase 39 — ce qui a été vérifié, et ce que cela démontre

Vérification strictement descriptive, sans ouverture de GOLD, sans recalcul
de performance H3, sur `benchmark/phase39_corpus/phase39_raw_collection.json`
(246 documents) :

```
peuplement de origin           : 246/246 (100%)
espaces de noms observés       : github (120), youtube (118),
                                  hn_author (5), domain (3)
origines distinctes / GitHub   : 109 sur 120 documents
origines distinctes / YouTube  : 112 sur 118 documents
origines distinctes / HN       : 8 sur 8 documents
collisions cross-plateforme    : 0
```

**Ce que cela démontre** : dans ce corpus précis, le mécanisme `origin` a
peu d'occasions de s'exercer -- la grande majorité des documents ont chacun
leur propre origine, donc peu de fusions par `build_source_families`
auraient lieu sur ce corpus. **Ce que cela ne démontre PAS** : que
`origin`, quand il fusionnerait effectivement deux documents ou les
laisserait distincts, le ferait à chaque fois de façon épistémiquement
correcte -- cette question (§4.3, cas F) reste entièrement ouverte et n'est
pas answerable depuis ces seules statistiques descriptives.

## 11. Conclusion

**`origin` peut-il être utilisé comme primitive d'indépendance
inter-source ?**

```
PARTIAL — USABLE WITH EXPLICIT ASSUMPTIONS
```

Justification, sans céder à la facilité de répondre `YES` parce que
`origin` est déjà en production :

- `origin` établit avec un niveau de confiance élevé une condition
  **nécessaire** à l'indépendance (identité de publieur distincte, §4.1,
  §4.2) -- un progrès réel et déjà supérieur à ce que `O_agg` utilise
  aujourd'hui (rien).
- `origin` n'établit **jamais** une condition **suffisante** d'indépendance
  épistémique vis-à-vis d'une proposition donnée (§4.3) -- aucune ligne du
  code ne le prétend, et le cas F (source primaire commune, reformulée,
  sous deux identités différentes) n'est intercepté par rien dans le dépôt.
- Une future métrique peut légitimement utiliser `distinct(origin)` comme
  **filtre nécessaire**, à condition d'énoncer explicitement les trois
  hypothèses du §7 dans son pré-enregistrement -- pas de le traiter comme
  une preuve d'indépendance acquise.
- Cet audit a également révélé, en cours de route, une incohérence
  architecturale préexistante (deux mécanismes d'indépendance non intégrés,
  de granularité différente pour GitHub) qui n'a rien à voir avec H3 mais
  mérite d'être signalée séparément (voir recommandation ci-dessous).

## 12. Conditions nécessaires pour utiliser `origin` dans une future métrique

```
1. Énoncer explicitement les hypothèses H1-H3 (§7) dans le pré-
   enregistrement de toute future métrique s'appuyant sur origin.
2. Ne jamais présenter distinct(origin) comme une preuve d'indépendance
   épistémique -- seulement comme un filtre nécessaire.
3. Décider explicitement, avant tout test, du traitement des documents
   sans origin (actuellement : traités comme uniques par défaut -- ce
   choix doit être assumé, pas hérité tacitement).
4. Ne pas utiliser origin seul pour la décomposition de l'Invariant VIII :
   l'associer à une mesure de contenu par paire (§7) pour approcher le cas
   F, sans quoi la décomposition resterait vulnérable exactement au même
   angle mort que O_agg aujourd'hui.
5. Vérifier, pour tout futur corpus de collecte (au-delà de celui de la
   Phase 39), que le taux de peuplement de origin et l'absence de collision
   cross-plateforme se maintiennent -- ces deux propriétés ne sont
   garanties ici que pour le corpus déjà mesuré.
```

Aucune de ces conditions n'est mise en œuvre dans ce document.

---

```
FILES_CREATED
  benchmark/phase41b_origin_independence_audit.md

FILES_MODIFIED
  (aucun fichier préexistant)

FILES_DELETED
  (aucun)

EXPERIMENT_RUN                     = NO
H3_RETESTED                        = NO
GOLD_ACCESSED                      = NO
PRODUCTION_MODIFIED                = NO
METRIC_ADOPTED                     = NO

FINAL_STATUS = AUDIT_COMPLETE
```
