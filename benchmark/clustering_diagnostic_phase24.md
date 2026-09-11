# Phase 24 — Diagnostic des singletons et du regroupement réel

## 1. Executive summary

**Ni l'hypothèse A ni l'hypothèse B seule.** Le corpus contient bien des
contenus qui parlent du même problème et que le système ne rapproche pas —
mais il produit aussi, dans le même lot, un cluster de **14 documents sans
aucun rapport entre eux**.

Le même mécanisme cause les deux : `relevance()` est un Jaccard, donc sa
valeur dépend de la **longueur** des documents comparés. Deux documents longs
partagent des centaines de mots d'anglais courant et sont rapprochés à tort.
Deux documents de longueurs différentes voient leur score dilué et sont
séparés à tort.

Mesure décisive : sur 28 paires de la famille « charge de travail manuelle »,
jugées même problème par **lecture du contenu**, 22 sont séparées et **les 22
échouent à l'étape de pertinence** — aucune ne franchit la pertinence pour
être ensuite séparée par le clustering.

Verdict : `RELEVANCE_BOTTLENECK_CONFIRMED`.

## 2. Corpus analysé

Exécution réseau de la Phase 23, conservée dans `benchmark/_p23_harvest.json`.
**Non déterministe** : une seconde exécution des mêmes requêtes a donné 37
documents au lieu de 38. Le diagnostic porte sur **l'exécution à 38**, et
aucune comparaison n'est faite avec un autre lot.

```
documents totaux        : 38
  hackernews            :  8
  github                : 15
  youtube               : 15
exploitables (≥10 mots) : 36
dédupliqués (par id)    : 38   (0 doublon)
candidats détectés      : 37
clusters                : 19
singletons              : 17 (89 %)
clusters > 1            :  2
```

## 3. Distribution des clusters

| Type | n | Cluster | Plateformes |
|---|---:|---|---|
| GRAND_CLUSTER | 14 | `cluster_0001` | github + hackernews |
| GRAND_CLUSTER | 6 | `cluster_0012` | youtube |
| SINGLETON | 1 | 17 clusters | — |

## 4. Analyse des singletons — classification par lecture du contenu

| # | Plateforme | Titre | Classification |
|---|---|---|---|
| 1 | youtube | Manual processes and spreadsheet reliance | **PROBABLE_FALSE** |
| 2 | youtube | How AI Automation Reduces Manual Work in SMEs | **PROBABLE_FALSE** |
| 3 | youtube | Huge manual stock take for vet practice | **PROBABLE_FALSE** |
| 4 | hackernews | Awaken Tax — « spend days manually reviewing transactions » | POSSIBLE_FALSE |
| 5 | hackernews | AutoGather — organise le web en tableurs | POSSIBLE_FALSE |
| 6 | youtube | How to Build Systems (business runs without you) | POSSIBLE_FALSE |
| 7 | youtube | Reducing Labor Costs in Local Retail (POS) | POSSIBLE_FALSE |
| 8 | youtube | Accounting Basics for Small Business | POSSIBLE_FALSE |
| 9 | youtube | Business credit card statements / bookkeeping | POSSIBLE_FALSE |
| 10 | github | `RunCancelled.from_cancellation()` renvoie None | LEGITIMATE |
| 11 | github | Kernel json_pointer module, R10 | LEGITIMATE |
| 12 | github | No CI: la suite ne tourne pas sur les PR | LEGITIMATE |
| 13 | hackernews | LinkedIn Prevents You from Deplatforming | LEGITIMATE |
| 14 | hackernews | Derby.app — handicap du Kentucky Derby | LEGITIMATE |
| 15 | hackernews | Alpas — recherche de fournisseurs industriels | LEGITIMATE |
| 16 | hackernews | Delfyn — se faire payer plus vite | LEGITIMATE |
| 17 | youtube | When You're Elon Musk… (7 mots, texte vide) | INDETERMINATE |

```
PROBABLE_FALSE_SINGLETON :  3
POSSIBLE_FALSE_SINGLETON :  6
LEGITIMATE_SINGLETON     :  7
INDETERMINATE            :  1
```

**Les 7 singletons légitimes le sont sans ambiguïté** : un bug logiciel précis,
un module noyau, une absence de CI, l'export de données LinkedIn, le handicap
hippique, le sourcing de fournisseurs industriels, le recouvrement B2B. Aucune
autre source du corpus ne traite de ces sujets. **L'hypothèse A est donc
partiellement vraie : 41 % des singletons sont justifiés.**

## 5. Faux singletons identifiés

Les trois PROBABLE_FALSE traitent tous de la **charge de travail manuelle en
petite entreprise**, exactement comme les six membres de `cluster_0012` :

- *Manual processes and spreadsheet reliance* — « les tableurs sont devenus
  l'outil de gestion par défaut des PME »
- *Hidden Costs of Manual Accounting Workflows* (dans `cluster_0012`)
- *How To Avoid Time-consuming Manual Payroll Processing* (dans `cluster_0012`)

Même problème, vocabulaire différent : *spreadsheet reliance* / *manual
accounting workflows* / *manual payroll processing*. Le système ne les
rapproche pas.

Scores mesurés du singleton n°1 contre les six membres de `cluster_0012` :

```
0.1011  Hidden Costs of Manual Accounting Workflows   (18 mots partagés)
0.0798  Automate Retail and Increase Profit           (15)
0.0763  How To Avoid Time-consuming Manual Payroll    (19)
0.0695  The AI Revolution: Businesses That Don't…     (13)
0.0685  What Is The Difference Between Automated…     (15)
0.0542  10 AI Tools That Can Replace Manual Work      (13)
```

**Aucun n'atteint 0.12.** Le plus proche en manque de 0.019 alors qu'il partage
18 mots de contenu.

## 6. Faux positifs — le résultat le plus important

### `cluster_0001` : 14 documents sans rapport

```
check-pointer-freshness: vanish and monotonicity clauses     (github, 179 mots)
ai-skills has no project rules of its own                    (github, 205)
An integration terminal rig: a second Pi with OTA hops       (github, 410)
Node-to-node lifecycle signaling                             (github, 190)
Scheduling second pass: what a Sign-up records               (github, 813)
Spec: approved meeting workspace UI                          (github, 393)
Dashboard system-design audit (all six trees)                (github, 1308)
OTA: backend outage during the watchdog window               (github, 250)
Make silent form failures visible                            (github, 191)
Universal rules read from the installed plugin               (github, 293)
Chore: refresh stale 'not yet implemented' status            (github, 109)
herdr gaps left by the tmux removal                          (github, 212)
Launch HN: Spine Swarm — AI agents that collaborate          (hackernews, 410)
Launch HN: Runway — Easier iOS and Android app releases      (hackernews, 279)
```

Un rig Raspberry Pi, un audit de dashboard, la suppression de tmux et un
outil de release iOS ne constituent pas le même problème.

**Densité du graphe** : 22 arêtes réelles sur 91 paires possibles (**24 %**).
Il en faut 13 pour connecter 14 nœuds. Distribution des degrés :
`[7, 7, 6, 5, 4, 3, 3, 2, 2, 1, 1, 1, 1, 1]` — **quatre membres ne tiennent
que par une seule arête**. Le cluster est une **chaîne**, pas un groupe :
`cluster_candidates()` utilise un union-find, donc A~B et B~C suffisent à
réunir A et C même si A et C n'ont rien en commun.

**Sur quoi portent les arêtes** — mots partagés de la plus forte (score 0.2296,
396 mots communs) :

```
above, absent, accept, across, action, add, additive, admin, adr, after,
against, align, already, alway, amend, amendment, another, answer …
```

De l'anglais générique. La liste de stopwords (~90 mots) ne couvre pas ce
vocabulaire, et deux documents de 400 et 1300 mots en partagent des centaines.

`cluster_0012` (n=6) présente la même structure : 5 arêtes sur 15 paires
(33 %), degrés `[4, 2, 1, 1, 1, 1]` — également une chaîne. Ses membres sont
en revanche **réellement apparentés** (automatisation du travail manuel), donc
ce cluster est jugé légitime malgré sa formation par transitivité.

## 7-8. Matrice des paires et localisation du blocage

Famille « charge de travail manuelle », 8 documents, 28 paires, toutes jugées
**même problème** par lecture :

| A | B | score | partagés | résultat | cluster |
|---|---|---:|---:|---|---|
| manual_payroll | manual_invoicing | 0.2143 | 48 | PASS | MÊME |
| hidden_costs_acct | manual_invoicing | 0.1236 | 22 | PASS | MÊME |
| manual_invoicing | ten_ai_tools | 0.1223 | 28 | PASS | MÊME |
| hidden_costs_acct | manual_payroll | 0.1196 | 25 | **fail** | MÊME* |
| manual_payroll | ten_ai_tools | 0.1192 | 31 | **fail** | MÊME* |
| spreadsheet_reliance | hidden_costs_acct | 0.1011 | 18 | **fail** | SÉPARÉ |
| ai_automation_smes | ten_ai_tools | 0.1005 | 19 | **fail** | SÉPARÉ |
| spreadsheet_reliance | vet_stock_take | 0.0889 | 16 | **fail** | SÉPARÉ |
| vet_stock_take | hidden_costs_acct | 0.0872 | 13 | **fail** | SÉPARÉ |
| ai_automation_smes | hidden_costs_acct | 0.0786 | 11 | **fail** | SÉPARÉ |
| spreadsheet_reliance | manual_payroll | 0.0763 | 19 | **fail** | SÉPARÉ |
| ten_ai_tools | awaken_tax | 0.0748 | 24 | **fail** | SÉPARÉ |

\* réunies par transitivité via une autre arête, pas par leur propre score.

```
paires de la famille        : 28
séparées                    : 22  (79 %)
dont BLOCKED_AT_RELEVANCE   : 22  (100 %)
dont BLOCKED_AT_CLUSTERING  :  0
FALSE_POSITIVE_CLUSTER      :  1  (cluster_0001, 14 documents)
```

**Classification des paires :**

```
TRUE_SAME_PROBLEM_AND_CLUSTERED   :  6   (famille manuelle, via chaîne)
TRUE_SAME_PROBLEM_BUT_SEPARATED   : 22   ← faux négatifs
DIFFERENT_PROBLEMS_BUT_CLUSTERED  : ~69  (cluster_0001 : 91 paires, ~22 arêtes,
                                          la quasi-totalité des membres deux à
                                          deux sans rapport)
DIFFERENT_PROBLEMS_AND_SEPARATED  : majorité du corpus — correct
```

## 9. Effet de la longueur

Confirmé dans les deux directions, sur le même corpus :

- **Documents longs entre eux** (400 et 1300 mots) → score 0.2296, **accepté à
  tort**. Plus les documents sont longs, plus ils partagent de vocabulaire
  courant.
- **Documents de longueurs différentes** (youtube ~80-180 mots contre github
  100-1300) → **zéro arête** entre ces plateformes. Le score est dilué par
  l'union.

C'est le même défaut que celui identifié aux Phases 17-18 pour la comparaison
énoncé↔document, ici observé pour la comparaison document↔document.

## 10. Effet des tokens URL — **négligeable**

```
articles portant http/www/com                              : 20/38
paires évaluées                                            : 666
décisions qui CHANGENT si on retire http/www/com           :  1
```

**Une seule décision sur 666.** Les tokens résiduels d'URL sont présents mais
**sans conséquence mesurable** sur le regroupement. Cette piste, ouverte en
Phase 22 et partiellement traitée en Phase 23, est close : elle ne mérite pas
de correction supplémentaire.

## 11. Analyse inter-plateformes

```
arêtes intra-plateforme : github↔github 20 · youtube↔youtube 5 · hn↔hn 1
arêtes INTER-plateforme : github↔hackernews 1
                          github↔youtube    0
                          hackernews↔youtube 0
```

**Une seule arête inter-plateforme dans tout le corpus** — et elle est à
l'intérieur du cluster faux positif.

Pourtant le recouvrement thématique inter-plateforme **existe réellement** :
*Awaken Tax* (hackernews) décrit « spend days manually reviewing transactions »,
soit exactement le problème des vidéos YouTube sur le travail manuel. Le
système ne le voit pas — score 0.0748 contre *10 AI Tools*, malgré 24 mots
partagés. La cause est la différence de longueur, pas l'absence de sujet commun.

## 12. Effet de `MIN_PLATFORMS = 2`

```
clusters mono-plateforme  : 18/19  → bloqués par MIN_PLATFORMS
clusters multi-plateforme :  1/19  → cluster_0001, le faux positif
```

**Le seul cluster qui satisfait `MIN_PLATFORMS = 2` est celui qui n'aurait pas
dû exister.** Ce n'est pas un défaut de la règle : c'est une conséquence
directe de l'absence d'arêtes inter-plateformes, elle-même causée par la
pertinence. `MIN_PLATFORMS` est un **amplificateur en aval**, pas une cause
indépendante.

## 13. Funnel de perte, par niveau

| Niveau | Perte attribuée | Preuve |
|---|---|---|
| **PERCEPTION** | 51 % (75 demandes → 37 reçus) | Phase 23 ; 2 sources sur 5 mortes |
| **RAPPROCHEMENT** | 22 paires même-problème séparées, 100 % à la pertinence ; 1 cluster faux positif de 14 | cette phase |
| **VALIDATION** | 18/19 clusters bloqués par `MIN_PLATFORMS` | conséquence du niveau précédent |

Les trois niveaux contribuent, mais **le rapprochement est le seul dont la
cause est interne et corrigeable sans configuration externe**.

## 14. Tests

**Non exécutés, délibérément.** Plusieurs fichiers de tests appellent
`run_pipeline.run()`, qui réécrit six fichiers de `memory/`. La consigne
interdisant de modifier l'état persistant, la suite n'a pas été lancée.

Dernier état connu (fin Phase 23) : `463 passed, 0 failed, 0 skipped`.

## 15. Intégrité

```
production_changed = false
38 empreintes SHA-256 identiques avant/après
seuils vérifiés : MIN_RELEVANCE=0.12 · MIN_SHARED_CONTENT_WORDS=2 ·
                  RELEVANCE_FLOOR=0.12 · MIN_PLATFORMS=2 ·
                  MIN_INDEPENDENT_EVIDENCE=2 · MIN_PROBLEM_COVERAGE=0.30
aucune dépendance ajoutée · aucun modèle · aucun LLM · aucune API de classification
```

Seul fichier créé : ce rapport.

## 16. Verdict

```
RELEVANCE_BOTTLENECK_CONFIRMED
```

Justification : **100 % des séparations de paires même-problème (22/22) se
produisent à l'étape de pertinence**, aucune au clustering. Le clustering ne
sépare rien qu'on lui ait donné — il amplifie au contraire par transitivité ce
que la pertinence lui transmet, dans le bon comme dans le mauvais sens.

Réserve explicite : `MULTIPLE_BOTTLENECKS` serait défendable, puisque la
perception perd encore 51 % et que `MIN_PLATFORMS` bloque 18/19 clusters. Je
retiens `RELEVANCE_BOTTLENECK_CONFIRMED` parce que ces deux autres niveaux sont
soit externes (tokens, OAuth), soit une **conséquence** du niveau pertinence,
alors que le rapprochement est le seul dont le défaut est démontré interne,
mesuré dans les deux directions, et attribuable à un mécanisme unique.

## 17. Recommandation pour la Phase 25

```
PROBLÈME PRINCIPAL :
  relevance() est un Jaccard sur ensembles de mots. Sa valeur dépend de la
  LONGUEUR des documents comparés, pas seulement de leur sujet. Il produit
  simultanément des faux négatifs (documents de longueurs différentes) et des
  faux positifs (documents longs partageant de l'anglais courant).

PREUVE :
  · 22/28 paires même-problème séparées, 100 % à l'étape pertinence
  · cluster de 14 documents sans rapport, 24 % de densité, formé par chaîne,
    arêtes portées par « above, absent, accept, across, action, add, admin… »
  · 0 arête github↔youtube et hackernews↔youtube malgré un recouvrement
    thématique lu dans le contenu
  · le singleton le plus proche de son cluster manque le seuil de 0.019
    en partageant 18 mots de contenu

LOCALISATION :
  agents/evidence_engine.py:102   relevance()
  agents/evidence_engine.py:87    content_words()  — liste de stopwords ~90 mots
  agents/problem_clustering.py:69 seul site où ce score décide du regroupement
  agents/problem_clustering.py:62 union() — transitivité amplificatrice

IMPACT :
  Faux négatifs : les problèmes réels du corpus ne sont pas regroupés, donc
  n'atteignent jamais MIN_INDEPENDENT_EVIDENCE ni MIN_PLATFORMS.
  Faux positifs : le seul cluster multi-plateforme du corpus est erroné.

NIVEAU DE CONFIANCE :
  ÉLEVÉ sur le mécanisme — mesuré dans les deux directions sur le même lot,
  avec le code de production inchangé.
  MODÉRÉ sur la généralisation — un seul lot, 38 documents, collecte non
  déterministe, classification « même problème » faite par un seul annotateur.
```

**Ce qu'il faut potentiellement corriger**

1. La **dépendance à la longueur** de la comparaison document↔document. Les
   Phases 17-20 ont déjà exploré les options et leurs pièges ; aucune n'est
   reprise ici comme recommandation.
2. La **liste de stopwords** : ~90 mots ne suffisent pas à filtrer l'anglais
   courant de documents de 400 à 1300 mots. C'est la piste la moins risquée,
   la plus localisée, et directement démontrée par les arêtes observées.
3. L'**amplification par transitivité** du union-find : un cluster de 14
   membres tenant sur une chaîne de 22 arêtes mérite au minimum d'être mesuré
   avant d'être accepté.

**Ce qu'il ne faut pas toucher**

```
· MIN_RELEVANCE, RELEVANCE_FLOOR, MIN_SHARED_CONTENT_WORDS
    Abaisser le seuil récupérerait les 22 faux négatifs ET aggraverait le
    cluster faux positif. Mesuré : le problème n'est pas le niveau du seuil,
    c'est que le score ne mesure pas ce qu'on croit.
· MIN_PLATFORMS, MIN_INDEPENDENT_EVIDENCE, MIN_RELEVANT_EVIDENCE
    Conséquences, pas causes. Les abaisser transformerait un défaut de
    rapprochement en fausses opportunités.
· research_engine._relevant() et MIN_PROBLEM_COVERAGE
    Hors du chemin diagnostiqué : ce site ne participe pas au clustering.
· Les tokens URL résiduels
    Mesuré sans conséquence : 1 décision sur 666.
· assert_verbatim(), evidence_update, ranking_engine
    Non impliqués dans le défaut observé.
```

**Une correction est justifiée** — mais aucune ne doit être choisie sur la base
de ce seul lot de 38 documents. La prochaine phase devrait d'abord établir si
le mécanisme se reproduit sur un second lot indépendant.
