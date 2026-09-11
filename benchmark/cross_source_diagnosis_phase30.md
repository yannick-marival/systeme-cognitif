# Phase 30 — Diagnostic des échecs inter-sources

## Rapport de lecture

| Question | Réponse |
|---|---|
| Où `INTER_SOURCE_RECALL` est-il produit ? | `benchmark/independent_validation_phase29.md`, calculé en Phase 29 |
| Où les 28 cas sont-ils stockés ? | `C:\tmp\p29_{corpus,gold,rows,families}.json` — **hors dépôt, non versionnés** |
| Artefact des 28 cas dans le dépôt ? | **AUCUN** |
| Reconstruction possible ? | **OUI** — 28 paires retrouvées, 28 rejetées |
| Tests touchant ce chemin | aucun test ne couvre le recall inter-sources |

**Lacune de reproductibilité à signaler** : les artefacts de la Phase 29 vivent
dans un répertoire temporaire. Un tiers ne peut pas reproduire cette analyse
sans relancer la collecte réseau, qui n'est pas déterministe.

## 1. Matrice des causes d'échec

Critères mécaniques, déclarés avant application :

```
LANGUE          : un document contient >= 6 marqueurs francais, l'autre non
VOCAB_DIFFERENT : <= 1 mot du PROBLEME dans l'intersection
BRUIT_PLATEFORME: >= 8 mots de boilerplate de plateforme dans le NON-partage
LONGUEUR        : ratio >= 2.5
CONCEPT_IMPLICITE: >= 2 mots du probleme partages MAIS coverage_shorter < 0.15
SYNONYMIE       : non decidable mecaniquement -> '?' sur les 28 cas
```

| Case | Plateformes | I | U | J | LANG | VOCAB | BRUIT | LONG | IMPLI | Cause principale |
|---:|---|---:|---:|---:|:---:|:---:|:---:|:---:|:---:|---|
| 1 | hac-you | 18 | 215 | 0.084 | 0 | 0 | **1** | 1 | 0 | BRUIT_PLATEFORME |
| 2 | hac-you | 16 | 173 | 0.093 | 0 | 0 | 0 | 0 | 0 | DILUTION |
| 3 | hac-you | 13 | 185 | 0.070 | 0 | 0 | **1** | 0 | 0 | BRUIT_PLATEFORME |
| 4 | hac-you | 12 | 134 | 0.090 | 0 | 0 | **1** | 0 | 0 | BRUIT_PLATEFORME |
| 5 | hac-you | 11 | 138 | 0.080 | 0 | 0 | 0 | 0 | 0 | DILUTION |
| 6 | hac-you | 9 | 196 | 0.046 | 0 | **1** | 1 | 0 | 0 | VOCAB_DIFFERENT |
| 7 | hac-you | 9 | 111 | 0.081 | 0 | 0 | 0 | 0 | 0 | DILUTION |
| 8 | hac-you | 8 | 138 | 0.058 | 0 | 0 | 0 | 0 | **1** | DILUTION |
| 9 | hac-you | 8 | 136 | 0.059 | 0 | 0 | 0 | 0 | **1** | DILUTION |
| 10 | hac-you | 8 | 103 | 0.078 | 0 | 0 | **1** | 0 | 0 | BRUIT_PLATEFORME |
| 11 | hac-you | 8 | 171 | 0.047 | 0 | 0 | 0 | 0 | **1** | DILUTION |
| 12 | hac-you | 7 | 184 | 0.038 | 0 | 0 | 0 | 0 | **1** | DILUTION |
| 13 | hac-you | 7 | 130 | 0.054 | 0 | 0 | 0 | 0 | **1** | DILUTION |
| 14 | hac-you | 6 | 200 | 0.030 | 0 | **1** | 0 | 0 | 0 | VOCAB_DIFFERENT |
| 15 | hac-you | 6 | 84 | 0.071 | 0 | 0 | 0 | 0 | 0 | DILUTION |
| 16 | hac-you | 6 | 119 | 0.050 | 0 | 0 | **1** | 0 | 1 | BRUIT_PLATEFORME |
| 17 | hac-you | 5 | 176 | 0.028 | 0 | **1** | 0 | 1 | 0 | VOCAB_DIFFERENT |
| 18 | hac-you | 5 | 163 | 0.031 | 0 | 0 | 0 | 1 | 0 | DILUTION |
| 19 | hac-you | 5 | 89 | 0.056 | 0 | 0 | 0 | 0 | **1** | DILUTION |
| 20 | hac-you | 4 | 85 | 0.047 | 0 | 0 | 0 | 0 | **1** | DILUTION |
| 21 | git-hac | 3 | 175 | 0.017 | **1** | 0 | 0 | 1 | 1 | **LANGUE** |
| 22 | hac-you | 3 | 149 | 0.020 | 0 | **1** | 0 | 1 | 0 | VOCAB_DIFFERENT |
| 23 | git-you | 2 | 97 | 0.021 | **1** | 1 | 0 | 0 | 0 | **LANGUE** |
| 24 | git-you | 2 | 112 | 0.018 | **1** | 1 | 0 | 0 | 0 | **LANGUE** |
| 25 | git-you | 2 | 74 | 0.027 | **1** | 0 | 0 | 0 | 1 | **LANGUE** |
| 26 | git-you | 1 | 88 | 0.011 | **1** | 1 | 0 | 0 | 0 | **LANGUE** |
| 27 | git-you | 1 | 59 | 0.017 | **1** | 1 | 0 | 1 | 0 | **LANGUE** |
| 28 | git-you | 1 | 112 | 0.009 | **1** | 1 | **1** | 0 | 0 | **LANGUE** |

## 2. Tableau de synthèse

| Cause principale | n | % |
|---|---:|---:|
| DILUTION | 12 | **43 %** |
| LANGUE | 7 | **25 %** |
| BRUIT_PLATEFORME | 5 | 18 % |
| VOCAB_DIFFERENT | 4 | 14 % |

Facteurs (cumulables) :

```
CONCEPT_IMPLICITE  10/28  (36 %)
VOCAB_DIFFERENT     9/28  (32 %)
LANGUE              7/28  (25 %)
BRUIT_PLATEFORME    7/28  (25 %)
LONGUEUR            6/28  (21 %)
SYNONYMIE           0/28  — non décidable mécaniquement, non attribué
```

**La synonymie n'a été attribuée à aucun cas.** Aucun critère mécanique ne
permet de la trancher, et je n'ai pas voulu l'attribuer par jugement seul.

## 3. Autopsie qualitative

**Une catégorie que la taxonomie proposée n'anticipait pas : la langue.**

```
CASE 21-28 | A: [Bug] analyse des emails en réception de ticket de support   (github, FR)
             B: Zendesk Tutorial / n8n / Intercom / Putting AI to work        (youtube, EN)
   COMMUNS : support · ticket · email
   SEUL A  : administrateur, ajouter, analyse, appareil, attendiez, autre,
             bug, chaque, chose, des, est, foi, iphone
```

Sept cas sur 28 opposent un document **français** à des documents anglais.
L'échec n'est ni lexical ni sémantique : les deux textes n'ont presque aucun
vocabulaire commun **parce qu'ils ne sont pas dans la même langue**. Le projet
dispose déjà d'un diagnostic nommé pour cette situation —
`UNASSESSABLE_NO_COMMON_VOCABULARY`, introduit au chapitre 8 — mais il n'est pas
appliqué au clustering.

**Le cas dominant : le concept EST partagé, explicitement.**

```
CASE 01 | A: Ask HN: Good Employee Onboarding Tax Form Automation Software
          B: Your First Employee Onboarding Checklist Step-by-Step
   I=18 U=215 J=0.0837
   COMMUNS : employe, employee, form, hir, hire, onboard, system, tax,
             but, everyth, feel, free, get, must, only, start, thank, what
   SEUL B  : affiliate, advisor, atten, author, bank, benefit, best, biz,
             blog, bonu, …
```

Huit des dix-huit mots partagés sont le vocabulaire exact du problème
(`employee`, `onboard`, `hire`, `form`, `tax`, `system`). Ce n'est ni un
problème de synonymes, ni de reformulation, ni de concept implicite : **les deux
documents emploient littéralement les mêmes mots**. Le rejet vient du rapport
18/215.

**Le vocabulaire non partagé est massivement du bruit de plateforme.**
Côté Hacker News : `docusign`, `electron`, `curiou`, `ask`. Côté YouTube :
`affiliate`, `blog`, `channel`, `comment`, `facebook`, `bonu`. Ces mots
n'appartiennent à aucun des deux problèmes ; ils gonflent l'union.

## 4. Causes combinées

| Combinaison | n |
|---|---:|
| ONBOARDING + DILUTION | 10 |
| SUPPORT + LANGUE | 7 |
| ONBOARDING + BRUIT_PLATEFORME | 5 |
| SUPPORT + VOCAB_DIFFERENT | 4 |
| SUPPORT + DILUTION | 2 |

La cause dépend de la famille : ONBOARDING échoue par dilution et bruit,
SUPPORT par langue et vocabulaire.

## 5. Diagnostic

> Pourquoi `INTER_SOURCE_RECALL` est-il de 0/28 ?

Pour **trois raisons distinctes**, dans des proportions inégales :

1. **61 % — le concept est explicitement partagé, mais noyé.** Les mots du
   problème sont présents des deux côtés (`employee`, `onboard`, `hire`,
   `form`, `tax`) et représentent 8 à 18 % de l'union. Le rejet n'est pas une
   erreur de compréhension : c'est un rapport numérique.
2. **25 % — les deux documents ne sont pas dans la même langue.** Aucun
   traitement lexical ou sémantique appliqué à un espace monolingue ne peut
   résoudre cela.
3. **14 % — le vocabulaire du problème n'est réellement pas partagé.** Un
   document HN sur l'organisation d'équipes de maintenance face à des tutoriels
   Zendesk : concepts voisins, mots disjoints.

## 6. Décision expérimentale

```
Groupe L (concept explicitement partagé)  : 17/28  (61 %)
Groupe S (vocabulaire disjoint, implicite):  4/28  (14 %)
Groupe U (langue / indéterminé)           :  7/28  (25 %)
```

**Ni OPTION 1 ni OPTION 2 n'est justifiée par ces données.**

- **OPTION 1 — amélioration lexicale (synonymes, variantes, reformulations)** :
  justifiée pour **0 cas**. Aucun échec n'est attribuable à la synonymie, et
  dans le groupe dominant les mots sont déjà littéralement identiques. Ajouter
  des synonymes ne changerait rien à `18/215`.
- **OPTION 2 — représentation conceptuelle/sémantique** : justifiée pour **4 cas
  sur 28 (14 %)**. C'est la seule direction qui adresserait le groupe S, mais
  elle ne touche pas les 61 % du groupe L, où le problème n'est pas la
  compréhension.

Le groupe majoritaire relève d'une troisième catégorie que le protocole
n'énumérait pas : **le concept est reconnu, mais pas pondéré**. Je ne la nomme
pas comme option puisqu'elle n'en était pas une, et je ne propose aucune
correction.

Les 25 % de cas « langue » relèvent d'un quatrième registre, déjà nommé dans le
code du projet et non appliqué ici.

## 7. Protocole Phase 31 — proposition expérimentale

```
1. HYPOTHESE TESTEE
   Le groupe L (61 %) echoue-t-il parce que le vocabulaire du probleme, bien que
   present des deux cotes, represente une part trop faible de l'union ?

2. POPULATION
   Les 17 cas du groupe L, plus un groupe de controle de vrais positifs apparies
   en taille.

3. VARIABLES OBSERVEES
   nombre de mots du probleme partages · leur part dans l'intersection ·
   leur part dans l'union · part de bruit de plateforme dans le non-partage

4. CATEGORIES DE CAUSES
   celles de la presente matrice, inchangees

5. METHODE DE CLASSIFICATION
   criteres mecaniques declares avant application, comme ici

6. ATTRIBUTION D'UNE CAUSE PRINCIPALE
   ordre de priorite LANGUE > VOCAB > BRUIT > DILUTION, declare avant analyse

7. CAS INDETERMINE
   aucun critere mecanique applicable, ou plusieurs causes d'egale force

8. MESURES PRODUITES
   la matrice, les taux par cause, les groupes L/S/U

9. REPRODUCTIBILITE
   PREALABLE OBLIGATOIRE : versionner les 28 cas dans le depot. Ils ne le sont
   pas actuellement, ce qui rend l'analyse non reproductible par un tiers.

10. EXCLU DE CETTE PHASE
    toute modification de relevance(), des seuils, du clustering, des stopwords ;
    tout embedding ; tout LLM.
```

## Limites — à lire avant toute décision

**La concentration invalide toute généralisation.**

```
28 cas · 24 documents distincts
3 documents pivots couvrent 29 des 56 emplacements (52 %)

  15 paires : Ask HN: Good Employee Onboarding Tax Form Automation
   7 paires : [Bug] analyse des emails en réception de ticket de support
   7 paires : Ask HN: Maintenance/support heavy teams?
```

Conséquences directes :

- **LANGUE = 7 cas = un seul document français.** Le taux de 25 % mesure la
  présence d'un document, pas une propriété du moteur.
- **VOCAB_DIFFERENT = 4 cas = un seul document Hacker News.**
- **Le groupe L (61 %) repose majoritairement sur un seul document HN**
  comparé à 15 vidéos YouTube.

Autres limites :

- **Annotation GOLD possiblement trop inclusive** pour les paires SUPPORT
  hac↔you : « Ask HN: Maintenance/support heavy teams? » interroge
  l'organisation d'équipes de maintenance, tandis que les vidéos enseignent
  Zendesk et n8n. À la relecture, ces 6 paires pourraient ne pas décrire le même
  problème. Elles sont classées VOCAB_DIFFERENT ou DILUTION dans la matrice ;
  si l'annotation est fausse, ce ne sont pas des échecs.
- La synonymie n'est pas mesurée, seulement déclarée indécidable.
- La liste de « bruit de plateforme » et celle de « vocabulaire du problème »
  sont les miennes, non validées indépendamment.
- Un seul annotateur, qui connaissait les hypothèses.

## Intégrité

```
PRODUCTION_CHANGED   = false
THRESHOLD_CHANGED    = false
STOPWORDS_CHANGED    = false
CLUSTERING_CHANGED   = false
TESTS_CHANGED        = false
FIXTURES_CHANGED     = false
MEMORY_CHANGED       = false
DEPENDENCIES_CHANGED = false
```

Empreintes SHA-256 vérifiées identiques sur `agents/`, `agents/collectors/`,
`api/`, `tests/`, `run_pipeline.py`. `pytest` non exécuté (effet de bord sur
`memory/`). Le score de la Phase 29 reste la référence : aucune mesure de cette
phase n'a cherché à le faire remonter.
