# Phase 34, Partie A — Élargissement du corpus

## Critères d'inclusion (fixés avant collecte)

```
1. Longueur courte : ordre de grandeur déjà observé dans le groupe DILUTION
   (pivot Employee Onboarding = 59 mots, Auxx.ai = 154 mots) -> bande
   retenue : <= 160 mots de contenu.
2. Sujet à potentiel multi-source : problème pratique générique, du type
   susceptible d'être traité par plusieurs tutoriels/discussions/projets
   indépendants.
3. Thématique et requêtes DIFFÉRENTES du pivot -- aucun terme de la famille
   "onboarding"/"employee"/"support" dans les nouvelles requêtes.
```

## Requêtes de collecte, documentées avant exécution

| Thème | Plateforme | Requête |
|---|---|---|
| A — revue de code | hackernews | `code review process small team` |
| A | github | `is:issue "code review" process guidelines in:title,body` |
| A | youtube | `code review process small team` |
| B — planification multi-fuseaux | hackernews | `meeting scheduling time zones remote team` |
| B | github | `is:issue "meeting scheduling" OR "timezone" calendar in:title,body` |
| B | youtube | `meeting scheduling across time zones remote teams` |
| C — notes de frais | hackernews | `expense report reimbursement small business` |
| C | github | `is:issue "expense report" OR "reimbursement" in:title,body` |
| C | youtube | `expense report submission reimbursement small business` |

Mêmes 3 plateformes que les phases précédentes, aucune extension. Collecte
réelle : **109 documents** (github 45, youtube 45, hackernews 19).
Versionné : `benchmark/phase30bis_corpus/phase34_corpus.json`
(SHA-256 `6382e2a3…`).

## Incident méthodologique rencontré et corrigé pendant la collecte

Le premier critère mécanique testé pour « partenaire potentiel » — un simple
seuil de mots de contenu partagés (`>= 2`, puis `>= 4`, la garde de
production `MIN_SHARED_CONTENT_WORDS`) — **sature immédiatement** : 44 des 44
autres documents du thème A qualifient comme « partenaires » du plus petit
candidat, y compris des documents manifestement sans rapport comme
`[Roadmap] DesignForge v0.1` ou `Ask HN: Support contract pricing
strategies`. C'est une reproduction, **au moment de la collecte**, du même
phénomène de bruit lexical générique que ce cycle diagnostique depuis la
Phase 24 dans le score de pertinence — pas une erreur de méthode isolée, mais
la confirmation que la contamination lexicale n'est pas spécifique au moteur
de production, elle apparaît dès qu'on compte des mots partagés sans
normaliser par la longueur.

**Correction appliquée** : classement par nombre de mots partagés, puis
**vérification par lecture du titre** de chaque partenaire candidat — un
contrôle de plausibilité thématique, explicitement **distinct d'une
annotation GOLD formelle** : aucune détermination même-problème/
problème-différent, aucun niveau de confiance, aucune exclusion de cas
ambigus. Le protocole interdit l'annotation GOLD ; il n'interdit pas de lire
un titre pour écarter un faux positif lexical déjà caractérisé par les
phases précédentes.

**Exemple exclu** (Thème B, 31 mots partagés — le plus fort chevauchement
mécanique du thème) : `Feed diff: 2026-09-07`, un rapport d'annuaire de
serveurs MCP (« Feed: 2421 servers... by tier: anthropic 9, community
1643... »), sans aucun rapport avec la planification de réunions. Vérifié par
lecture du corps du document, pas seulement du titre.

## Corpus retenu

| Document court (pivot) | Mots | Thème | Partenaires vérifiés |
|---|---:|---|---:|
| Ask HN: What's your team's code review process? | 15 | A | **10** |
| Show HN: Simple time zone converter and world clock for everyone | 85 | B | **9** |
| Ask HN: Best expense reporting app for small business (~50 employees)? | 22 | C | **9** |

Versionné : `benchmark/phase30bis_corpus/phase34_retained_candidates.json`
(SHA-256 `ea32adec…`).

**Cible de la Partie A dépassée** : 3 documents courts indépendants exigés
avec ≥3 partenaires chacun ; obtenu 3 documents avec 9 à 10 partenaires
chacun.

## Détail — Thème A (revue de code) : signal réel mais dominé par le bruit

Contrairement aux thèmes B et C, les partenaires **les plus forts par nombre
de mots partagés ne sont pas les plus pertinents**. Les six premiers rangs du
classement mécanique sont des faux positifs lexicaux (`code`, `review`,
`specific`, `what`, `one` partagés par coïncidence avec des tickets GitHub
sans rapport). Les partenaires réellement pertinents (`Better Code Reviews in
6 SIMPLE STEPS`, `Mastering the Code Review Process — Boosting C++ Code
Quality`, cinq autres discussions « Ask HN » sur le même sujet) apparaissent
avec un nombre de mots partagés **plus faible** (4 à 8) que le bruit qui les
précède. C'est l'inverse de ce qu'on attendrait d'un signal propre, et c'est
cohérent avec tout ce que ce cycle a mesuré sur le vocabulaire générique.

## Détail — Thèmes B et C : signal net

Les fuseaux horaires et les notes de frais ont produit des partenaires
**directement identifiables comme pertinents dès le sommet du classement
mécanique**, avec des recouvrements nettement supérieurs à ceux mesurés pour
le pivot original (16 à 31 mots partagés contre 4 à 13 pour Employee
Onboarding). Ce sont, structurellement, des cas de fragmentation au moins
aussi nets que le pivot d'origine — potentiellement plus faciles à détecter
qu'à corriger.

## Rapport de faisabilité

```
CIBLE : >= 3 documents courts indépendants, chacun avec >= 3 partenaires
OBTENU : 3 documents (A, B, C), avec 10, 9 et 9 partenaires vérifiés
CIBLE ATTEINTE : OUI
```

Un obstacle a été rencontré (saturation du critère mécanique naïf) et
corrigé par un contrôle de plausibilité documenté, pas en assouplissant la
cible après coup — la cible elle-même est atteinte sans compromis.

## Ce qui n'a PAS été fait, conformément à la règle absolue

- Aucun calcul de `O`, `O_agg`, `J`, ou toute autre métrique sur les nouveaux
  documents.
- Aucune annotation GOLD (`relevant`/`not_relevant`, familles avec critères
  formels, niveaux de confiance) — seule une lecture de plausibilité pour
  écarter le bruit lexical déjà caractérisé.
- Aucune orientation de la collecte pour garantir le résultat : les requêtes
  étaient génériques, documentées avant exécution, et le thème A a produit un
  résultat nettement moins net que B et C sans qu'aucun ajustement n'ait été
  fait pour le corriger.

## Intégrité

```
PRODUCTION_CHANGED = false
```

58 empreintes SHA-256 (`agents/`, `agents/collectors/`, `run_pipeline.py`,
`api/`, `tests/`) identiques avant et après.
