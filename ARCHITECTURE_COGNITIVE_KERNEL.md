# Spécification fonctionnelle du Cognitive Kernel

## 1. Mission

Le noyau transforme des Observations traçables en Decisions auditables sur des
Claims. Il ne collecte pas pour créer une conclusion, ne classe pas des
opportunités, ne produit aucun score global et ne rend aucune Decision sur une
proposition LLM non vérifiée.

Flux canonique :

    Observation
      → Question
      → Claim
      → recherche ou sélection d’Observations
      → Candidate Evidence
      → Evidence Admission
      → Dependency and Contradiction Analysis
      → Policy Eligibility
      → Sufficiency Evaluation
      → Decision

Le noyau est une responsabilité unique composée de fonctions ; les noms de ce
document ne prescrivent ni classes, ni agents, ni structure de dossiers.

## 2. Contrats de responsabilités

| Responsabilité | Entrées | Sorties | Autorité | Interdit |
|---|---|---|---|---|
| ObservationRegistry | contenu et provenance de collecte | Observation immuable et Source référencée | enregistre ce qui a été reçu | qualifier comme preuve ou vérité |
| QuestionManager | objectif, diagnostic ou demande humaine | Question OPEN/ANSWERED/CANCELLED/REFINED | borne la recherche | produire une Decision |
| ClaimManager | proposition candidate, scope, Question | Claim atomique versionné ou scission | valide forme et lignée | laisser LLM créer seul un Claim persistant |
| EvidenceAdmission | candidate, Claim, Observation, Source | Evidence ADMITTED ou REJECTED et diagnostics | vérifie trace et intégrité | conclure SUPPORTED/REFUTED |
| DependencyResolver | Evidences et Observations | Relations et dependency_status | confirme seulement relations justifiées | inférer indépendance par différence technique |
| ContradictionDetector | Evidences admises, scope et stances | POTENTIAL_CONTRADICTION ou relation confirmée | détecte incompatibilité de Claim | trancher par majorité |
| SufficiencyEvaluator | Claim, Policy versionnée, Evidences éligibles, Relations, Diagnostics | résultat et conditions évaluées | applique logique déterministe | utiliser score, ranking ou réputation |
| DecisionJournal | résultat d’évaluation | Decision append-only et projection knowledge_state | conserve historique | muter Decision antérieure |
| DiagnosticEngine | invariant ou Policy non satisfaite | Diagnostic ouvert/résolu | rend les limites actionnables | créer quatrième état épistémique |

## 3. Interfaces conceptuelles

### 3.1 ObservationRegistry

    register_observation(captured_content, source_identity, provenance)
        → Observation, Source

Préconditions : contenu réellement reçu, retrieved_at et identité technique
connue ou explicitement inconnue. Postconditions : content_hash, provenance et
référence Source sont persistés. En cas de nouveau contenu, crée une nouvelle
Observation ; jamais une mutation.

### 3.2 QuestionManager

    open_question(objective, target_claims, reason, research_plan)
        → Question

    close_question(question_id, outcome, reason)
        → Question version historisée

Une Question ouvre la recherche seulement avec objectif, condition d’arrêt et
raison. Recherche sans Question reste collecte d’Observations brutes.

### 3.3 ClaimManager

    propose_claim(proposal, scope, supporting_observations)
        → Claim candidate

    create_claim(candidate, validated_scope, policy_reference)
        → Claim

    split_claim(claim_id, child_claims, reason)
        → Claim lineage

La création exige une validation humaine ou règle explicite. Le Claim doit
être atomique, porter un scope et une Policy. Toute reformulation substantielle
crée version ou enfant.

### 3.4 EvidenceAdmission

    admit_evidence(claim_id, observation_id, excerpt, context, stance,
                   provenance_snapshot)
        → Evidence ADMITTED or REJECTED, Diagnostics

Contrôles obligatoires : références existantes ; extrait verbatim et non vide ;
contexte contenant l’extrait ; stance SUPPORTS ou REFUTES ; provenance
conservée ; scope suffisamment défini. Toute Evidence rejetée conserve son
motif. Admission ne vaut ni indépendance, ni sufficiency.

### 3.5 DependencyResolver

    propose_relation(from_object, to_object, relation_type, rationale)
        → Relation PROPOSED

    confirm_relation(relation_id, justification)
        → Relation CONFIRMED

    evaluate_dependency(evidence_ids, claim_scope)
        → dependency statuses and Relations

Le Resolver utilise les Relations de l’Independence Policy. Il peut confirmer
DUPLICATE_OF, SYNDICATED_FROM, SAME_PUBLISHER et SAME_PRIMARY_SOURCE quand les
faits sont vérifiables. En absence de preuve positive, il retourne
INDEPENDENCE_UNKNOWN ; il ne crée jamais INDEPENDENT_CONFIRMED sur la seule
base d’URL, domaine, plateforme, origin, auteur ou langue distincts.

### 3.6 ContradictionDetector

    detect_contradictions(claim_id, evidence_ids, scope)
        → Relations, Diagnostics

Il vérifie que SUPPORTS et REFUTES portent sur le même scope. Une
contradiction non résolue est une relation/diagnostic et impose UNKNOWN à une
Policy qui ne possède pas de règle objective de résolution.

### 3.7 SufficiencyEvaluator

    evaluate_policy(claim, policy_version, admitted_evidences,
                    relations, diagnostics, evaluation_time)
        → result, conditions, eligible, used, excluded, diagnostics

Le résultat est seulement SUPPORTED, REFUTED ou UNKNOWN. L’évaluateur applique
les conditions déclaratives de la Policy : intégrité, scope, temporalité,
dépendance, contradiction et conditions de Claim type. Il ne lit pas scores
historiques, ranking, réputation, similarité brute, famille technique ou
nombre brut de documents.

### 3.8 DecisionJournal

    journal_decision(evaluation)
        → Decision

    supersede_decision(previous_decision_id, evaluation)
        → Decision

Toute Decision contient Claim, version de Policy, conditions évaluées,
Evidences éligibles/utilisées/exclues, Relations, Diagnostics et empreinte
reproductible. Une nouvelle évaluation crée une Decision nouvelle, jamais une
mise à jour.

### 3.9 DiagnosticEngine

    open_diagnostic(code, subject, rationale)
        → Diagnostic

    resolve_diagnostic(diagnostic_id, resolution_reference)
        → Diagnostic resolution

Les diagnostics servent à ouvrir une Question, stopper une conclusion ou
expliquer UNKNOWN. Ils ne modifient pas directement knowledge_state.

## 4. Flux et frontières

Le noyau traite une Observation sans Claim comme un fait enregistré. Il peut
recevoir une Observation associée à plusieurs Claims, mais crée des Evidences
distinctes. Il peut admettre plusieurs Evidences d’une même Source sans les
compter comme plusieurs unités indépendantes.

Les collecteurs et le moteur de recherche produisent seulement des
Observations et provenance. Les applications créent Questions et peuvent
proposer des Claims ou Actions. Seul SufficiencyEvaluator suivi de
DecisionJournal modifie la projection Claim.knowledge_state.

## 5. Frontière LLM

| Opération | LLM | Contrôle noyau |
|---|---|---|
| proposer Claim | autorisé, candidate | validation de scope et création explicite |
| proposer extrait/contexte/stance | autorisé, candidate | contrôle verbatim, références et stance |
| proposer relation/dépendance | autorisé, candidate | confirmation justifiée |
| proposer contradiction | autorisé, candidate | validation de scope et relations |
| proposer Question | autorisé | objectif et condition d’arrêt requis |
| SUPPORTED, REFUTED, Decision | interdit | Evaluator déterministe + Journal |
| INDEPENDENT_CONFIRMED | interdit | Independence Policy ou validation humaine historisée |
| modifier provenance | interdit | Registry append-only |

Le LLM peut réduire le travail de lecture, jamais devenir autorité
épistémique.

## 6. Invariants couverts

| Invariant State Machine | Contrat qui le garantit | Test contractuel requis |
|---|---|---|
| I01 Observation immuable | ObservationRegistry | réécriture crée version |
| I02 Evidence → Observation | EvidenceAdmission | Observation manquante rejetée |
| I03 verbatim | EvidenceAdmission | extrait inventé rejeté |
| I04 Evidence → Claim | EvidenceAdmission | Claim manquant rejeté |
| I05 Decision → Claim/Policy | DecisionJournal | référence absente refusée |
| I06 provenance préservée | Registry + Admission + Journal | audit path complet |
| I07 différence technique insuffisante | DependencyResolver | domaines/origins distincts inconnus |
| I08 DEPENDENT non comptable | Evaluator | copies ne créent pas diversité |
| I09 contradiction non moyennée | Detector + Evaluator | supports/refutes = UNKNOWN |
| I10 absence ≠ réfutation | Evaluator | Claim sans Evidence = UNKNOWN |
| I11 réévaluation historisée | DecisionJournal | ancienne Decision conservée |
| I12 LLM non autorité | Candidate boundary | proposition LLM non vérifiée |
| I13 business séparé | API/application boundary | écriture état refusée |
| I14 score absent | Evaluator | score injecté sans effet |
| I15 Observation ≠ Evidence | Registry + Admission | ingestion brute sans Decision |
| I16 Source multi-Evidence | Resolver + Evaluator | une Source, une unité dépendante |
| I17 rejet expliqué | Admission + Diagnostic | Evidence rejetée avec motif |
| I18 source inaccessible | Registry | snapshot persistant rejouable |

## 7. Séquence d’exécution déterministe

1. Charger Claim, sa Policy versionnée et l’instant d’évaluation.
2. Charger Evidences ADMITTED pour cette version de Claim.
3. Écarter seulement selon des conditions explicites, avec motif.
4. Évaluer Relations CONFIRMED et statuts de dépendance.
5. Évaluer contradictions par scope.
6. Évaluer temporalité et autres conditions de Policy.
7. Retourner UNKNOWN si condition bloquante ou insuffisance.
8. Retourner SUPPORTED ou REFUTED seulement si toutes les conditions de la
   Policy appropriée sont satisfaites.
9. Journaliser une Decision contenant toutes les entrées et sorties.

À mêmes Claim, Evidences, Relations, Diagnostics, Policy et instant
d’évaluation, le résultat doit être identique.

## 8. Cas d’échec normatifs

| Situation | Comportement noyau |
|---|---|
| provenance absente | conserver absence ; Policy peut retourner UNKNOWN |
| Evidence non vérifiable | REJECTED + EVIDENCE_NOT_VERIFIABLE |
| relation candidate seule | aucune conséquence de comptage |
| independance inconnue | pas de contribution indépendante |
| contradiction non résolue | UNKNOWN + diagnostic |
| Policy absente pour SPECIALIZED_CLAIM | UNKNOWN + REQUIRES_FUTURE_RESEARCH |
| source inaccessible après capture | audit via snapshot, jamais suppression |
| entrée LLM sans extrait | candidate rejetée |
| application business écrit knowledge_state | appel refusé |
| score ancien fourni | ignoré par Evaluator |

## 9. Contrats de test à écrire lors de l’implémentation

Les tests devront couvrir I01 à I18 individuellement, plus les transitions
UNKNOWN → SUPPORTED, UNKNOWN → REFUTED, SUPPORTED → UNKNOWN et REFUTED →
UNKNOWN. Ils couvriront au minimum : primaire authentifié borné, secondaire
seul, copies syndiquées, domaine/origin distincts, contradiction, Claim
ambigu, Evidence inventée, Observation sans Claim, plusieurs Claims depuis une
Observation, Evidence après Decision, Policy nouvelle, source indisponible et
déterminisme de réévaluation.

Aucun test ne doit calibrer une Policy sur le GOLD historique. Les tests
assertent des invariants et relations, non une performance de score.

## 10. Points non résolus

- La forme exacte des Policies de domaine et le mécanisme de leur chargement
  restent à décider avant implémentation.
- Le support de recherche distante et des budgets appartient au Research
  Engine, pas au Kernel.
- La forme d’autorisation humaine et les identités applicatives restent à
  définir.
- API, dashboard et adaptation des JSON historiques sont hors de ce contrat et
  seront traités après le Kernel.

