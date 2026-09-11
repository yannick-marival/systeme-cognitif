# Modèle de persistance du noyau cognitif

## 1. Objectif

Le stockage doit permettre de reconstruire toute Decision, même si une source
distante devient inaccessible :

    Decision → Policy et version → conditions évaluées
    → Evidences éligibles et admises → extraits verbatim
    → Observations → Sources → provenance
    → relations de dépendance et diagnostics

Le modèle est append-only pour les faits, les relations, les diagnostics et
les décisions. Une information nouvelle crée une version ou un nouvel objet ;
elle ne réécrit jamais silencieusement une trace existante.

## 2. Objets persistants minimaux

| Objet | Rôle | Identité | Versionné | Suppression |
|---|---|---|---|---|
| Source | identité technique et éditoriale observée | source_id | oui, pour métadonnées corrigées | interdite si référencée |
| Observation | contenu récupéré à un instant et provenance | observation_id | oui, nouvelle Observation reliée | interdite |
| Question | objectif de recherche et condition d’arrêt | question_id | oui, par raffinement | interdite, fermeture seulement |
| Claim | proposition atomique et scope | claim_id | oui, nouvelle version ou scission | interdite après Evidence |
| Evidence | passage d’Observation évalué pour un Claim | evidence_id | oui, nouveau passage/contexte/stance | interdite |
| Relation | lien typé entre objets | relation_id | oui, nouvelle assertion ou invalidation | interdite |
| Diagnostic | raison contrôlable d’une limite ou anomalie | diagnostic_id | non, remplacé par nouveau diagnostic | interdite |
| Decision | évaluation déterministe d’un Claim par Policy | decision_id | non, superseded par nouvelle Decision | interdite |

Ces huit objets sont nécessaires. Source évite de confondre document,
publisher, origin et primaire ; Relation évite de cacher dépendance et
contradiction dans des champs booléens ; Diagnostic évite de confondre une
raison d’UNKNOWN avec un état épistémique.

## 3. Enveloppe commune

Tous les objets enregistrent :

    id
    schema_version
    created_at
    created_by
    record_status
    supersedes ou superseded_by, lorsque applicable
    provenance_of_creation, si créée par une recherche ou une Action

created_by distingue humain, collecteur, règle déterministe, import ou modèle
proposant une candidate. Un LLM peut figurer dans created_by d’une proposition,
jamais seul dans une Decision ou une confirmation d’indépendance.

record_status sert uniquement à l’intégrité du journal : ACTIVE, SUPERSEDED ou
RETRACTED_WITH_REASON. Il ne remplace ni lifecycle_state de Claim, ni
knowledge_state, ni Evidence.status.

## 4. Source

| Champ | Obligatoire | Règle |
|---|---|---|
| source_id | oui | identifiant immuable |
| canonical_locator | oui si connu | URL ou identifiant technique observé |
| publisher | non | valeur observée, jamais inventée |
| origin | non | identité déclarée ou observée, avec méthode |
| author | non | valeur observée |
| platform | non | canal de récupération |
| first_observed_at | oui | date de première Observation connue |
| identity_evidence | oui | faits ayant permis la normalisation |
| source_version | oui | nouvelle version si métadonnées corrigées |

Source ne contient ni réputation, ni score de fiabilité, ni booléen
d’indépendance. Ses métadonnées sont des observations d’identité, non des
verdicts épistémiques.

## 5. Observation et provenance

Une Observation est un snapshot conservé de ce qui a été accessible lors de
la récupération. Elle reste auditée si le site ou document disparaît.

| Champ | Obligatoire | Règle |
|---|---|---|
| observation_id | oui | identifiant immuable |
| source_id | oui | Source existante |
| captured_content | oui | contenu, extrait ou données effectivement reçues |
| content_hash | oui | intégrité du snapshot |
| retrieved_at | oui | date de récupération |
| published_at | non | valeur déclarée, distincte de retrieved_at |
| content_type | oui | texte, donnée structurée, image transcrite ou autre |
| collector_id | non | capteur ou import |
| collection_provenance | oui si recherche | intention, requête, run, paramètres autorisés |
| parent_action_id | non | Action ayant produit l’Observation |
| availability_at_capture | oui | accessible, fourni par import, ou autre fait observé |
| observation_version | oui | version de snapshot |

Un contenu corrigé, enrichi ou récupéré plus complètement crée une nouvelle
Observation reliée par Relation SUPERSEDES_OBSERVATION. L’ancienne reste
conservable et lisible. Une provenance absente reste absente ; elle ne peut
pas être reconstruite a posteriori comme si elle était primaire.

## 6. Question

| Champ | Obligatoire | Règle |
|---|---|---|
| question_id | oui | identifiant immuable |
| objective | oui | ce que la recherche cherche à déterminer |
| target_claim_ids | oui | au moins un Claim ou intention de Claim |
| opened_because | oui | diagnostic, demande humaine ou application |
| research_plan | non | stratégie, budget, profondeur et condition d’arrêt |
| lifecycle_state | oui | OPEN, ANSWERED, CANCELLED ou REFINED |
| close_reason | non | obligatoire à fermeture |
| parent_question_id | non | raffinement ou sous-question |
| created_at / closed_at | oui / non | horodatage |

Une Question ne devient pas une Evidence ou une Decision. Elle peut ouvrir une
recherche et ses résultats deviennent Observations.

## 7. Claim

Claim sépare explicitement son cycle de vie de son état de connaissance.

    lifecycle_state = ACTIVE | SPLIT
    knowledge_state = UNKNOWN | SUPPORTED | REFUTED

| Champ | Obligatoire | Règle |
|---|---|---|
| claim_id | oui | identifiant stable de la lignée |
| claim_version | oui | incrément à toute reformulation substantielle |
| proposition | oui | texte atomique |
| scope | oui | sujet, population, temps et condition pertinents |
| claim_type | oui | PRIMARY_FACT, GENERALIZED_CLAIM ou SPECIALIZED_CLAIM |
| lifecycle_state | oui | ACTIVE ou SPLIT |
| knowledge_state | oui | projection de la dernière Decision |
| created_from_question_id | non | Question d’origine si disponible |
| policy_id / policy_version | oui | Policy à appliquer |
| parent_claim_id | non | scission ou raffinement |
| split_reason | non | obligatoire si SPLIT |

knowledge_state est une vue matérialisée pour lecture ; Decision reste
l’autorité historique. Une modification de proposition ou scope produit une
nouvelle version ou des Claims enfants. Elle ne modifie pas les Evidences
existantes.

## 8. Evidence

Evidence représente le lien entre un passage et un Claim. Elle ne réécrit pas
l’Observation.

| Champ | Obligatoire | Règle |
|---|---|---|
| evidence_id | oui | identifiant immuable |
| claim_id / claim_version | oui | Claim et version existants |
| observation_id / source_id | oui | objets existants et cohérents |
| excerpt | oui | sous-chaîne verbatim de captured_content |
| context | oui | contexte conservé contenant excerpt |
| stance | oui | SUPPORTS ou REFUTES |
| status | oui | CANDIDATE, ADMITTED ou REJECTED |
| admission_reasons | oui | contrôles passés ou motifs de rejet |
| policy_eligibility | oui | NOT_EVALUATED, ELIGIBLE ou INELIGIBLE |
| eligibility_reasons | oui | conditions applicables |
| dependency_status | oui | DEPENDENT, INDEPENDENT_CONFIRMED ou INDEPENDENCE_UNKNOWN |
| temporal_validity | oui | compatible, stale, unknown ou non applicable |
| provenance_snapshot | oui | provenance de l’Observation au moment de l’admission |
| proposed_by | oui | humain, règle ou LLM candidate |
| admitted_at / rejected_at | conditionnel | cohérent avec status |

CANDIDATE n’est pas exploitable par Policy. ADMITTED ne signifie ni ELIGIBLE,
ni COUNTED. Une Evidence n’a pas de champ COUNTED mutable : chaque Decision
enregistre plutôt les evidence_ids éligibles et celles effectivement utilisées,
afin que le comptage reste propre à une Policy et à sa version.

## 9. Relation

Relations sont append-only et dirigées. Elles peuvent relier Source, Observation,
Evidence, Claim, Question ou Decision selon le type.

| Champ | Obligatoire | Règle |
|---|---|---|
| relation_id | oui | identifiant immuable |
| relation_type | oui | vocabulaire contrôlé |
| from_object / to_object | oui | type et identifiant référencés |
| status | oui | PROPOSED, CONFIRMED, REJECTED ou SUPERSEDED |
| rationale | oui | justification contrôlable |
| supporting_observation_ids | non | sources de la relation |
| proposed_by / confirmed_by | oui / conditionnel | méthode et auteur |
| policy_scope | non | Claim concerné si relation dépend de son contenu |
| created_at | oui | horodatage |

Vocabulaire initial :

    DUPLICATE_OF
    SYNDICATED_FROM
    SAME_PUBLISHER
    SAME_PRIMARY_SOURCE
    UNKNOWN_DEPENDENCY
    INDEPENDENT_CONFIRMED
    POTENTIAL_CONTRADICTION
    SUPERSEDES_OBSERVATION
    REFINES
    SPLITS
    SUPERSEDES_DECISION

Une relation PROPOSED ne modifie pas seule l’éligibilité. Une relation
CONFIRMED de dépendance met à jour l’évaluation future, sans muter les
anciennes Decisions.

## 10. Diagnostic

| Champ | Obligatoire | Règle |
|---|---|---|
| diagnostic_id | oui | identifiant immuable |
| code | oui | vocabulaire contrôlé |
| subject_type / subject_id | oui | objet concerné |
| severity | oui | information, warning ou blocking ; non épistémique |
| rationale | oui | fait déclencheur |
| related_evidence_ids | non | objets impliqués |
| opened_at / resolved_at | oui / non | résolution par nouveau Diagnostic ou Relation |
| resolution_reference | non | objet ayant justifié la résolution |

Codes initiaux : INSUFFICIENT_EVIDENCE, INDEPENDENCE_UNKNOWN,
CONTRADICTION_UNRESOLVED, CLAIM_SCOPE_AMBIGUOUS, RESEARCH_NOT_EXECUTED,
EVIDENCE_NOT_VERIFIABLE, POTENTIAL_SEMANTIC_MISMATCH, STALE_EVIDENCE et
REQUIRES_FUTURE_RESEARCH.

Un Diagnostic résolu n’est pas effacé. Il est relié à une résolution
historisée.

## 11. Decision Journal

Une Decision est l’unique autorité pour une transition de knowledge_state.

| Champ | Obligatoire | Règle |
|---|---|---|
| decision_id | oui | identifiant immuable |
| claim_id / claim_version | oui | Claim évalué |
| policy_id / policy_version | oui | Policy exacte |
| result | oui | UNKNOWN, SUPPORTED ou REFUTED |
| conditions_evaluated | oui | liste explicite de conditions |
| conditions_satisfied | oui | sous-ensemble explicite |
| conditions_failed | oui | sous-ensemble explicite |
| eligible_evidence_ids | oui | Evidences vérifiées pour cette Policy |
| used_evidence_ids | oui | Evidences ayant fondé la conclusion |
| excluded_evidence_ids | oui | Evidence et motif d’exclusion |
| diagnostic_ids | oui | diagnostics actifs utilisés |
| contradiction_relation_ids | oui | relations examinées |
| created_at | oui | horodatage |
| created_by | oui | évaluateur déterministe ou humain nommé |
| supersedes | non | Decision précédente |
| reproducibility_input_hash | oui | empreinte du jeu d’entrée et de Policy |

Une Decision UNKNOWN peut avoir une liste vide de used_evidence_ids, mais doit
contenir diagnostics et conditions échouées. Une Decision SUPPORTED ou REFUTED
doit contenir au moins une Evidence éligible et utilisée.

## 12. Actions et résultats

Action n’est pas un objet cœur persistant avant qu’une application exécute
réellement une action. Lorsqu’elle existe, elle est journalisée par :

    action_id, requested_by, requested_at, action_type,
    input_references, execution_status, result_observation_ids

Son résultat devient une nouvelle Observation. Action ne modifie jamais
directement Claim.knowledge_state ni une Decision.

## 13. Immutabilité et révision

| Situation | Mécanisme correct | Interdit |
|---|---|---|
| contenu source corrigé | nouvelle Observation + relation | modifier captured_content |
| Claim ambigu | Claims enfants + SPLITS | remplacer proposition en place |
| extrait mieux sélectionné | nouvelle Evidence | modifier excerpt admis |
| dépendance découverte | nouvelle Relation CONFIRMED + nouvelle Decision | réécrire ancienne Decision |
| Policy modifiée | nouvelle version + nouvelle Decision | appliquer rétroactivement |
| source inaccessible | Diagnostic éventuel, Observation conservée | effacer données historiques |
| erreur de saisie | record RETRACTED_WITH_REASON + correction liée | suppression silencieuse |

## 14. Chemin d’audit et intégrité

Le chemin d’audit est complet si et seulement si une Decision permet de
résoudre toutes ses références jusqu’aux snapshots d’Observation et à leur
provenance. La disponibilité actuelle de l’URL n’est jamais requise pour
auditer une Decision passée.

Intégrités référentielles minimales :

1. Evidence.admission ne peut réussir si Observation, Source et Claim manquent.
2. Decision ne peut exister sans Claim, Policy et liste de conditions.
3. Relation ne peut exister sans objets référencés et rationale.
4. Diagnostic doit identifier son objet sujet.
5. Une Decision ne peut supersede qu’une Decision du même Claim.
6. Observation et Evidence admises conservent leurs hashes de contenu.
7. Toute provenance transmise est incluse dans provenance_snapshot.

## 15. États interdits

- Evidence ADMITTED sans extrait verbatim ou Observation.
- Evidence ELIGIBLE avec status différent de ADMITTED.
- Decision SUPPORTED ou REFUTED sans used_evidence_ids.
- Decision réécrite au lieu d’être superseded.
- Claim connaissance SUPPORTED ou REFUTED sans Decision correspondante.
- Relation INDEPENDENT_CONFIRMED sans rationale positive.
- Source doté d’un score de réputation épistémique.
- Policy ou Decision contenant truth_probability, score global ou ranking.

## 16. Points non résolus

- Le support de stockage concret, transactions et index ne sont pas choisis.
- La rétention légale de captured_content doit être définie hors de ce modèle.
- Les valeurs de severity sont opérationnelles et ne doivent jamais agir comme
  score de Decision.
- La compatibilité avec les JSON historiques est une question de migration, non
  une permission de fabriquer provenance ou Relations.
## 14. Import idempotent et persistance par lot

La frontière d'import capteur → Kernel attribue à chaque capture exacte une
empreinte déterministe d'ingestion. Une relance avec la même capture réutilise
les `source_id` et `observation_id` existants et n'ajoute aucun événement au
journal. Une capture réellement nouvelle (contenu, identifiant source, instant
de capture ou classification différents) reste une nouvelle Observation.

Pour les imports volumineux déjà validés, le Kernel peut différer l'écriture
disque pendant un lot. Les événements sont ajoutés en mémoire selon les mêmes
règles append-only puis le journal complet est persisté atomiquement une seule
fois à la fin du lot. En cas d'exception, les seuls événements non persistés du
lot sont annulés en mémoire ; aucun lot partiel n'est écrit. Cette optimisation
ne modifie ni les objets épistémiques ni les règles de Decision.

