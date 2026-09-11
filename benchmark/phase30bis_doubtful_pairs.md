# Phase 30bis — Partie 1 : les 6 paires douteuses

## Préalable — reproductibilité

Les artefacts `/tmp/p29_*.json` et `/tmp/p30_*.json` de la session qui a produit
la Phase 30 n'existent plus (changement de session, répertoire temporaire non
persistant). C'est exactement la lacune signalée en préalable n°9 de la
Phase 30 : les 28 cas n'étaient pas versionnés.

Les 7 documents nécessaires à cette partie (le pivot « Ask HN: Maintenance/
support heavy teams? » et les 6 vidéos comparées) ont été **retrouvés par
re-collecte** avec les requêtes exactes de la Phase 29 (`customer support
ticket backlog`, `customer support workflow automation`, plus deux requêtes
ciblées pour Zendesk et Intercom dont le premier passage n'avait pas ramené
l'item). Les identifiants Hacker News et YouTube étant stables, les 7 documents
retrouvés portent des titres strictement identiques à ceux cités dans le
rapport de Phase 30.

**Versionnés maintenant** : `benchmark/phase30bis_corpus/six_doubtful_pairs_sources.json`
(empreinte `4b4d4017…c6b8f`). C'est une correction partielle de la lacune —
elle ne couvre que cette sous-population, pas les 33 FP ni les 12 DILUTION
(traités en Partie 2).

Une divergence non résolue doit être signalée : le rapport Phase 30 chiffre à
15 le nombre de paires portées par le pivot « Ask HN: Good Employee
Onboarding… », alors que le dump détaillé des 28 fiches, tel que je m'en
souviens de la session précédente, semblait en montrer davantage. Cette
divergence n'est plus vérifiable — nouvelle manifestation du même problème de
reproductibilité. Je retiens le chiffre du rapport versionné (15) plutôt que
ma mémoire de la session précédente.

## Les 6 fiches

Document A est identique pour les six : **« Ask HN: Maintenance/support heavy
teams? »**. Lecture intégrale : un manager décrit une équipe de développement
(1 architecte data, 2 développeurs .NET, 2 analystes) qui supporte 200+
clients (ETL, développements sur mesure, intégrations), plus le support interne
(tickets, demandes de changement) et du développement neuf. Il a basculé
d'un cycle en cascade vers l'Agile en 2013, constate que l'Agile « ne convient
pas bien aux équipes à forte charge de maintenance/support », a regardé Lean et
Kanban, et demande l'avis de la communauté sur une méthodologie adaptée.

**Aucune mention, nulle part dans le texte, d'un outil logiciel, d'un CRM, de
ticketing, d'automatisation ou d'IA.** La question posée est entièrement
méthodologique : comment organiser une équipe technique dont la charge est
dominée par la maintenance et le support.

---

```
CASE_ID: CASE_06 (Phase 30, I=9 U=196 J=0.0459)
DOC_A: Ask HN: Maintenance/support heavy teams? (texte intégral ci-dessus)
DOC_B: Zendesk Tutorial For Customer Service 2026: How To Use Zendesk —
       « In this video we show you Zendesk Tutorial For Customer Service.
       It is really easy to use, and you can learn how to use it in just
       a few minutes... »
QUESTION_A: Comment faire évoluer la méthodologie de gestion de projet
       (Agile/Lean/Kanban) d'une équipe technique dont la charge est
       dominée par la maintenance et le support plutôt que par du
       développement neuf ?
SUJET_B: Comment utiliser le logiciel de ticketing Zendesk (tutoriel
       d'usage d'un outil commercial).
NIVEAU_DE_RECOUVREMENT: DISJOINT
CRITÈRE UTILISÉ POUR TRANCHER: A — « I've looked into Lean, Kanban, etc
       but am hesitant to switch to something else without hearing from
       the community about similar challenges and approaches » (demande
       de méthodologie, aucun outil cité). B — « It is really easy to
       use... follow this super helpful step-by-step tutorial » (tutoriel
       d'usage logiciel). Aucun chevauchement au-delà du mot « support »/
       « customer service ».
VERDICT: FAUX_ECHEC_ANNOTATION
CONFIANCE: HAUTE
```

```
CASE_ID: CASE_12 (Phase 30, I=7 U=184 J=0.0380)
DOC_A: Ask HN: Maintenance/support heavy teams?
DOC_B: Customer Support Works Automatically (n8n Tutorial – No Code
       Needed) — « Discover how top companies like Airbnb automate
       their entire customer support process... using n8n and AI tools
       like OpenAI. »
QUESTION_A: (identique)
SUJET_B: Comment automatiser la réponse aux emails de support client
       via n8n et l'IA, sans code.
NIVEAU_DE_RECOUVREMENT: DISJOINT
CRITÈRE: A ne mentionne aucune automatisation, aucun outil, aucune IA —
       seulement une méthodologie de gestion d'équipe. B porte
       exclusivement sur l'automatisation technique des réponses.
       L'inclusion exigerait que A demande explicitement une solution
       outillée ; ce n'est pas le cas.
VERDICT: FAUX_ECHEC_ANNOTATION
CONFIANCE: HAUTE
```

```
CASE_ID: CASE_14 (Phase 30, I=6 U=200 J=0.0300)
DOC_A: Ask HN: Maintenance/support heavy teams?
DOC_B: Putting AI to work for Customer Service — « The contact center—
       the hub of most customer service operations—has come a long
       way... generative AI can delight customers... »
QUESTION_A: (identique)
SUJET_B: Comment l'IA générative modernise les opérations de centre de
       contact (self-service, agents humains, opérations).
NIVEAU_DE_RECOUVREMENT: ADJACENT
CRITÈRE: Même domaine large (opérations de support client) mais
       problèmes distincts : A porte sur la méthodologie d'une équipe
       de développement à charge de maintenance, B sur la
       transformation technologique d'un centre de contact. A ne
       mentionne ni IA ni centre de contact.
VERDICT: FAUX_ECHEC_ANNOTATION
CONFIANCE: HAUTE
```

```
CASE_ID: CASE_17 (Phase 30, I=5 U=176 J=0.0284)
DOC_A: Ask HN: Maintenance/support heavy teams?
DOC_B: How to Automate Customer Support with AI Agents (10x Faster
       Query Handling) — « an AI Agent with Pinecone vector search can
       instantly respond to FAQs on any platform »
QUESTION_A: (identique)
SUJET_B: Automatiser la réponse aux questions fréquentes via un agent
       IA et une recherche vectorielle.
NIVEAU_DE_RECOUVREMENT: DISJOINT
CRITÈRE: Aucune mention d'agent IA, de FAQ ou de recherche vectorielle
       dans A. Même absence de demande outillée que les cas précédents.
VERDICT: FAUX_ECHEC_ANNOTATION
CONFIANCE: HAUTE
```

```
CASE_ID: CASE_18 (Phase 30, I=5 U=163 J=0.0307)
DOC_A: Ask HN: Maintenance/support heavy teams?
DOC_B: How To Build An AI Customer Support Agent with n8n (free
       template) — « this n8n automation that will respond to tickets
       & also generate FAQs... ready to deploy for your Zendesk,
       Gorgias, or Freshdesk CRM »
QUESTION_A: (identique)
SUJET_B: Construire un bot n8n qui répond automatiquement aux tickets
       d'un CRM de support (Zendesk/Gorgias/Freshdesk).
NIVEAU_DE_RECOUVREMENT: DISJOINT
CRITÈRE: A ne cite aucun CRM ni bot. Le mot « ticket » est partagé,
       mais dans deux sens différents : A l'emploie pour « demandes de
       changement internes », B pour « tickets client à router par
       IA ».
VERDICT: FAUX_ECHEC_ANNOTATION
CONFIANCE: HAUTE
```

```
CASE_ID: CASE_22 (Phase 30, I=3 U=149 J=0.0201)
DOC_A: Ask HN: Maintenance/support heavy teams?
DOC_B: Introduction to Workflows in Intercom — « Use Workflows in
       Intercom to easily automate tasks with assignment rules, SLAs,
       and more »
QUESTION_A: (identique)
SUJET_B: Utiliser la fonctionnalité Workflows d'Intercom pour
       automatiser l'assignation de tickets et les SLA.
NIVEAU_DE_RECOUVREMENT: DISJOINT
CRITÈRE: A ne mentionne ni Intercom, ni règle d'assignation, ni SLA.
       Produit spécifique cité dans B, absent de A.
VERDICT: FAUX_ECHEC_ANNOTATION
CONFIANCE: HAUTE
```

## Contrôle du biais de confirmation

Avant de conclure, vérification explicite dans le sens inverse : existe-t-il,
dans les six cas, un indice que A demande *implicitement* un outil ? Relecture
intégrale de A : les seuls verbes d'action sont « building the team »,
« bringing on a full-time Software Test Analyst », « looked into Lean, Kanban ».
Aucun ne désigne un logiciel. Le mot « support » y désigne une charge de
travail (heures passées), jamais un produit ou une fonction organisationnelle
outillée. Les six verdicts ne sont donc pas arrondis vers `FAUX_ECHEC` pour
améliorer le diagnostic : ils reposent sur l'absence totale, dans A, de toute
demande outillée — condition explicitement exigée par le protocole pour même
envisager `INCLUSION`.

## Tableau recalculé

| | Original (28) | Après correction (22) |
|---|---:|---:|
| INTER_SOURCE_RECALL | 0/28 = 0.0 % | 0/22 = 0.0 % (inchangé — les 6 cas retirés étaient déjà rejetés) |
| DILUTION | 12 (43 %) | **10 (45 %)** |
| LANGUE | 7 (25 %) | **7 (32 %)** |
| BRUIT_PLATEFORME | 5 (18 %) | **5 (23 %)** |
| VOCAB_DIFFERENT | 4 (14 %) | **0 (0 %)** |
| FAUX_ECHEC_ANNOTATION (hors dénominateur) | — | **6** |

`INTER_SOURCE_RECALL` ne change pas en valeur : les 6 cas retirés étaient déjà
comptés comme rejets, donc leur retrait ne modifie ni le numérateur (toujours
0) ni ne change le fait qu'aucune paire inter-source n'était acceptée. Il
change en revanche la **signification** du taux — 22 échecs réels documentés
au lieu de 28 dont 6 étaient des artefacts d'annotation.

**La catégorie VOCAB_DIFFERENT disparaît intégralement** (4 cas sur 4 étaient
ces faux échecs). Ce n'était pas un mécanisme du moteur : c'était un seul
document pivot comparé à quatre vidéos sans rapport, sous une annotation GOLD
trop généreuse.

## Diagnostic en une phrase

**Le taux LANGUE de la Phase 30 (25 %) n'était pas gonflé par l'erreur
d'annotation — il était au contraire dilué par elle : une fois les 6 faux
échecs retirés du dénominateur, il passe de 25 % (7/28) à 32 % (7/22), tandis
que la catégorie VOCAB_DIFFERENT, elle, s'effondre de 14 % à 0 %.**

## Répercussion sur le diagnostic de Phase 30

Le groupe L (« concept explicitement partagé »/DILUTION) reste dominant et
gagne même en proportion relative (43 % → 45 %). La conclusion de la Phase 30
— aucune des deux options du protocole n'est justifiée pour la majorité des
échecs, le problème est un rapport signal/union et non un déficit sémantique —
**se renforce** après correction : deux des quatre cas retirés étaient
précisément ceux qui auraient pu suggérer un besoin de représentation
sémantique (VOCAB_DIFFERENT), et ils s'avèrent être des artefacts.

Non traité ici, signalé pour mémoire : le cas 21 (le même pivot contre le
document GitHub français) n'était pas dans le périmètre de cette partie ; sa
classification LANGUE reste posée telle quelle.

```
PRODUCTION_CHANGED = false
GOLD_STANDARD_MODIFIED = false   (documenté ici, pas appliqué — décision séparée)
```
