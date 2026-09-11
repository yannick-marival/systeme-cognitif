# Migration vers le Cognitive Kernel

## 1. Objet

Cette migration protège le noyau contre les abstractions historiques tout en
évitant une réécriture simultanée de la collecte, de la recherche, du business,
de l’API et du dashboard.

Frontière cible :

    applications legacy → adaptateurs explicites → cognitive_kernel
    collecteurs → Observations seulement → cognitive_kernel

Aucune donnée historique ne doit être enrichie par inférence. Une provenance,
relation ou stance manquante reste inconnue et produit le Diagnostic adéquat.

## 2. Classification des modules

| Élément actuel | Fonction réelle | Classification | Destination / règle |
|---|---|---|---|
| agents/collectors/base.py | normalisation, identifiants, provenance | ADAPT | produire Source et Observation via adaptateur |
| agents/collectors/*.py | capteurs externes | KEEP | ne produire aucune Evidence ni Decision |
| run_collectors.py | orchestration et persistance de collecte | REWRITE | journaliser des Observations, conserver plan et run |
| agents/research_engine.py | stratégie, recherche, extraits verbatim | REWRITE | Question + Claim → Observations + Candidates Evidence |
| agents/evidence_update.py | transitions prudentes et contradiction | ADAPT | conserver idées/tests utiles, remplacer persistance et domaine ≠ indépendance |
| agents/evidence_engine.py | proximité lexicale, familles et Evidence | DEPRECATE | utilitaires possibles hors noyau ; aucune Evidence par proximité de corpus |
| agents/problem_clustering.py | groupes lexicaux | MOVE_TO_APPLICATION | découverte facultative, jamais création de Claim noyau |
| agents/opportunity_engine.py | signal mots-clés | MOVE_TO_APPLICATION | suggestion de Question seulement |
| agents/opportunity_validation.py | cohérence lexicale et formulation | MOVE_TO_APPLICATION | diagnostic de scope éventuel |
| agents/evidence_quality_gate.py | score et portes d’opportunité | REMOVE du noyau | remplacé par Evidence Admission + Sufficiency Policy |
| agents/opportunity_consolidation.py | agrégation par opportunité | DEPRECATE | remplacé par DecisionJournal par Claim |
| agents/experiment_validation.py | questions de validation | ADAPT | QuestionManager et DiagnosticEngine |
| agents/business_analysis.py | dossier business | MOVE_TO_APPLICATION | lecture des Decisions uniquement |
| agents/business_qualification.py | valeur et confiance | MOVE_TO_APPLICATION | métriques business explicitement séparées |
| agents/ranking_engine.py | priorité d’attention | MOVE_TO_APPLICATION | jamais Decision épistémique |
| agents/source_reputation.py | poids de plateforme appris | DEPRECATE | conserver historique humain séparé, aucun poids noyau |
| run_pipeline.py | chaîne opportunity centrique | DEPRECATE puis REWRITE | adaptateur application, jamais point d’autorité Claim |
| api/store.py et api/main.py | lecture / décisions application | REWRITE ultérieurement | accès noyau en lecture, Actions humaines séparées |
| static/index.html | tableau opportunités | REWRITE ultérieurement | vue Claims, Evidences, Decisions et diagnostics |
| memory/articles.json | fixtures d’Observations incomplètes | ADAPT | import legacy avec provenance absente explicite |
| memory/knowledge_state.json | historique question ancien | ARCHIVE | import seulement si trace reconstruisible |
| memory/opportunities.json et dérivés | projections legacy | ARCHIVE | pas une source de vérité noyau |
| benchmark/ | expérimentation et garde-fous | ARCHIVE + DIAGNOSTIC | jamais runtime ni calibration de Policy |
| tests legacy | invariants historiques | KEEP comme régression legacy | ne valident pas le noyau à eux seuls |

## 3. Classification des mécanismes

| Mécanisme | Classe | Traitement |
|---|---|---|
| O_agg | REMOVE | défaut structurel documenté, pas de remplaçant métrique |
| EPISTEMIC_STRENGTH | REMOVE du noyau | aucune moyenne ne décide |
| OPPORTUNITY score | LEGACY | affichage temporaire uniquement, puis suppression application |
| ranking | APPLICATION | priorité utilisateur après Decision |
| reputation | LEGACY | pas de poids épistémique |
| Jaccard | DIAGNOSTIC | proposition de pertinence, pas Admission ou Decision |
| SequenceMatcher | DIAGNOSTIC | proposition de duplication, jamais indépendance |
| core coverage | APPLICATION / DIAGNOSTIC | suggestion de scope, jamais Claim truth |
| family count | DIAGNOSTIC | regroupement technique, pas corroboration |
| origin | CORE provenance | preuve positive possible de dépendance seulement |
| domain | CORE provenance | identité technique, aucune indépendance inverse |
| provenance intent/query/run | CORE provenance | conserver sans perte |
| verbatim extraction | CORE | réutiliser dans EvidenceAdmission |
| UNKNOWN et contradiction | CORE | réutiliser et renforcer au niveau Claim |

## 4. Ordre de migration

1. Le package cognitive_kernel devient le seul producteur de Decision et de
   Claim.knowledge_state.
2. Un adaptateur d’import transforme une donnée legacy en Source et Observation
   sans produire Evidence ou Decision.
3. Le Research Engine devient le premier consommateur du noyau : il crée
   Candidates Evidence, jamais des états.
4. Les collecteurs passent par l’adaptateur Observation.
5. Le pipeline legacy devient une application qui peut ouvrir Questions et
   produire une vue Opportunity sans modifier le noyau.
6. API et dashboard passent en lecture des journaux du noyau.
7. Les scores et fichiers de sortie legacy deviennent des diagnostics ou
   archives, puis sont retirés des chemins d’exécution.
8. Les migrations de données existantes ne sont exécutées qu’avec rapport
   d’objets importés, inconnus et impossibles à reconstruire.

## 5. Adaptateur de collecte minimal

Entrée legacy minimale :

    id, title, text, url, date, platform, source, origin, provenance

Sortie noyau :

    Source(canonical_locator, publisher/origin/platform observés)
    Observation(captured_content, published_at, collection_provenance)

Les champs manquants ne sont pas générés. Une observation legacy peut être
importée, mais aucun Claim, Evidence, Relation d’indépendance ou Decision ne
doit être déduit automatiquement de sa forme.

## 6. Adaptateur de recherche minimal

Entrée :

    Question OPEN + Claim ACTIVE + stratégie limitée

Sortie :

    Observations récupérées
    Candidates Evidence explicitement rattachées au Claim
    Diagnostics de recherche

Le moteur de recherche ne crée ni SUPPORTED, ni REFUTED, ni
INDEPENDENT_CONFIRMED. Il passe ensuite le résultat à EvidenceAdmission,
DependencyResolver et SufficiencyEvaluator.

## 7. Données non migrables

| Donnée ancienne | Raisons de non-migration automatique | Traitement |
|---|---|---|
| score d’opportunité | mélange dimensions incompatibles | ARCHIVE |
| status d’opportunité | porte sur un cluster, pas un Claim | ARCHIVE |
| famille par domaine | indépendance implicitement supposée | Diagnostic historique |
| état knowledge sans lien complet | provenance/admission non reconstructibles | UNKNOWN + rapport |
| résultat Jaccard | pertinence non garantie | Diagnostic seulement |
| réputation plateforme | attribution causale non établie | ARCHIVE |
| dossier business | hypothèses et faits mélangés selon contrat ancien | application legacy en lecture |
| provenance absente | ne peut être inventée | Observation importée avec absence explicite |

## 8. Contrats de non-contournement

- Aucun module legacy ne peut écrire une Decision ou knowledge_state directement.
- Les collecteurs ne peuvent créer que Sources et Observations.
- Les adaptateurs ne peuvent transformer une relation technique en
  INDEPENDENT_CONFIRMED.
- L’application business ne peut utiliser un score comme entrée de
  SufficiencyEvaluator.
- Un import legacy ne peut compléter des valeurs inconnues.
- Benchmark ne peut être chargé dans le runtime du noyau.

## 9. Critères pour retirer un legacy path

Un chemin legacy peut être déprécié lorsque son équivalent noyau possède :

1. une couverture de test contractuelle au moins équivalente ;
2. un chemin d’audit complet Observation → Decision ;
3. aucune dépendance au score legacy ;
4. un adaptateur ou une migration explicite pour ses entrées utiles ;
5. une interface applicative qui expose UNKNOWN et diagnostics.

Avant ces conditions, le module reste isolé et étiqueté legacy ; il ne doit
pas contaminer le noyau.

## 10. Risques et points non résolus

- Le mapping automatisé d’articles historiques peut perdre le contexte de
  collecte et doit être échantillonné/audité avant toute migration de masse.
- Les choix de stockage physique et l’API du Journal devront être validés par
  les tests de reproductibilité.
- La migration du dashboard dépend de la définition de l’application business.
- Les fichiers actuellement modifiés de collecte appartiennent à des travaux
  existants ; ils ne doivent pas être écrasés pendant cette migration.

