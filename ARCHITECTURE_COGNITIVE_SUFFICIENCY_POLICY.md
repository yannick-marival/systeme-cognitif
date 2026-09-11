# Première Sufficiency Policy du noyau cognitif

## 1. Objectif

Une SUFFICIENCY_POLICY détermine, pour un Claim versionné, si les Evidences
admises permettent une Decision SUPPORTED, REFUTED ou si le résultat doit rester
UNKNOWN. Elle n’est ni une métrique de confiance, ni une optimisation de
benchmark, ni une règle de popularité.

Une Decision explicable suit toujours ce chemin :

    Decision → version de Policy → conditions satisfaites ou échouées
    → Evidences éligibles → Evidences admises → extrait verbatim
    → Observation → provenance → relations et diagnostics

## 2. Définition formelle

Une Policy est le tuple conceptuel suivant :

    policy_id, policy_version, claim_type, conditions,
    effective_at, created_at, rationale

Une Policy est déterministe : à ensemble identique de Claims, Evidences,
relations et version de Policy, elle produit le même résultat. Elle est
versionnée : une modification ne mute jamais une Decision passée ; elle
déclenche une réévaluation et une nouvelle Decision.

La première Policy n’introduit aucun score global, moyenne, vote, seuil appris,
réputation, ni agrégation opaque.

## 3. Chaîne obligatoire avant comptage

Une Evidence existante n’est pas nécessairement une Evidence admise, éligible,
indépendante, ou suffisante.

    Observation
      → Evidence candidate
      → ADMITTED ou REJECTED
      → Policy eligibility
      → sufficiency
      → Decision

Conditions universelles d’admission :

1. Claim, Observation et Source référencés existent.
2. L’extrait est non vide, conservé et verbatim dans l’Observation.
3. Le contexte de l’extrait est conservé.
4. La stance est explicitement SUPPORTS ou REFUTES.
5. La provenance disponible est conservée.
6. Le périmètre de Claim est assez clair pour rattacher le passage.

Une Evidence ADMITTED devient éligible seulement si sa stance est pertinente
pour la Decision, si sa dépendance est connue ou explicitement inconnue, si
son contexte ne contredit pas son utilisation, et si les contraintes
temporelles de la Policy sont satisfaites.

## 4. Principes normatifs

- Absence de recherche, absence d’Evidence ou Evidence rejetée ne réfutent pas
  un Claim.
- Une URL, un domaine, une plateforme ou une origin différente ne confirme pas
  l’indépendance.
- Plusieurs passages de la même Source sont plusieurs Evidences, mais une seule
  voix dépendante.
- Une contradiction admissible reste visible ; elle ne se résout jamais par
  moyenne, majorité, score ou réputation.
- Une Policy ne conclut pas à partir de similarité lexicale, Jaccard,
  SequenceMatcher, core coverage ou signal de ranking.
- UNKNOWN est une sortie réussie lorsque les conditions logiques de conclusion
  ne sont pas établies.

## 5. Taxonomie minimale des Claims

Trois classes sont nécessaires. Les autres catégories proposées peuvent être
traitées comme contraintes de scope ou comme Policies spécialisées seulement si
un cas d’usage le justifie.

| Type | Définition | Pourquoi une Policy distincte |
|---|---|---|
| PRIMARY_FACT | fait borné attestable par un détenteur primaire authentifié : publication, prix affiché, événement enregistré, contenu propre d’un éditeur | une Evidence primaire vérifiable peut suffire |
| GENERALIZED_CLAIM | proposition sur une population, récurrence, phénomène ou problème au-delà d’un seul détenteur | une observation isolée ne généralise pas |
| SPECIALIZED_CLAIM | claim négatif, causal, quantitatif ou temporel dont le scope impose des obligations supplémentaires | la Policy générique ne peut pas inventer exhaustivité, causalité, précision métrique ou actualité |

MULTI_SOURCE_FACT est absorbé par GENERALIZED_CLAIM. TEMPORAL_CLAIM et
QUANTITATIVE_CLAIM restent GENERALIZED_CLAIM si leur contrainte de date ou de
mesure est explicitement satisfaite ; sinon ils deviennent SPECIALIZED_CLAIM.
CAUSAL_CLAIM et NEGATIVE_CLAIM sont SPECIALIZED_CLAIM dès l’origine.

## 6. Policy de soutien

### 6.1 Conditions communes pour UNKNOWN → SUPPORTED

Toutes les conditions suivantes sont obligatoires :

    A. au moins une Evidence SUPPORTS est ADMITTED et éligible ;
    B. le Claim est atomique et son scope est compatible avec les Evidences ;
    C. chaque Evidence utilisée possède extrait verbatim, contexte et provenance ;
    D. aucune contradiction éligible non résolue ne concerne le même scope ;
    E. les contraintes de temps et de qualité propres à la Policy sont satisfaites.

Ensuite la règle dépend du type :

| Type | Condition de suffisance pour SUPPORTED | UNKNOWN obligatoire |
|---|---|---|
| PRIMARY_FACT | une Evidence directe, actuelle lorsque le Claim est actuel, provenant d’un détenteur primaire authentifié et couvrant exactement le fait borné | source secondaire seule, primaire non authentifié, scope plus large que son fait |
| GENERALIZED_CLAIM | la Policy du Claim établit des contributions SUPPORTS issues d’unités de dépendance distinctes, toutes INDEPENDENT_CONFIRMED, et aucune contradiction non résolue | unité unique, DEPENDENT seulement, INDEPENDENCE_UNKNOWN, scope ou temps ambigu |
| SPECIALIZED_CLAIM | Policy spécialisée explicitement définie avant la Decision | toute absence de Policy spécialisée, même avec Evidences pertinentes |

La Policy ne fixe pas un nombre universel d’unités indépendantes. Pour un
GENERALIZED_CLAIM, une Policy doit déclarer avant application le type de
diversité attendu et les conditions de suffisance. Sans cette Policy, le
résultat est UNKNOWN, pas une approximation numérique.

### 6.2 Source primaire unique

Une seule Evidence peut soutenir seulement un PRIMARY_FACT borné. Cette
exception est légitime car le Claim porte sur un fait que cette source est en
position de déclarer directement, non sur une généralisation, une causalité ou
un état du monde entier. Une publication officielle peut établir « ce
fournisseur affiche ce prix à la date T », jamais « le marché accepte ce prix »
ni « aucun concurrent ne fait autrement ».

## 7. Policy de réfutation

UNKNOWN → REFUTED exige les mêmes contrôles d’admission, de scope, provenance,
temps et contradiction que SUPPORTED, avec stance REFUTES.

La symétrie porte sur la rigueur de la trace, non nécessairement sur la nature
des preuves :

| Type | Condition de suffisance pour REFUTED | Limite |
|---|---|---|
| PRIMARY_FACT | Evidence primaire authentifiée établissant que le fait borné est faux, corrigé ou n’a jamais eu lieu dans le scope | ne réfute pas un scope plus large |
| GENERALIZED_CLAIM | Policy déclarant des Evidences réfutantes indépendantes, ou une Evidence démontrant directement que la généralisation viole son propre périmètre | ne transforme pas un contre-exemple local en négation universelle |
| SPECIALIZED_CLAIM | Policy spécialisée explicitement définie | absence de recherche reste UNKNOWN |

Une Evidence qui contredit un Claim SUPPORTED ne le REFUTE pas automatiquement.
Par défaut elle provoque UNKNOWN + CONTRADICTION_UNRESOLVED, sauf si une règle
objective de scope, date, correction documentaire ou version explique pourquoi
les deux Evidences ne se contredisent pas réellement.

## 8. Contradictions

SUPPORTS + REFUTES devient UNKNOWN + CONTRADICTION_UNRESOLVED quand les deux
Evidences sont admises, éligibles et concernent le même scope.

Une contradiction peut être résolue seulement par un fait objectivable :

- différence de population ou de période explicitement représentée ;
- scope du Claim trop large, puis scission versionnée ;
- version ou correction documentaire authentifiée ;
- provenance primaire établissant qu’une Evidence est dérivée d’une autre ;
- Evidence devenue hors validité temporelle selon la Policy.

La réputation, le nombre brut de Sources ou le nombre de passages ne sont pas
des critères de résolution.

## 9. Indépendance et contribution

| Statut | Utilisation par Policy |
|---|---|
| DEPENDENT | Evidence reste lisible et peut étayer le contexte ; elle ne crée pas une nouvelle contribution indépendante |
| INDEPENDENT_CONFIRMED | Evidence peut satisfaire une condition de diversité lorsqu’une Policy le demande |
| INDEPENDENCE_UNKNOWN | Evidence peut être ADMITTED, mais bloque toute Decision dont la Policy requiert indépendance confirmée |

Une Policy PRIMARY_FACT peut conclure sur une source primaire unique sans
indépendance inter-source, si elle satisfait les conditions de section 6.2.
Une Policy GENERALIZED_CLAIM ne peut pas compter INDEPENDENCE_UNKNOWN comme
corroboration. Les critères détaillés de confirmation sont hors périmètre et
appartiennent à une future INDEPENDENCE_POLICY.

## 10. Cas de granularité

Observation sans Claim : elle reste Observation. Aucune Evidence et aucune
Decision ne sont produites.

Une Observation liée à deux Claims : deux Evidences distinctes sont créées,
chacune avec stance, scope et motif d’admission propres.

Une Evidence qui couvre deux propositions : elle est rattachée à deux Claims
atomiques distincts ou reste CANDIDATE jusqu’à scission. Une Evidence admise
ne porte jamais simultanément deux stances pour deux propositions masquées.

Une Evidence pertinente mais insuffisante : elle peut être ADMITTED et
diagnostiquée INSUFFICIENT_EVIDENCE. Elle ne devient pas une preuve suffisante
par la seule admission.

## 11. Claims spécialisés

### 11.1 Négatifs

Un Claim négatif, tel que « aucun fournisseur ne propose X », est
SPECIALIZED_CLAIM. Il DOIT délimiter univers, population, sources couvertes et
date de clôture. Sans stratégie démontrant une couverture adéquate de ce
domaine, son état reste UNKNOWN. Ne rien trouver ne le SUPPORTS ni ne le
REFUTES.

### 11.2 Temporels

Un Claim « actuellement » DOIT préciser une fenêtre de validité dans sa
Policy. Une Evidence ancienne peut supporter un Claim historique « à la date
T », mais elle ne supporte pas automatiquement un Claim actuel. Une nouvelle
Observation n’annule pas une vérité historique ; elle produit une nouvelle
Decision pour un scope temporel différent.

### 11.3 Quantitatifs

Un Claim quantitatif doit préciser mesure, unité, population, méthode et date.
Une Evidence peut être PRIMARY_FACT si elle publie directement la mesure ; la
Policy ne convertit pas une mesure locale en généralisation. Une valeur
incomparable, non sourcée ou sans unité garde UNKNOWN.

### 11.4 Causaux

Un Claim causal est SPECIALIZED_CLAIM. Coexistence, corrélation ou témoignage
isolé peuvent devenir Evidences admises de contexte, mais ne satisfont pas une
Policy causale. En l’absence d’une Policy causale explicite et adaptée à la
question, l’état est UNKNOWN + REQUIRES_FUTURE_RESEARCH.

## 12. Recherche non exécutée et UNKNOWN

| Situation | État | Diagnostic |
|---|---|---|
| aucune recherche et aucune Evidence préexistante éligible | UNKNOWN | RESEARCH_NOT_EXECUTED |
| recherche exécutée, aucune Evidence admise | UNKNOWN | INSUFFICIENT_EVIDENCE ou EVIDENCE_NOT_VERIFIABLE |
| Evidence admise mais Policy non satisfaite | UNKNOWN | INSUFFICIENT_EVIDENCE, INDEPENDENCE_UNKNOWN ou diagnostic applicable |
| Claim hors scope, ambigu, temps inconnu ou Policy absente | UNKNOWN | CLAIM_SCOPE_AMBIGUOUS, STALE_EVIDENCE ou REQUIRES_FUTURE_RESEARCH |

Une Observation préexistante peut être utilisée sans nouvelle recherche si elle
est explicitement rattachée au Claim et passe les règles d’admission.

## 13. Falsifiabilité des règles

| Règle | Justification | Limite | Adversarial / falsification |
|---|---|---|---|
| verbatim obligatoire | une Evidence doit être contrôlable | le verbatim peut être trompeur hors contexte | extrait inventé ou tronqué doit être rejeté |
| primaire unique seulement pour fait borné | détenteur direct peut attester son propre fait | primaire peut mentir ou être incomplet | usage pour généralisation doit rester UNKNOWN |
| indépendance positive requise pour généralisation | répétition dépendante n’est pas corroboration | indépendance parfois impossible à prouver | domaines distincts sans attribution doivent bloquer |
| contradiction conserve UNKNOWN | évite l’effacement de conflit | peut ralentir une décision | scope/date documentée peut lever le conflit |
| Policy spécialisée avant claim spécialisé | empêche l’invention de causalité/exhaustivité | augmente le nombre de cas UNKNOWN | causal ou négatif sans Policy ne conclut pas |

Ces règles sont normatives et falsifiables comme choix de conception : un
scénario qui viole l’objectif annoncé oblige à réviser une nouvelle version de
Policy, jamais à ajuster rétroactivement les anciennes Decisions pour améliorer
un benchmark.

## 14. Audit des anciens mécanismes

| Ancien mécanisme | Fonction réelle | Conservé ? | Remplacé par | Justification |
|---|---|---|---|---|
| O_agg | agrégation lexicale de familles | non | aucune métrique de convergence | confond taille et signal |
| ranking | priorité d’interface | hors noyau | application après Decision | ne détermine pas la vérité |
| reputation score | pondération de plateforme | non | journal de décisions humain | attribution causale grossière |
| EPISTEMIC_STRENGTH | score composite | non | conditions logiques de Policy | mélange des phénomènes |
| opportunity score | score business/épistémique | non | Decision par Claim | contourne la trace |
| lexical similarity, Jaccard | filtre de proximité | diagnostic possible | candidate Evidence / mismatch | pas corroboration |
| SequenceMatcher | déduplication approximative | diagnostic possible | relations confirmées | pas indépendance |
| core coverage | cohérence de cluster | hors noyau | diagnostic de scope | dépend de même représentation lexicale |
| source family count | compteur technique | diagnostic | unité de dépendance explicite | famille ≠ indépendance |
| origin | identité publiée | oui comme provenance | relation de dépendance | condition nécessaire seulement |
| domain independence | proxy technique | non | INDEPENDENT_CONFIRMED justifié | domaine différent insuffisant |
| evidence quality gate | seuils et score de sortie | non | admission + Policy | sépare qualité et décision |
| opportunity consolidation | agrégation après pipeline | simplifier | Decision par Claim | évite Claim sans recherche |

## 15. Red-team

| Cas | Input → Policy → état attendu → diagnostics |
|---|---|
| 1 | primaire pertinente pour fait borné → PRIMARY_FACT → SUPPORTED possible → aucun si tous contrôles passent |
| 2 | secondaire pertinente seule → toute Policy → UNKNOWN → INSUFFICIENT_EVIDENCE |
| 3 | contributions indépendantes confirmées → GENERALIZED Policy définie → SUPPORTED possible → aucun si conditions passent |
| 4 | deux URLs même source → Policy → UNKNOWN si seule voix → DEPENDENT |
| 5 | deux domaines relayant même primaire → Policy → UNKNOWN si seule voix → SYNDICATED_FROM |
| 6 | plusieurs pages même publisher → Policy → pas plusieurs voix → SAME_PUBLISHER |
| 7 | indépendance inconnue → GENERALIZED Policy → UNKNOWN → INDEPENDENCE_UNKNOWN |
| 8 | support et réfutation → toute Policy → UNKNOWN → CONTRADICTION_UNRESOLVED |
| 9 | nombreux supports faibles/dépendants → Policy → UNKNOWN → INSUFFICIENT_EVIDENCE |
| 10 | Claim ambigu → Policy → UNKNOWN → CLAIM_SCOPE_AMBIGUOUS |
| 11 | Claim trop large → Policy → UNKNOWN → CLAIM_SCOPE_AMBIGUOUS |
| 12 | Claim sans recherche → Policy → UNKNOWN → RESEARCH_NOT_EXECUTED |
| 13 | Observation sans Claim → aucune Policy → aucune Decision → aucun |
| 14 | Evidence sans Observation → admission → REJECTED → EVIDENCE_NOT_VERIFIABLE |
| 15 | extrait LLM inventé → admission → REJECTED → EVIDENCE_NOT_VERIFIABLE |
| 16 | extrait modifié → révision → nouvelle Evidence ou erreur → motif requis |
| 17 | source inaccessible après récupération → Policy → Evidence encore auditée → aucun retrait |
| 18 | Evidence après SUPPORTED → Policy → nouvelle Decision → historique conservé |
| 19 | réfutation après SUPPORTED → Policy → UNKNOWN par défaut → CONTRADICTION_UNRESOLVED |
| 20 | Claim négatif sans univers exhaustif → SPECIALIZED → UNKNOWN → REQUIRES_FUTURE_RESEARCH |
| 21 | Claim actuel avec Evidence ancienne → temporelle → UNKNOWN → STALE_EVIDENCE |
| 22 | Claim quantitatif sans unité ou méthode → SPECIALIZED → UNKNOWN → CLAIM_SCOPE_AMBIGUOUS |
| 23 | Claim causal sans Policy → SPECIALIZED → UNKNOWN → REQUIRES_FUTURE_RESEARCH |
| 24 | primaire unique pour fait primaire → PRIMARY_FACT → SUPPORTED possible → scope vérifié |

## 16. Test de simplicité

La Policy minimale est :

    admission vérifiable
    AND scope atomique
    AND stance explicite
    AND provenance conservée
    AND relations de dépendance explicites
    AND conditions propres au type de Claim
    AND absence de contradiction non résolue
    → Decision ; sinon UNKNOWN

Aucune règle ne peut être supprimée sans perdre soit la vérifiabilité, soit la
distinction entre répétition et indépendance, soit la capacité de reconnaître
une contradiction. Les scores, ranking, réputation, clustering et compteurs
bruts sont supprimables du noyau.

## 17. Proposition d’implémentation future, sans code

L’implémentation devra d’abord produire un registre append-only d’Observations,
Claims, Evidences et Decisions, puis une fonction d’admission et un évaluateur
de Policy versionnée. Les collecteurs devront seulement écrire des
Observations. Les applications business devront lire les Decisions et ouvrir
des Questions ; elles ne devront pas écrire un état épistémique.

## 18. Points non résolus

- Les critères de INDEPENDENT_CONFIRMED demandent une INDEPENDENCE_POLICY
  propre au domaine.
- Une première Policy pour GENERALIZED_CLAIM doit définir sa diversité requise
  avant exécution, sans calibration sur le GOLD historique.
- Les critères de qualité documentaire minimaux par domaine restent
  UNRESOLVED / REQUIRES FUTURE RESEARCH.
- La Policy causale, négative et quantitative détaillée est volontairement
  hors du premier noyau.

