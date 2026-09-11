# Phase 29 — Validation indépendante des mécanismes M1 / M2

> Note de procédure : une première exécution de cette phase avait été menée avec
> un protocole plus court. Le présent rapport applique le protocole complet et
> ajoute l'analyse qualitative obligatoire (§11), l'analyse des faux positifs et
> la ventilation avec/sans YouTube. Le corpus, l'annotation GOLD et la baseline
> sont inchangés.

## 1. Verdict

```
M1 = M1_NOT_REPLICATED
M2 = M2_REPLICATED
DIAGNOSTIC = DIAGNOSTIC_PARTIALLY_STABLE
```

## 2. Corpus

```
documents NOUVEAUX : 67
  github     : 30
  youtube    : 30
  hackernews :  7
mots de contenu : min=17  p25=69  med=115  p75=183  max=1543
```

Six requêtes sur deux thèmes communs aux trois plateformes (intégration
d'employés, support client), choisis pour rendre possibles des paires
inter-sources.

## 3. Indépendance

```
documents des Phases 22-28 exclus explicitement : 100
recouvrement : 0
```

Requêtes entièrement différentes de celles des Phases 25 et 28. Aucun thème
réutilisé.

**Minima du protocole** : ≥60 documents (67 ✓) · ≥30 GOLD_TRUE (184 ✓) ·
≥30 GOLD_FALSE (2027 ✓) · ≥10 GOLD_TRUE inter-sources (**28 ✓**).

## 4. Reproduction de la baseline

```
BASELINE_REPRODUCTION = EXACT
BASELINE_DIVERGENCE   = 0
```

Vérifiée sur les 67 documents et les 2211 paires : `content_words()`,
`relevance()`, `_stem()`, `_WORD_RE`, stopwords, seuil 0.12, garde ≥2.

## 5. GOLD

Annotation par lecture du contenu, **avant tout calcul de score**, sans consulter
les clusters ni la proximité lexicale.

| Famille | Docs | Plateformes | Critère |
|---|---:|---|---|
| ONBOARDING | 16 | hackernews, youtube | intégrer un nouvel employé est un processus manuel et non structuré |
| SUPPORT | 8 | **github, hackernews, youtube** | traiter les demandes de support est lent et manuel |
| AUTOMATION | 9 | youtube | automatiser des tâches répétitives par outillage no-code |

**Piège lexical exclu délibérément** : deux tickets GitHub emploient
« onboarding » au sens *logiciel* (`Feature: Self-hosting Onboarding`,
`Task: Serialize UC1 onboarding per service_id`). Même mot, problème différent —
non rattachés à ONBOARDING.

```
GOLD_TRUE  : 184   (dont 28 inter-sources)
GOLD_FALSE : 2027
AMBIGUOUS  : 0     (aucune paire n'a été forcée)
```

## 6. Résultats globaux

```
n = 2211
TP=10  TN=1994  FP=33  FN=174

Precision 23.3 %  Recall 5.4 %  F1 8.8 %  FPR 1.6 %  FNR 94.6 %
```

Rappel inférieur à celui du corpus de la Phase 25 (12.3 %).

## 7. Test M1 — dilution par union

**(a) Étiquette binaire, définition verbatim de la Phase 28B**

```
seuil sur ce corpus : I >= 22.8 ET U > 194
FN 10/174 (6 %) | TP 5/10 (50 %) | delta -44 pt
```

**(b) Contraste continu — le résultat réel de la Phase 28**

| Groupe | n | I méd. | U méd. | cov méd. | ratio |
|---|---:|---:|---:|---:|---:|
| TP | 10 | 28.5 | **194** | 0.277 | 1.24 |
| FN | 174 | 10.0 | **148** | 0.196 | 1.75 |

```
U_FN / U_TP = 0.76        (critère de support : >= 1.50)
```

**Critères de support, point par point**

| # | Critère | Résultat |
|---|---|---|
| 1 | effet présent sur corpus indépendant | **NON** — ratio 0.76, inversé |
| 2 | visible après stratification par I | partiel : oui à I=5–9 et I=10–14 (TP n=1), **NON à I≥15** (204 vs 206) |
| 3 | non expliqué par une seule plateforme | **NON** — M1 = 0 % hors YouTube |
| 4 | non expliqué par une seule famille | sans objet, critère 1 en échec |
| 5 | non porté par les paires extrêmes | sans objet |

```
M1 = M1_NOT_REPLICATED
```

Le contraste s'**inverse**. En Phase 28 les FN avaient une union presque double
des TP (128 contre 70) ; ici les TP ont la plus grande (194 contre 148). Dans la
seule bande où les deux groupes ont un effectif exploitable (I ≥ 15 : n=51 et
n=8), les unions sont **identiques**.

Ce qui distingue les TP sur ce corpus n'est pas une union plus petite, c'est une
intersection presque **trois fois plus grande** (28.5 contre 10.0).

## 8. Test M2 — recouvrement lexical faible

```
FN 36/174 (21 %) | TP 0/10 (0 %) | delta +21 pt
intersection topique médiane : FN 6.0 | TP 18.0
```

**Critères de support, point par point**

| # | Critère | Résultat |
|---|---|---|
| 1 | présent sur corpus indépendant | **OUI** — 21 % vs 0 % |
| 2 | plusieurs familles | **OUI** — SUPPORT 16, ONBOARDING 12, AUTOMATION 8 |
| 3 | plusieurs plateformes | **OUI** — you↔you 26, git↔you 6, hac↔you 3, git↔hac 1 |
| 4 | pas un artefact de collecte | 26 documents distincts impliqués |
| 5 | GOLD_TRUE réellement similaires | **OUI** — vérifié par lecture (§12) |

```
M2 = M2_REPLICATED
```

## 9. Analyse inter-sources

```
INTRA_SOURCE_RECALL = 10/156 =  6.4 %
INTER_SOURCE_RECALL =  0/28  =  0.0 %
```

**Aucune paire inter-plateforme n'est acceptée. 28 sur 28 rejetées.**

Et ce n'est pas faute de vocabulaire partagé : **19 des 28 paires (68 %)
partagent au moins 2 mots du problème** (`employe`, `onboard`, `hir`, `hire`,
`paperwork`, `form`, `support`, `ticket`).

| | Intersection méd. | Union méd. | Part promo | Part problème |
|---|---:|---:|---:|---:|
| TP (acceptées) | 28.5 | 194 | **14 %** | **10 %** |
| FN (rejetées) | 10.0 | 148 | 11 % | 20 % |
| **Inter-sources (rejetées)** | 6.0 | 135 | **0 %** | **33 %** |

Les paires acceptées partagent proportionnellement **moins** de vocabulaire du
problème (10 %) que les paires inter-sources rejetées (33 %).

## 10. Analyse par plateforme

| Périmètre | GOLD_TRUE | TP | FN | Recall | U_FN/U_TP | M2 (FN) |
|---|---:|---:|---:|---:|---:|---:|
| Avec YouTube | 184 | 10 | 174 | 5.4 % | 0.76 | 21 % |
| Sans YouTube pur | 28 | **0** | 28 | **0.0 %** | — | 36 % |
| Aucun YouTube | 1 | 0 | 1 | 0.0 % | — | 100 % |

```
M1 : MECHANISM_PLATFORM_DEPENDENT  (0 % hors YouTube)
M2 : présent sur 4 combinaisons de plateformes, PLUS marqué hors YouTube pur (36 % vs 18 %)
```

Les 10 vrais positifs sont **tous** YouTube↔YouTube.

## 11. Analyse par longueur

| Ratio | GOLD_TRUE | TP | FN | Rejet | U méd. | I méd. |
|---|---:|---:|---:|---:|---:|---:|
| < 1.5 | 69 | 8 | 61 | 88 % | 141 | — |
| 1.5–2 | 42 | 1 | 41 | 98 % | 134 | — |
| 2–3 | 45 | 1 | 44 | 98 % | 144 | — |
| ≥ 3 | 28 | 0 | 28 | 100 % | 154 | — |

L'union médiane est **stable** (134–154) alors que le rejet passe de 88 % à
100 %. La longueur n'explique pas la progression sur ce corpus.

## 12. Analyse qualitative

**Les 10 TP — tous YouTube↔YouTube.**

```
I=94 J=0.4215  Make.com Automation Tutorial ↔ Zapier AI Tutorial
   partagés : affiliate, amazon, analysi, app, beginner, button, capcut,
              changer, channel, commission, connect, cookie …
   promo 26 % · problème 3 %
```

Le plus fort vrai positif du corpus est porté par du vocabulaire d'affiliation
(`affiliate`, `amazon`, `commission`, `cookie`, `capcut`), pas par le sujet.

Mesure sur les 10 TP : part de promotion **14 %** médiane contre **10 %** de
vocabulaire du problème. La promotion l'emporte, mais aucune des deux ne domine —
76 % de l'intersection est autre chose. **Mon impression de lecture initiale
(« les TP passent grâce au boilerplate ») était trop forte ; la mesure la
modère.** Elle reste vraie pour le cas extrême, pas en général.

**Les 28 paires inter-sources — toutes rejetées.**

```
I=18 J=0.0837  Ask HN: Good Employee Onboarding Tax Form Automation
             ↔ Your First Employee Onboarding Checklist Step-by-Step
   partagés : employe, employee, form, free, get, hir, hire, must, onboard …

I=16 J=0.0925  Ask HN: Good Employee Onboarding Tax Form Automation
             ↔ You Hired Them… Now What? Building an Employee Onboarding
   partagés : dur, employe, employee, hir, know, onboard, one, paperwork …
```

Pourquoi GOLD_TRUE : les deux décrivent l'intégration d'un nouvel employé et la
paperasse associée. Pourquoi le moteur rejette : `J = 18/215 = 0.084`. Le signal
lexical existe (`employee`, `onboard`, `hire`, `form`, `paperwork`) mais
représente 8 % de l'union.

**Les 33 FP — tous GitHub↔GitHub.**

```
I=551 U=1573 J=0.3503  Cybersecurity engineering program
                     ↔ Appendix to #1530: security research findings
   partagés : abuse, accept, access, account, accuracy, across, action,
              actual, add, address, admin, advisor …

I=490 U=2051 J=0.2389  OpenClaw Ecosystem Digest ↔ Design proposal: PostgreSQL
```

Documents de 1000 à 2000 mots de contenu partageant des centaines de mots
d'anglais courant. **Le mécanisme de faux positif identifié en Phase 24 se
réplique intégralement sur ce corpus indépendant** — et c'est le seul mécanisme
des phases 24–28 qui se réplique sans réserve.

## 13. Tentatives de falsification

| Condition de falsification | M1 | M2 |
|---|---|---|
| l'effet disparaît sur le corpus indépendant | **OUI** | non |
| l'effet s'inverse | **OUI** (0.76) | non |
| TP ont union ≥ FN à I comparable | **OUI** (204 vs 206) | — |
| entièrement expliqué par une plateforme | **OUI** (0 % hors YouTube) | non (4 combinaisons) |
| entièrement expliqué par une famille | non testable | non (3 familles) |
| FN sans intersection plus faible que TP | — | non (6.0 vs 18.0) |
| FN à faible intersection pas réellement GOLD_TRUE | — | non (vérifié par lecture) |
| disparaît hors YouTube | — | non (36 % vs 18 %) |
| disparaît sur paires inter-sources | — | non (36 %) |

**M1 satisfait quatre conditions de falsification sur cinq. M2 n'en satisfait
aucune.**

## 14. Limites statistiques et méthodologiques

- **10 vrais positifs seulement.** Toutes les comparaisons FN/TP en dépendent ;
  certaines médianes TP par bande d'intersection reposent sur n=1.
- **Aveuglement partiel.** Aucun score consulté pendant l'annotation, mais
  l'annotateur — moi — connaissait les mécanismes testés et avait conçu les
  phases précédentes. L'exigence du §4 est respectée sur la lettre, pas sur
  l'indépendance de jugement.
- Une seule collecte, non déterministe.
- Déséquilibre 184 / 2027.
- YouTube reste dominant (30 documents sur 67, et 10 TP sur 10).
- La mesure « part de promotion » repose sur une liste de mots que j'ai définie
  par rôle ; elle n'est pas validée indépendamment.
- `pytest` **non exécuté** : plusieurs fichiers de tests appellent
  `run_pipeline.run()`, qui réécrit six fichiers de `memory/`.

## 15. Ce qui est établi

1. **M2 se réplique** : 21 % des FN contre 0 % des TP, sur 3 familles, 4
   combinaisons de plateformes, 26 documents distincts.
2. **Le recall inter-sources est de 0 %** — 28 paires sur 28 rejetées, alors que
   68 % d'entre elles partagent au moins 2 mots du problème.
3. **Le mécanisme de faux positif de la Phase 24 se réplique** : documents longs
   rapprochés par de l'anglais courant (I=551, J=0.35 entre cybersécurité et
   PostgreSQL).
4. Les 10 vrais positifs sont tous intra-YouTube, et leur intersection contient
   plus de vocabulaire promotionnel (14 %) que de vocabulaire du problème (10 %).

## 16. Ce qui reste inconnu

- Le comportement avec un nombre suffisant de vrais positifs — n=10 est trop
  faible pour caractériser la classe acceptée.
- Le comportement avec un annotateur indépendant.
- Si le recall inter-sources de 0 % tient sur d'autres thèmes que
  onboarding/support.
- La part exacte du vocabulaire promotionnel : la liste employée est la mienne.

## 17. Ce qui est falsifié

**M1 — dilution par union élevée — est falsifié comme mécanisme général.**
Le contraste s'inverse (0.76 au lieu de ≥1.50), disparaît hors YouTube (0 %), et
les unions sont identiques dans la seule bande d'intersection à effectif
exploitable. C'était une propriété du corpus YouTube des Phases 24–28.

## 18. Ce qui mérite éventuellement une phase ultérieure

Formulé en observation, sans proposition d'implémentation.

- **O1** — Le recall inter-sources est de 0 % sur 28 paires dont 68 % partagent
  le vocabulaire du problème. Aucun corpus de ce projet n'a jamais produit un
  seul rapprochement inter-plateforme.
- **O2** — Le mécanisme de faux positif sur documents longs se réplique, alors
  que le mécanisme de faux négatif proposé ne se réplique pas. Les deux avaient
  été attribués à la même cause en Phase 24.
- **O3** — Les paires acceptées partagent proportionnellement moins de
  vocabulaire du problème que les paires rejetées.

## Intégrité

```
PRODUCTION_CHANGED     = false
THRESHOLD_CHANGED      = false
STOPWORDS_CHANGED      = false
CLUSTERING_CHANGED     = false
SEMANTIC_BACKEND_ADDED = false
DEPENDENCIES_CHANGED   = false
MEMORY_CHANGED         = false
```

65 empreintes SHA-256 vérifiées identiques avant et après
(`agents/`, `agents/collectors/`, `tests/`, `run_pipeline.py`,
`run_collectors.py`, `memory/*.json`).

`pytest` non exécuté, par effet de bord sur `memory/`. Aucun test exécuté n'a
donc été utilisé comme preuve dans ce rapport.
