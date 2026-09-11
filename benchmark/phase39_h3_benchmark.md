# PHASE 39 — CONSTRUCTION DU BENCHMARK H3 GOLD-FREE V1

## 1. Objectif

Construire un benchmark H3 : indépendant du GOLD, multi-source, non-détectable
pairwise par le baseline lexical, construit à partir de la provenance primaire
(Phase 38), figé avant annotation. Cette phase **ne teste pas H3** — elle
produit la population sur laquelle H3 pourra être testé.

## 2. Protocole hérité

```
theta_O = 0.2528735632   O(A,B) = |A∩B| / min(|A|,|B|)   (Phase 32, inchangé)
Multi-source obligatoire : >= 2 plateformes independantes (Phase 37, A37-1)
Provenance primaire : intent_id, query_id, query, platform,
                      collection_run_id, collected_at   (Phase 38)
intent_id = intention PARTAGEE entre plateformes ; query = specifique a une
           plateforme. On ne groupe JAMAIS par query.
```

## 3. Unité `intent_id`

`intent_id` est l'identifiant d'une intention de recherche déclarée **avant**
toute collecte, portée par plusieurs `query_id` spécifiques à une plateforme
chacun. C'est la structure que Phase 37 a identifiée comme manquante et que
Phase 38 a rendue portable — mais qui n'existait **encore nulle part** dans les
données réelles au moment où cette phase a commencé (0 document sur 423 dans
tout le projet portait un `intent_id`, vérifié exhaustivement). Cette phase a
donc dû, en premier lieu, concevoir et geler un plan d'intentions puis
l'exécuter, avant de pouvoir construire quoi que ce soit.

## 4. Population initiale

**Plan gelé avant collecte** (`benchmark/phase39_corpus/intent_plan_frozen.json`,
SHA-256 `659f2182…`) : 15 intentions, une requête par plateforme
(github/hackernews/youtube — meta_ad_library et apify sans jeton dans cet
environnement, reddit hors périmètre de provenance de requête per D38-15),
`limit=8`/plateforme/intention.

Critères de sélection des 15 intentions, mécaniques et pré-déclarés :
douleur opérationnelle générique et récurrente PME, plausible sur les 3
plateformes, formulation idiomatique par plateforme, **exclusion** des
intentions de production (`INT-MANUAL-WORK`, `INT-GADGET-ADS`) et **exclusion
délibérée** des 3 domaines de la Phase 34 (revue de code, fuseaux horaires,
notes de frais) qui avaient déjà montré un signal fort — les reprendre aurait
été choisir la population parce qu'elle donne de bons résultats attendus,
interdit par le §0.

**Collecte réelle exécutée**, sans réseau prohibé — APIs publiques déjà
utilisées par ce projet (GitHub Search sans jeton, HN Algolia, YouTube Data API
avec la clé déjà en `.env`) : 45 sous-requêtes (15 × 3 plateformes), toutes
réussies après un retry mécanique sur 9 échecs transitoires de GitHub
(rate-limit secondaire de recherche non authentifiée — confirmé par ré-exécution
isolée de la même requête, succès immédiat). Retry effectué avec les mêmes
requêtes gelées, aucune modification du plan.

```
documents collectes uniques : 246
```

Exploitabilité (§6) : **les 15 intentions passent** le seuil (≥3 documents
exploitables, ≥2 plateformes, 0 document vide). Aucune exclusion nécessaire.

## 5. Critères GOLD-free

Utilisé exclusivement : `intent_id`, `query_id`, `query`, plateforme,
`collection_run_id`, `collected_at`, taille du document, contenu lexical pour
le filtre pairwise (fonction `content_words()` de `agents/evidence_engine.py`,
**importée en lecture seule**, jamais modifiée). **Non utilisé** : aucun GOLD,
aucune annotation historique, aucun titre lu avant le freeze, aucun résultat
H3 ou d'agrégation (inexistants à ce stade de toute façon).

## 6. Construction des familles

**Point critique du §9** : une famille = intention entière échoue
systématiquement le filtre pairwise (mesuré : les 15 intentions complètes,
0/15 passent — 4% à 44% des paires inter-plateformes selon l'intention
franchissent déjà `theta_O`). Comme prescrit, la structure vient d'abord de
l'intention, **puis** des sous-familles sont extraites par couverture
non-détectable : méthode identique à la Phase 36 (parcours déterministe par
ordre d'id, ajout d'un document ssi non-détectable avec **tous** les membres
déjà retenus), mais **germée depuis les documents d'une même intention**, pas
depuis la dissimilarité brute du corpus entier — c'est exactement l'inversion
que le §9 demandait par rapport à la Phase 36.

**C7 (séparation) violée puis résolue mécaniquement** : 2 documents YouTube
apparaissaient simultanément dans 3 familles candidates issues de 3 intentions
différentes (probable confusion lexicale entre `SUPPORT-TICKETS`,
`CUSTOMER-FEEDBACK`, `VENDOR-COMPARISON`). Le protocole ne couvre pas
explicitement ce cas. Résolution appliquée, documentée ici plutôt que décidée
en silence : **retrait du document partagé de toutes les familles où il
apparaît**, sans en privilégier aucune — règle purement mécanique, non fondée
sur le contenu ni sur un résultat attendu. Les 3 familles concernées ont été
revérifiées contre les minimums (n≥3, ≥2 plateformes) : toutes survivent.

## 7. Filtre pairwise (§8)

```
max O(di,dj) < theta_O sur TOUTE PAIRE de chaque sous-famille retenue
```

theta_O inchangé, aucun autre seuil testé.

## 8. Résultats du filtre

**27 familles candidates**, spanning les 15 intentions (1 à 3 sous-familles
par intention selon la densité du corpus collecté). Tailles 3 à 10 documents,
`max_pairwise_O` de 0.16 à 0.25 (toutes < 0.2529). 2 familles à 3 plateformes
(`H3F-09`, `H3F-23`), les autres à 2. Aucun plafond de taille arbitraire
introduit — la méthode déterministe produit naturellement des tailles
raisonnables (max observé : 10).

**Contrôles (§11)** : 27, un par famille, tirage **déterministe** (ordre de
corpus, jamais aléatoire) de documents d'**autres** intentions, même taille,
composition de plateformes assortie autant que possible. Mesure honnête à
signaler : **8/27 contrôles sont déjà pairwise-détectables** au niveau
baseline (`max_O >= theta_O`) — un couple pris par hasard dans une autre
intention partage parfois assez de vocabulaire pour franchir seul le seuil.
Ce n'est pas corrigé : exclure ces contrôles après coup pour « nettoyer » le
jeu de contrôle serait l'optimisation post-hoc interdite par le §0. C'est un
fait mesuré sur le corpus, à prendre en compte lors d'un futur test
d'agrégation.

## 9. Freeze + SHA

```
benchmark/phase30bis_corpus/h3_benchmark_gold_free_v1.json   SHA-256 9d3fa7e2b496ecac8ef96bf22007837671f3397f487bc1b948e5a54f1281e5dd
benchmark/phase39_corpus/phase39_raw_collection.json         SHA-256 0fc40f61247319e1384df0978476d540e4464dfb4e12c506f360e20446ab8726
benchmark/phase39_corpus/intent_plan_frozen.json             SHA-256 659f218247dc3804fa07a367d7927d205b0aa24eb12f34ea7b9d847bd6b17da3
```

**BENCHMARK_FROZEN = YES.** Aucune modification de la population candidate
n'est intervenue après ce point.

## 10. Annotation GOLD post-freeze

Titres et textes lus **pour la première fois après le freeze**
(`benchmark/phase39_corpus/phase39_gold_annotation.json`, SHA-256
`c574eebb…`), catégories `TRUE_FAMILY` / `FALSE_FAMILY` / `UNCERTAIN`,
justification par famille. **Le benchmark GOLD-free n'a jamais été réécrit à
partir de cette annotation** — les deux fichiers sont distincts, reliés
uniquement par `family_id`.

Limite portée sans changement depuis la Phase 36 : annotateur unique, connu de
l'hypothèse H3.

## 11. Résultats d'annotation

```
TRUE_FAMILY       :  7 / 27  (25.9%)
UNCERTAIN         :  4 / 27  (14.8%)
FALSE_FAMILY      : 16 / 27  (59.3%)
TRUE + UNCERTAIN  : 11 / 27  (40.7%)
```

Les 7 familles TRUE couvrent **5 intentions distinctes** (`INT-INVOICE-CHASING`,
`INT-MEETING-NOTES`, `INT-SHIFT-SCHEDULING`, `INT-SOCIAL-SCHEDULING` ×2,
`INT-VENDOR-COMPARISON` ×2) — le résultat n'est **pas** porté par une seule
famille (le critère `ARTEFACT_PIVOT` de la Phase 35 §4 ne s'applique pas ici).
Une famille TRUE (`H3F-23`) est à 3 plateformes.

**Comparaison au précédent direct** : la Phase 36, construite sans provenance
(sélection par dissimilarité lexicale brute sur le corpus 34), avait produit
13 familles candidates dont **1 seule** survivait à la lecture (8%). Ici, avec
construction intent-first, **7/27 (26%) survivent proprement et 11/27 (41%)**
en comptant les cas incertains — une amélioration nette, cohérente avec
l'hypothèse portée depuis la Phase 37 : la provenance apporte une structure de
regroupement que la seule non-détectabilité lexicale ne peut pas fournir.

### Découverte non anticipée : polysémie inter-domaine

Le mécanisme dominant des faux positifs n'est **pas** le bruit lexical générique
déjà catalogué (Phases 24-33), mais un phénomène distinct : un même terme
recouvre deux registres professionnels différents, et la requête GitHub —
construite sur le mot, pas sur le sens — ramène le mauvais registre :

| Terme | Sens visé | Sens capturé par GitHub |
|---|---|---|
| `contract` | contrat fournisseur/juridique | contrat d'interface logicielle (API, schéma) |
| `onboarding` | intégration d'un nouvel employé | intégration d'un utilisateur produit / déploiement système |
| `return` / `refund` | retour produit, remboursement client | déclaration fiscale (« tax return ») |
| `version control` | gestion de versions de documents | contrôle de version de code source (Git) |

Ce mécanisme touche 6 des 16 familles FALSE (`H3F-02`, `H3F-08`, `H3F-14`,
`H3F-15`, `H3F-19`, `H3F-20`) et n'a jamais été mesuré dans les phases
précédentes, qui portaient sur un corpus mono-thématique (revue de code,
fuseaux horaires, notes de frais) où cette ambiguïté ne se présentait pas. Il
mérite d'être retenu comme mécanisme distinct pour une future diagnose, au même
titre que M1-M7 de la Phase 28B — mais **aucune modification du moteur ni du
filtre de collecte n'a été faite ici** : c'est une observation, pas une
correction.

## 12. Contrôles

27 construits, méthode déterministe documentée §8. 19/27 non-détectables
pairwise (comparables aux familles), 8/27 déjà détectables — mesure honnête,
non filtrée. Exploitables pour un futur test d'agrégation sur les 19 propres ;
les 8 restants restent disponibles mais leur interprétation devra tenir compte
de leur détectabilité pairwise déjà positive.

## 13. Exclusions

Aucune intention exclue au stade §6 (15/15 passent). 2 documents retirés
mécaniquement pour C7 (§6 de ce rapport). Aucune exclusion fondée sur un
contenu ou un résultat attendu.

## 14. Risques de biais

- Annotateur unique connaissant l'hypothèse H3 (limite non résolue, héritée).
- Les intentions ont été conçues par moi ; le choix des 15 domaines, bien que
  mécanique dans ses critères, reste une décision humaine susceptible d'un
  biais de sélection de sujets « faciles ». Contre-mesure appliquée :
  exclusion délibérée des domaines déjà connus comme performants (Phase 34).
- `limit=8`/plateforme/intention est arbitraire ; une limite plus large
  changerait la taille de la population sans qu'on sache dans quel sens.
- Les contrôles tirés par plateforme assortie peuvent, quand le pool d'une
  intention est épuisé, se rabattre sur un tirage sans contrainte de
  plateforme (mécanisme documenté dans le code, rare dans les faits).

## 15. Vérification d'absence de fuite GOLD

Chronologie vérifiable par les horodatages des artefacts : plan gelé →
collection exécutée → sous-familles construites par filtre mécanique →
**freeze** (SHA `9d3fa7e2…`) → **puis seulement** lecture des titres →
annotation GOLD. Le fichier de benchmark gelé n'a subi aucune écriture après
le calcul de son SHA. Le fichier d'annotation GOLD est physiquement séparé et
ne référence les familles que par `family_id`.

## 16. Reproductibilité

Tous les artefacts nouveaux sont versionnés sous `benchmark/phase39_corpus/`
et `benchmark/phase30bis_corpus/h3_benchmark_gold_free_v1.*` : plan gelé (JSON
+ SHA), collecte brute, mesures de familles entières (avant sous-découpage),
sous-familles candidates, contrôles, benchmark gelé, annotation GOLD. Aucun
ancien rapport réécrit.

## 17. Verdict

```
BENCHMARK_STATUS = BENCHMARK_VALID
```

Justification, chaque critère du §13 du prompt vérifié sur mesure et non par
supposition :

- plusieurs familles valides existent : **7 TRUE**, réparties sur 5 intentions
- multi-source : **oui**, appliqué structurellement à chaque famille (§10 C2)
- construction GOLD-free : **oui**, vérifié chronologiquement (§15)
- non-détectabilité pairwise réelle : **oui**, `max_O < theta_O` mesuré sur
  chaque paire de chaque famille retenue, aucune exception
- GOLD confirme une proportion suffisante : **26% TRUE net, 41% en comptant
  les incertains** — jugement, non pré-enregistré numériquement dans ce
  prompt, documenté comme tel plutôt que dissimulé, comparé explicitement au
  8% de la Phase 36 comme référence de ce qu'un échec ressemble
- contrôles exploitables : **oui**, 19/27 proprement non-détectables
- aucune fuite GOLD détectée : **oui**, vérifié §15

Réserve honnête : la majorité des candidats (59%) sont FALSE, et le mécanisme
dominant (polysémie inter-domaine) n'était pas anticipé — ce n'est pas un
verdict enthousiaste, c'est un verdict qui tient sur des chiffres mesurés,
inférieur en pureté à ce qu'une conception de requêtes plus précise pourrait
produire, mais très supérieur à l'échec de la Phase 36.

---

```
PHASE=39

BENCHMARK_GOLD_FREE=YES
BENCHMARK_FROZEN=YES
PRIMARY_PROVENANCE_USED=YES
MULTI_SOURCE_ENFORCED=YES
PAIRWISE_NON_DETECTABILITY_ENFORCED=YES
GOLD_USED_BEFORE_FREEZE=NO
GOLD_USED_FOR_SELECTION=NO
H3_EXECUTED=FALSE
O_AGG_EXECUTED=FALSE
EMBEDDINGS_EXECUTED=FALSE
RELEVANCE_ENGINE_CHANGED=FALSE
THRESHOLDS_CHANGED=FALSE
BASELINE_CHANGED=FALSE
HISTORICAL_CORPUS_CHANGED=FALSE
PRODUCTION_CHANGED=FALSE

BENCHMARK_STATUS=VALID
```

---

**PHASE 39 = COMPLETE.** Aucune Phase 40 n'est lancée. En attente d'instruction
explicite.
