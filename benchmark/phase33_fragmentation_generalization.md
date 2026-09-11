# Phase 33 — La fragmentation est-elle un artefact du pivot unique ?

## Verdict, immédiatement

```
ARTEFACT_PIVOT
```

Exactement le risque signalé avant exécution : les 16 cas DILUTION du corpus
de Phase 32 ne contiennent que **2 documents A distincts**, et un seul montre
le pattern de fragmentation. **La Partie 2 n'est pas exécutée**, conformément
à la règle absolue.

## Étape 1 — Inventaire des documents courts distincts

| DOC_A | n paires | Corrigées sous O | Résistantes sous O |
|---|---:|---:|---:|
| Ask HN: Good Employee Onboarding Tax Form Automation Software Options? | 15 | 2 | 13 |
| Show HN: Auxx.ai – Customer Support CRM (Mix of Attio and N8n) | 1 | 1 | 0 |

**Documents A distincts au total : 2.** Le pivot porte 15 des 16 cas (94 %).

## Étape 2 — Fiches

### Fiche 1 — le pivot (déjà documenté en Phase 32, formalisé ici)

```
DOC_A: Ask HN: Good Employee Onboarding Tax Form Automation Software Options?
NOMBRE_DE_PARTENAIRES : 15
meilleure couverture INDIVIDUELLE (un seul partenaire) : 30.5 %
couverture CUMULÉE (union des 15 partenaires)          : 62.7 %
PATTERN_FRAGMENTATION : OUI
```

La couverture cumulée (62.7 %) dépasse largement la meilleure couverture
individuelle (30.5 %) — le signal est réellement réparti entre les
partenaires, pas porté par un seul.

### Fiche 2 — Show HN: Auxx.ai (seul autre document court du groupe DILUTION)

```
DOC_A: Show HN: Auxx.ai – Customer Support CRM (Mix of Attio and N8n) (154 mots)
NOMBRE_DE_PARTENAIRES dans les 16 cas DILUTION : 1

PARTENAIRE : How To Build An AI Customer Support Agent with n8n (33 mots)
   mots partagés : build, crm, full, hey, respond, show, support, ticket, you, your
   % du vocabulaire de DOC_A couvert par ce partenaire seul : 6.5 %
   J = 0.0565 | O = 0.3030 | θ_O = 0.2529 | CORRIGÉ (déjà classé "corrigé" en Phase 32)

VOCABULAIRE_CUMULÉ_DES_PARTENAIRES : identique (un seul partenaire, rien à cumuler)
% DU VOCABULAIRE DE DOC_A COUVERT PAR L'UNION DES PARTENAIRES : 6.5 % (= couverture
   individuelle, par construction — il n'y a qu'un partenaire)
PATTERN_FRAGMENTATION : INDÉTERMINÉ (un seul partenaire au total — aucune
   fragmentation observable, dans un sens ou dans l'autre)
```

Ce cas est d'ailleurs déjà **corrigé sous `O`** — il n'appartient même pas au
sous-ensemble des 13 cas résistants pour lesquels une agrégation serait utile.
Il n'y a donc, dans tout le corpus DILUTION disponible, **aucun second
document montrant à la fois un besoin de correction et un pattern de
fragmentation observable**.

## Étape 3 — Verdict de généralisation

Critère pré-enregistré :

```
GENERALISE     : >= 2 documents courts INDÉPENDANTS montrent OUI
ARTEFACT_PIVOT : seul le pivot montre OUI ; les autres ont un seul
                 partenaire (fragmentation non observable) ou un
                 partenaire dominant
INDETERMINE    : moins de 2 documents courts distincts au total
```

Le compte exact : **1 document sur 2 montre `OUI`, et c'est le pivot déjà
connu depuis la Phase 30 — pas un document indépendant.** Le second document
montre `INDETERMINE` par construction (un seul partenaire ne permet aucune
observation de fragmentation, ni pour ni contre). Aucun cas n'a été arrondi
dans un sens ou l'autre : la fiche 2 est `INDETERMINE`, elle ne devient pas
`NON` par confort de clore la phase, ni `OUI` par confort de la poursuivre.

Ce résultat correspond exactement à la définition d'`ARTEFACT_PIVOT` : « seul
Employee Onboarding montre ce pattern ; les autres documents courts du groupe
DILUTION ont soit un seul partenaire (pas de fragmentation observable) ».

```
VERDICT = ARTEFACT_PIVOT
```

## Ce que cela signifie pour la conclusion de la Phase 32

Le mécanisme proposé en Phase 32 — « le signal existe au niveau de la famille,
pas de la paire » — **reste vrai pour le pivot lui-même**, mesuré ici avec
plus de précision (62.7 % contre 30.5 %). Mais il **repose sur un seul point
de données**. Le corpus actuel ne permet pas de dire si c'est une propriété
générale des documents fragmentés à travers plusieurs plateformes, ou une
propriété particulière de ce document et de la manière dont 15 vidéos
YouTube traitent chacune un aspect différent de l'intégration d'employés.

**Recommandation explicite, conforme au protocole** : ne pas investir dans une
architecture d'agrégation ou de clustering sur cette seule base. Un seul
document ne peut pas porter la généralisation d'un mécanisme.

## Limites

- Le corpus disponible (71 documents, Phase 30bis/31) n'a produit que 16 cas
  DILUTION au total, et une collecte à dominante YouTube pour les familles
  concernées (ONBOARDING, SUPPORT) — la rareté des documents courts autres que
  le pivot n'est peut-être qu'un effet de cette collecte précise, pas une
  propriété du domaine.
- Le second document (Auxx.ai) n'est pas un contre-exemple actif à H3 — il est
  simplement non informatif sur cette question, faute de partenaires
  multiples. Ce n'est pas la même chose qu'un cas qui réfuterait la
  fragmentation.
- Un corpus construit spécifiquement pour contenir plusieurs documents courts
  à vocabulaire fragmenté sur de multiples plateformes serait nécessaire pour
  trancher réellement la question de généralisation — non tenté ici, car cela
  aurait exigé de sélectionner les documents en connaissant déjà la réponse
  souhaitée, ce que le protocole interdit explicitement.

## Intégrité

```
PRODUCTION_CHANGED     = false
THRESHOLD_CHANGED      = false
CLUSTERING_CHANGED     = false
DEPENDENCIES_CHANGED   = false
```

58 empreintes SHA-256 (`agents/`, `agents/collectors/`, `run_pipeline.py`,
`api/`, `tests/`) identiques avant et après. Aucun corpus nouveau construit
(Partie 2 non exécutée, donc aucune sélection de candidats, aucun groupe de
sanité d'agrégation à versionner).

**STOP.** Partie 2 non exécutée, conformément à la règle absolue : la
Partie 1 conclut à un artefact de pivot unique.
