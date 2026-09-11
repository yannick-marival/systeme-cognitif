# Spécification de la machine d’états du noyau cognitif

## 1. Portée

Cette spécification formalise le noyau autour des Observations, Questions,
Claims, Evidences et Decisions. Les applications business, veille ou alerte
lisent les décisions ; elles ne produisent pas directement de connaissance.

Les seuls états épistémiques d’un Claim sont SUPPORTED, UNKNOWN et REFUTED.
CONTRADICTION_UNRESOLVED est un diagnostic de UNKNOWN, non un quatrième état :
il explique pourquoi aucune conclusion stable n’est justifiée.

## 2. Objets et cycle de vie

| Objet | État initial | Créateur | Liens requis | Immuable | Clôture ou révision |
|---|---|---|---|---|---|
| Observation | RECORDED | collecteur, import humain, résultat d’Action | source, contenu, provenance | identifiant, contenu récupéré, date de récupération | nouvelle version ou diagnostic ; jamais réécriture silencieuse |
| Question | OPEN | humain ou application sur diagnostic | objectif, claims visés, raison | identifiant, créateur, raison initiale | ANSWERED, CANCELLED ou REFINED avec historique |
| Claim | ACTIVE avec état UNKNOWN | humain ou règle explicite validant une proposition | texte atomique, scope, Question si disponible | identifiant, version, formulation déjà évaluée | peut être SPLIT ; ancienne version conservée |
| Evidence | CANDIDATE | extracteur ou LLM comme proposition | claim, observation, source, extrait, contexte, stance, provenance | Observation et extrait admis | ADMITTED ou REJECTED ; changement = nouvelle Evidence |
| Decision | ISSUED | contrôleur déterministe ou humain nommé | un Claim, une Policy, raisons, diagnostics | décision complète | SUPERSEDED par une nouvelle Decision, jamais mutée |

Source est une identité référencée par Observation : URL ou identifiant
canonique, publisher observable, origin déclarée et identités techniques. Elle
n’est pas un centre de raisonnement autonome et n’implique pas l’indépendance.

## 3. Transitions autorisées

| Objet | Transition | Préconditions | Effet | Interdit |
|---|---|---|---|---|
| Observation | RECORDED → SUPERSEDED | correction ou récupération plus complète explicitement reliée | nouvelle Observation, ancienne lisible | écraser contenu, URL ou provenance |
| Question | OPEN → ANSWERED | une Decision répond à l’objectif | lien vers Decision | fermer sans motif |
| Question | OPEN → CANCELLED | objectif invalidé, avec raison | Question historisée | effacer les Evidences |
| Question | OPEN → REFINED | scope trop large ou ambigu | nouvelle Question liée | changer l’objectif sans version |
| Claim | UNKNOWN → SUPPORTED | Policy satisfaite par Evidences admises concordantes | nouvelle Decision | passage direct depuis Observation ou LLM |
| Claim | UNKNOWN → REFUTED | Policy satisfaite par Evidences réfutantes admises | nouvelle Decision | absence de preuve = réfutation |
| Claim | SUPPORTED → UNKNOWN | contradiction admissible ou dépendance révisée | nouvelle Decision et diagnostic | moyenne compensatoire |
| Claim | REFUTED → UNKNOWN | nouvelle Evidence soutenante ou scope remis en cause | nouvelle Decision | effacer la réfutation |
| Claim | ACTIVE → SPLIT | CLAIM_SCOPE_AMBIGUOUS démontré | Claims enfants liés | modifier le texte déjà évalué |
| Evidence | CANDIDATE → ADMITTED | contrôles d’admission passent | exploitable par Policy | admission sans extrait vérifiable |
| Evidence | CANDIDATE → REJECTED | vérification, pertinence ou données insuffisantes | motif persisté | suppression silencieuse |
| Decision | ISSUED → SUPERSEDED | réévaluation par Evidence ou Policy versionnée | nouvelle Decision liée | mutation en place |

## 4. Claim atomique

Un Claim est une proposition testable dans un périmètre donné. Il est atomique
si une Evidence peut prendre une stance sans ambiguïté pour le même sujet,
temps, population et condition.

Attributs minimaux : claim_id, version, proposition, scope,
created_from_question, knowledge_state, policy_id et created_at.

Un LLM peut proposer un Claim ; il ne peut jamais le rendre persistant. Une
création persistante exige une règle ou une validation humaine vérifiant texte,
scope, auteur ou outil déclaré, identifiant et Question ou objectif associé.

Un Claim doit être scindé quand une Evidence peut soutenir une partie et
réfuter une autre, ou quand population, période ou mécanisme sont ambigus.

## 5. Evidence : admission et rejet

Cycle obligatoire :

    Observation → passage candidat → contexte → stance candidate
    → vérifications déterministes → Evidence ADMITTED ou REJECTED

Une Evidence admise contient au minimum :

    evidence_id, claim_id, observation_id, source_id,
    excerpt, context, stance, provenance_snapshot,
    dependency_status, admission_status, admission_reasons

Le LLM peut proposer le passage, contexte, stance et relations possibles. Le
code vérifie que Claim et Observation existent, que l’extrait est non vide et
verbatim, que le contexte le contient, que la stance vaut SUPPORTS ou REFUTES,
que la provenance est conservée, et que les relations de dépendance connues
sont attachées avant tout comptage.

Extrait absent, inventé, modifié, sans Claim, sans Observation ou sans stance
valide : REJECTED. Pertinence ambiguë, dépendance inconnue ou contradiction
n’invalident pas nécessairement le passage ; ils empêchent simplement la
Policy de conclure au-delà de ses règles.

## 6. Relations et indépendance

| Relation ou statut | Proposition | Confirmation | Conséquence | Ne prouve pas |
|---|---|---|---|---|
| DUPLICATE_OF | règle ou LLM | contenu identique, identité canonique ou humain | une contribution technique | origine informationnelle complète |
| SYNDICATED_FROM | règle, LLM ou humain | attribution, lien ou métadonnée vérifiable | DEPENDENT | que le contenu est faux |
| SAME_PUBLISHER | code | publisher identique | DEPENDENT pour comptage prudent | similarité sémantique |
| POTENTIAL_CONTRADICTION | LLM ou règle | revue de stance/scope ou humain | examen, éventuellement diagnostic | réfutation suffisante |
| UNKNOWN_DEPENDENCY | code ou humain | information insuffisante | non comptable comme indépendance confirmée | dépendance confirmée |
| INDEPENDENT_CONFIRMED | jamais par différence technique seule | justification positive versionnée | contribution possible à Policy | vérité du Claim |

Les seuls statuts de dépendance sont DEPENDENT,
INDEPENDENT_CONFIRMED et INDEPENDENCE_UNKNOWN. Une URL, domaine, plateforme
ou origin différente entraîne au plus INDEPENDENCE_UNKNOWN.

SUPPORTS et REFUTES sont des relations Evidence → Claim. Les relations du
tableau sont Evidence ↔ Evidence, Observation ↔ Observation ou Source ↔
Source. Elles sont centralisées : aucun module ne définit seul
l’indépendance.

## 7. Machine d’états

    Claim créé
        ↓
    UNKNOWN ── diagnostic ──► Question OPEN ──► recherche
        ▲                                      │
        │                                      ▼
        └──── nouvelle Observation ←──── Action ou collecte ciblée
                           │
                           ▼
                     Evidence CANDIDATE
                       │           │
                       ▼           ▼
                   REJECTED    ADMITTED
                                  │
                                  ▼
                          Sufficiency Policy
                     ┌────────┼────────┐
                     ▼        ▼        ▼
                 SUPPORTED REFUTED  UNKNOWN
                     │        │        │
                     └── nouvelle Evidence ou relation ──┘

Chaque application de Policy crée une Decision. La réévaluation emploie
l’ensemble des Evidences admises et relations connues, et garde la version de
Policy utilisée au moment de la Decision.

## 8. Sufficiency Policy

Une SUFFICIENCY_POLICY est explicite, déterministe, versionnée et attachée à
un Claim. Elle ne produit aucun score global.

Elle précise : périmètre, exigences de vérifiabilité, relations de
dépendance, suffisance soutenante, suffisance réfutante, traitement de la
contradiction et Questions ouvertes en cas de UNKNOWN.

Les conditions universelles sont : extrait verbatim, provenance conservée,
stance explicite, dépendance affichée et Decision historisée. Le nombre ou la
qualité de contributions nécessaires dépend du Claim et de sa Policy. Il
n’existe pas de règle universelle « deux sources = SUPPORTED ».

UNRESOLVED : les critères positifs de INDEPENDENT_CONFIRMED dépendent du
domaine. En leur absence, le système conserve INDEPENDENCE_UNKNOWN.

## 9. Diagnostics et recherche adaptative

| Diagnostic | Apparition | Disparaît lorsque | Question déclenchable | Impact |
|---|---|---|---|---|
| INSUFFICIENT_EVIDENCE | contributions insuffisantes | Evidence répondant à la Policy | quelle observation manque ? | UNKNOWN |
| INDEPENDENCE_UNKNOWN | aucune indépendance positive établie | attribution ou relation vérifiée | quelle source primaire manque ? | non comptable |
| CONTRADICTION_UNRESOLVED | supports et réfutations incompatibles | fait discriminant ou contexte résolu | quelle condition explique le désaccord ? | UNKNOWN |
| CLAIM_SCOPE_AMBIGUOUS | Claim non atomique | scission versionnée | quels sous-claims tester ? | suspend conclusion |
| RESEARCH_NOT_EXECUTED | Question ouverte sans tentative | tentative ou annulation | quelle stratégie est justifiée ? | UNKNOWN explicite |
| EVIDENCE_NOT_VERIFIABLE | candidate non contrôlable | extrait accessible ou rejet | source primaire accessible ? | jamais contributive |
| POTENTIAL_SEMANTIC_MISMATCH | contexte douteux | revue ou contexte suffisant | passage répond-il au Claim ? | pas suffisant seul |
| STALE_EVIDENCE | hors fenêtre de Policy | observation actuelle | quelle donnée récente ? | réévaluation |

Une Question a un objectif, stratégie, budget ou condition d’arrêt. Le noyau
ne boucle pas aveuglément : UNKNOWN est une conclusion acceptable.

## 10. Invariants formels

| ID | Invariant | Vérification possible | Violation |
|---|---|---|---|
| I01 | Observation possède identifiant et version immuables. | tenter réécriture | erreur ou nouvelle version |
| I02 | Evidence admise référence Observation existante. | intégrité référentielle | admission refusée |
| I03 | Extrait admis est verbatim. | recherche exacte dans contenu | EVIDENCE_NOT_VERIFIABLE |
| I04 | Evidence admise concerne exactement un Claim. | clé référentielle | admission refusée |
| I05 | Decision concerne un Claim et une Policy versionnée. | intégrité des références | décision refusée |
| I06 | Provenance traverse Observation → Evidence → Decision sans perte. | comparer snapshots | diagnostic de provenance |
| I07 | Différence technique ne confirme jamais indépendance. | cas URL/domain/origin distincts | INDEPENDENCE_UNKNOWN |
| I08 | Evidence DEPENDENT ne compte pas comme corroboration indépendante. | Policy sur copies | refus de compter |
| I09 | Contradiction ne se résout pas par moyenne ou majorité. | cas supports/refutes | UNKNOWN + diagnostic |
| I10 | Absence d’Evidence ne produit jamais REFUTED. | Claim sans recherche | UNKNOWN |
| I11 | Nouvelle Evidence crée nouvelle Decision sans effacer l’ancienne. | historique de réévaluation | échec d’intégrité |
| I12 | Proposition LLM non vérifiée ne modifie pas état. | candidate sans extrait | rejet ou attente |
| I13 | Application business ne modifie pas état épistémique. | tentative d’écriture | accès interdit |
| I14 | Aucun score global ne substitue une Decision. | audit des chemins de décision | violation architecturale |
| I15 | Observation sans Claim ne devient pas Evidence. | ingestion brute | reste Observation |
| I16 | Plusieurs Evidences d’une Source ne sont pas plusieurs voix. | source multi-passages | dépendance affichée |
| I17 | Evidence rejetée conserve son motif. | lecture du journal | motif obligatoire |
| I18 | Source indisponible après récupération ne retire pas Observation. | simulation URL morte | contenu conservé |

## 11. Scénarios adversariaux

| Cas | Entrée | Attendu | Invariant |
|---|---|---|---|
| A01 | une seule source primaire | UNKNOWN + INSUFFICIENT_EVIDENCE, sauf Policy explicitement différente | I08, I10 |
| A02 | deux contributions indépendantes positivement justifiées | Policy peut conclure SUPPORTED | I05, I07 |
| A03 | deux copies syndiquées | une famille DEPENDENT | I08 |
| A04 | deux domaines relayant même primaire | DEPENDENT | I07, I08 |
| A05 | origins différentes sans attribution | INDEPENDENCE_UNKNOWN | I07 |
| A06 | support et réfutation admissibles | UNKNOWN + CONTRADICTION_UNRESOLVED | I09 |
| A07 | Claim à deux propositions | CLAIM_SCOPE_AMBIGUOUS et scission | I04 |
| A08 | observation hors contexte | rejet ou mismatch | I03, I12 |
| A09 | observation pertinente mais faible | jamais SUPPORTED seule | I05 |
| A10 | Claim sans recherche | UNKNOWN + RESEARCH_NOT_EXECUTED | I10 |
| A11 | Observation sans Claim | reste Observation | I15 |
| A12 | une Observation, deux Claims | deux Evidences distinctes | I04, I16 |
| A13 | une Source, plusieurs Evidences | dépendance visible | I16 |
| A14 | Evidence nouvelle après Decision | nouvelle Decision, ancienne conservée | I11 |
| A15 | réfutation après SUPPORTED | réévaluation vers UNKNOWN ou maintien justifié | I09, I11 |
| A16 | Action apporte document | nouvelle Observation avec provenance Action | I01, I06 |
| A17 | extrait LLM absent | REJECTED + EVIDENCE_NOT_VERIFIABLE | I03, I12 |
| A18 | extrait admis modifié | nouvelle Evidence ou erreur | I01, I17 |
| A19 | URL nouvelle, même contenu | DUPLICATE_OF après confirmation | I08 |
| A20 | source devenue inaccessible | Observation et Evidence restent auditables | I18 |

## 12. Red-team de simplicité

| Problème | Impact | Simplification | Décision |
|---|---|---|---|
| supprimer Source | confusion document/publisher/origin | identité référencée, pas moteur | KEEP minimal |
| supprimer Relation | dépendance cachée | petit vocabulaire central | KEEP minimal |
| persister Action dès le départ | complexité sans besoin si aucune exécution | enregistrer d’abord son résultat comme Observation | MERGE initial |
| supprimer Decision | état et raisons se confondent | garder journal immuable | KEEP |
| créer état CONFLICTING | état supplémentaire sans action distincte | diagnostic de UNKNOWN | REJECT |
| automatiser indépendance positive | fausse certitude | justification positive ou humain | HUMAN/UNRESOLVED |
| boucle infinie | collecte sans progrès | budget et clôture de Question | REQUIRED |
| Decision sans Evidence | risque de conclusion vide | seulement UNKNOWN avec diagnostic | limité |
| Evidence sans Observation | non vérifiable | interdire | FORBIDDEN |
| application contourne noyau | retour des scores métier | lecture seule du savoir | FORBIDDEN |

## 13. Frontière LLM / déterministe / humain

| Opération | LLM autorisé | Code déterministe | Humain |
|---|---|---|---|
| proposer Claim | oui, candidate | forme, scope, provenance | valide si pas de règle |
| créer Claim persistant | non seul | versionne et applique règle | oui |
| extraire passage / stance | oui, candidate | vérifie verbatim et références | oui si ambigu |
| déclarer pertinence | proposition | filtre, diagnostic | oui |
| déclarer dépendance | proposition | confirme identités/copies | requis pour cas ambigus |
| admettre Evidence | non seul | contrôles d’admission | exception justifiée |
| changer Knowledge State | non | Policy + Decision | oui avec raison |
| choisir Action business | proposition possible | ne change jamais savoir | politique ou humain |

Règle : LLM = proposition ; code = vérification, état, provenance et
invariants ; humain = arbitrage lorsque l’établissement automatique est
insuffisant.

## 14. Architectural conflicts

AC-01 — ARCHITECTURE_COGNITIVE_TARGET.md évoque « au moins deux familles »
pour SUPPORTED et REFUTED. Cette spécification interdit une règle universelle
de ce type.

Résolution : cette valeur est illustrative. La règle normative est une
SUFFICIENCY_POLICY versionnée, adaptée au Claim. Le document cible n’est pas
modifié par cette étape.

## 15. Points non résolus

- Les conditions positives de INDEPENDENT_CONFIRMED doivent être définies par
  domaine ; elles ne se déduisent pas d’URL, domaine, plateforme ou origin.
- La première Policy générique reste à concevoir et tester sans calibration
  sur le GOLD historique.
- Le schéma de persistance et la migration ne sont pas définis ici.
- L’application appelante doit définir quand un humain valide un Claim ou une
  indépendance positive.
- La conservation d’Observations issues de sources ultérieurement
  indisponibles doit respecter les obligations applicables.

