# Architecture cognitive cible

## 1. Mission

Le système transforme des observations du monde en décisions auditables. Il ne doit ni présenter une source comme une vérité, ni convertir un score en une certitude. Son produit principal est un **état de connaissance traçable** sur un claim : `SUPPORTED`, `UNKNOWN` ou `REFUTED`.

Le business, la veille et les alertes sont des applications de ce noyau. Ils peuvent proposer une action à un humain, mais ne constituent pas le moteur épistémique.

## 2. Principes non négociables

- Une observation est une donnée collectée ; elle n'est pas encore une preuve.
- Un claim est une proposition explicite à évaluer ; toute recherche doit lui être rattachée par une question et un objectif.
- Une evidence cite un passage observable et prend position pour ou contre un claim ; elle ne peut pas être fabriquée par inférence.
- La similarité sert éventuellement à proposer une relation à vérifier. Elle ne prouve ni pertinence, ni corroboration, ni indépendance.
- Une identité technique différente ne démontre jamais une indépendance épistémique. L'indépendance peut être `CONFIRMED`, `DEPENDENT` ou `UNKNOWN`.
- Une absence de preuve ne réfute rien. `UNKNOWN` est une sortie normale.
- Une contradiction est conservée explicitement ; une majorité ne l'efface pas.
- Les règles de stockage, de traçabilité, de déduplication, de comptage et de transition d'état sont déterministes et testables.
- Chaque erreur structurelle connue devient une règle, un test de régression, ou une limite explicitement affichée.

## 3. Objets minimaux

Les sept termes initiaux ne demandent pas sept modules. Le noyau nécessite cinq objets persistants et deux vues calculées.

| Objet | Raison d'exister | Créé par | Garanties / contenu minimal |
|---|---|---|---|
| `Observation` | Conserver ce qui a été vu sans le qualifier comme vrai | collecteur ou import humain | contenu brut ou extrait, URL/identifiant, date de récupération, publisher, origin déclarée si connue, chaîne de collecte complète |
| `Question` | Donner une raison et une borne à la recherche | humain ou application | objectif, claims visés, informations recherchées, statut ouvert/clos |
| `Claim` | Fixer exactement ce qui peut être soutenu, réfuté ou inconnu | humain ; LLM seulement en proposition à valider | proposition atomique, sujet, contexte, état, historique de transitions |
| `Evidence` | Relier un passage observé à un claim avec une position | extracteur déterministe ou LLM, puis validation mécanique | claim, observation, extrait verbatim, contexte, stance `SUPPORTS`/`REFUTES`, relation de dépendance, raisons d'admission ou rejet |
| `Decision` | Distinguer le jugement sur le claim d'une action | moteur déterministe ou humain | état épistémique, règles satisfaites/non satisfaites, contradictions, décision humaine éventuelle, date |

`Relation` et `Error` ne requièrent pas un stockage indépendant au départ :

- une relation est un champ typé et traçable d'une evidence ou d'une paire d'evidences (`DUPLICATE_OF`, `SYNDICATED_FROM`, `SAME_PUBLISHER`, `POTENTIAL_CONTRADICTION`, `UNKNOWN_DEPENDENCY`) ;
- une erreur est un diagnostic typé attaché à une evidence, un claim ou une décision, avec sa cause, son garde-fou et le test qui le couvre ;
- une `Action` est une commande d'application dérivée d'une décision, avec son résultat enregistré comme une nouvelle observation. Elle n'a besoin d'un objet autonome que lorsqu'une application exécute réellement des actions.

Cette réduction évite de créer une taxonomie sans comportement.

### Source : une identité, pas un sixième centre de raisonnement

`Source` est nécessaire comme identité référencée, mais pas comme objet
cognitif autonome au départ. Une `Observation` porte une référence vers une
fiche source immuable ou normalisée : URL canonique, publisher observable,
origin déclarée, identifiant technique et métadonnées de récupération. Une
source peut produire plusieurs observations ; une observation peut produire
plusieurs evidences ; plusieurs evidences de la même source ne deviennent pas
automatiquement plusieurs corroborations.

Cette séparation empêche de confondre le document, son éditeur et l'origine
de l'information. Le collecteur enrichit seulement les métadonnées de source
observables ; il ne peut jamais déclarer une source épistémiquement
indépendante.

### Cycle de vie et immutabilité

- Une `Observation` est append-only. Une correction crée une nouvelle version
  ou un diagnostic, sans réécrire le contenu vu.
- Une `Question` peut être ouverte, affinée ou close ; son objectif et sa
  version restent historisés.
- Un `Claim` peut être scindé si son périmètre est ambigu, mais son texte ne
  change jamais silencieusement après que des evidences lui sont rattachées.
- Une `Evidence` est immutable après admission : un nouvel extrait, une
  nouvelle stance ou une nouvelle relation produit une nouvelle evidence ou
  relation versionnée.
- Une `Decision` est une transition historisée. Une nouvelle evidence peut la
  remplacer par une nouvelle décision, jamais effacer l'ancienne.

## 4. Flux cognitif unique

```text
MONDE
  ↓ perception
Observation (brute, non qualifiée)
  ↓ question explicite
Question → Claim atomique
  ↓ recherche ciblée
Evidence candidate (passage + contexte + source)
  ↓ contrôle épistémique
admission, provenance, dépendance, contradiction, erreurs
  ↓ règle de décision
SUPPORTED / UNKNOWN / REFUTED
  ↓ application
action humaine, alerte, dossier business, nouvelle question
  ↓
nouvelle Observation
```

Le système ne force pas chaque observation à entrer dans une question. Une observation sans question reste disponible pour une exploration ultérieure, mais ne modifie jamais l'état d'un claim.

## 5. États et transition de décision

Une décision concerne un **claim**, jamais une opportunité entière.

| État | Conditions minimales |
|---|---|
| `SUPPORTED` | evidences admises et concordantes provenant d'au moins deux familles dont l'indépendance est confirmée au niveau requis par le claim |
| `REFUTED` | evidences admises et réfutantes satisfaisant la même exigence de qualité et d'indépendance |
| `UNKNOWN` | preuve insuffisante, dépendance inconnue, contradiction non résolue, pertinence ambiguë, ou recherche non exécutée |

Une evidence réfutante sérieuse face à des evidences soutenantes ramène à `UNKNOWN` avec le diagnostic `CONTRADICTION_UNRESOLVED`. Elle ne doit jamais être compensée par une moyenne ou un score. Les exigences précises sont des règles visibles, spécifiques au type de claim et versionnées ; elles ne sont pas calibrées a posteriori sur un jeu de validation.

## 6. Evidence, provenance et dépendance

Une evidence ne contient pas seulement une URL. Elle doit répondre, de façon auditable, à ces questions :

```text
Quel claim ? Quel passage exactement ? Quelle observation ?
Quel publisher ? Quelle origine informationnelle connue ?
Par quelle question, requête et exécution de collecte est-elle arrivée ?
Quelle position adopte-t-elle ? Quelle relation de dépendance est connue ?
Pourquoi est-elle admise, rejetée ou laissée ambiguë ?
```

Les champs de provenance doivent traverser sans perte les étapes `Observation → Evidence → Decision`. La provenance primaire existante (`intent_id`, `query_id`, requête, run, date, plateforme) est utile et doit être conservée ; elle ne définit pas l'indépendance.

La dépendance est évaluée séparément :

| État de dépendance | Signification |
|---|---|
| `DEPENDENT` | même publisher/origin, copie confirmée, syndication confirmée ou source primaire commune connue |
| `INDEPENDENT_CONFIRMED` | indépendance établie avec une justification observable adaptée au claim |
| `INDEPENDENCE_UNKNOWN` | URLs, domaines ou origins différents sans preuve suffisante d'indépendance |

Par défaut, une différence de domaine, URL, plateforme ou `origin` ne vaut que `INDEPENDENCE_UNKNOWN`. Le système peut compter les familles techniques, mais doit les présenter comme telles et ne pas les renommer « preuves indépendantes » sans justification supplémentaire.

## 7. Pertinence, duplication et contradiction

Ces trois questions restent séparées :

- **Pertinence** : le passage répond-il au claim dans son contexte ? Une comparaison asymétrique peut être un filtre local, mais jamais une preuve.
- **Duplication / syndication** : deux observations semblent-elles dépendre de la même information ? Une règle déterministe peut confirmer un même URL, publisher, contenu identique ou lien de syndication explicite. Les cas ambigus restent ambigus.
- **Contradiction** : deux evidences prennent-elles des positions incompatibles pour le même claim et le même contexte ? Elle est une relation explicite, pas un score négatif.

Le Jaccard, la similarité textuelle et les représentations sémantiques sont des outils possibles de **proposition de relation**. Aucun ne décide seul de l'admission, de l'indépendance ou du statut du claim. `O_agg` n'appartient pas à cette architecture : son opérationnalisation confondait structurellement taille de famille et signal et ne doit pas être corrigée par un nouveau seuil.

## 8. Error Engine minimal

L'Error Engine est une fonction transversale, pas un agent supplémentaire. Chaque décision produit des diagnostics typés et chaque diagnostic important est relié à une règle et un test.

| Diagnostic | Cause surveillée | Garde-fou |
|---|---|---|
| `INSUFFICIENT_EVIDENCE` | une seule evidence ou passages faibles | état `UNKNOWN` |
| `INDEPENDENCE_UNKNOWN` | identité technique sans dépendance établie | ne pas compter comme corroboration confirmée |
| `DUPLICATE_OR_SYNDICATION` | même contenu, publisher ou origine connue | une seule famille pour le claim |
| `POTENTIAL_LEXICAL_FALSE_POSITIVE` | simple recouvrement lexical, polysémie, longueur asymétrique | revue sémantique/contextuelle ou `UNKNOWN` |
| `CONTRADICTION_UNRESOLVED` | supports et réfutations admissibles | état `UNKNOWN`, aucune agrégation majoritaire |
| `EXTRACTION_NOT_VERIFIABLE` | extrait absent ou non verbatim | evidence rejetée |
| `CLAIM_SCOPE_AMBIGUOUS` | claim trop large ou contextes incompatibles | scinder ou suspendre le claim |

Un diagnostic n'est pas une note historique : il devient un scénario de test de régression. Les expériences historiques restent dans `benchmark/` comme preuves de la raison d'être de ces garde-fous.

## 9. Frontière LLM / déterministe

| LLM ou modèle sémantique | Code déterministe |
|---|---|
| proposer un claim atomique à partir d'observations | identifiants, stockage, journal d'audit |
| extraire candidats passages, contexte, stance et relations potentielles | vérifier que l'extrait est verbatim et rattacher l'observation |
| signaler une pertinence ou contradiction potentielle | dédupliquer les identités techniques connues, conserver la provenance |
| reformuler pour l'humain, avec lien vers les evidences | appliquer les règles de transition `SUPPORTED`/`UNKNOWN`/`REFUTED` |
| classifier une relation incertaine avec sortie explicite `UNKNOWN` | compter uniquement les relations confirmées, produire diagnostics et tests |

Un résultat de modèle est toujours une proposition étiquetée comme telle. Il ne peut pas modifier un état sans passage vérifiable, provenance disponible et contrôle déterministe des conditions applicables.

## 10. Architecture cible

```text
                 ┌──────────────────────────────┐
                 │  Perception                  │
                 │  collecteurs / imports       │
                 │  → Observations              │
                 └──────────────┬───────────────┘
                                │
                 ┌──────────────▼───────────────┐
                 │  Noyau cognitif              │
                 │  Questions · Claims          │
                 │  Evidence · Relations        │
                 └──────────────┬───────────────┘
                                │
                 ┌──────────────▼───────────────┐
                 │  Contrôle épistémique         │
                 │  provenance · dépendance      │
                 │  contradictions · diagnostics │
                 └──────────────┬───────────────┘
                                │
                 ┌──────────────▼───────────────┐
                 │  Décision                     │
                 │  SUPPORTED / UNKNOWN /        │
                 │  REFUTED + raisons            │
                 └──────────────┬───────────────┘
                                │
                 ┌──────────────▼───────────────┐
                 │  Applications                 │
                 │  recherche · business · alerte│
                 │  action humaine               │
                 └──────────────┴───────────────┘
```

Il n'y a ni agent de ranking au cœur, ni score global, ni métrique de convergence universelle. Les applications lisent les décisions et ne recalculent jamais l'état épistémique.

## 11. Le business comme application

L'application business peut créer une question telle que « ce problème est-il observé chez plusieurs organisations ? », puis plusieurs claims mesurables. Elle peut afficher les claims `SUPPORTED`, `UNKNOWN` et `REFUTED`, leurs preuves et limites exactes, et une recommandation de prochaine action humaine.

Elle ne peut pas déduire qu'un marché est attractif à partir d'un score de mots-clés, de répétitions de sources ou d'une confiance abstraite. Le ranking est au mieux une vue d'interface sur des décisions et priorités humaines ; il ne produit aucune connaissance.

## 12. Recherche adaptative : la boucle qui manque aujourd'hui

La recherche est déclenchée par l'état d'un claim, non par un passage fixe du
pipeline. Après toute décision `UNKNOWN`, le contrôleur doit pouvoir produire
une ou plusieurs Questions ouvertes, chacune reliée à la raison de l'état :

| Diagnostic | Question de recherche déclenchable |
|---|---|
| `INSUFFICIENT_EVIDENCE` | quelle observation supplémentaire pourrait confirmer ou réfuter le claim ? |
| `INDEPENDENCE_UNKNOWN` | quelle provenance primaire, attribution ou relation de syndication permettrait de qualifier la dépendance ? |
| `CONTRADICTION_UNRESOLVED` | quel contexte, périmètre ou fait discriminant expliquerait la divergence ? |
| `CLAIM_SCOPE_AMBIGUOUS` | faut-il scinder le claim en sous-claims mesurables ? |
| evidence périmée | quelle observation récente est nécessaire pour maintenir la décision ? |

Le moteur de recherche reçoit alors une Question, le Claim, son contexte et
les critères d'admission attendus. Il retourne seulement de nouvelles
Observations et Evidences candidates. Le contrôleur réévalue ensuite le même
claim à partir de l'historique complet. C'est le raccord manquant entre
`research_engine`, `evidence_update` et le pipeline actuel.

## 13. Mapping avec le dépôt actuel

| Composant actuel | Décision cible | Justification |
|---|---|---|
| `agents/collectors/*` et `collectors/base.py` | KEEP | capteurs et normalisation ; conserver la provenance primaire |
| `run_collectors.py` | REWRITE | devenir un producteur d'Observations, sans inférer une opportunity |
| `agents/research_engine.py` | MERGE | conserver extraction verbatim, recherche liée à une Question et production d'Evidence candidates |
| `agents/evidence_update.py` | KEEP puis REWRITE | base solide pour transitions, contradiction et `UNKNOWN` ; remplacer l'équivalence domaine = indépendance |
| `agents/opportunity_consolidation.py` | MERGE | sa fonction devient la décision unique par Claim ; supprimer l'agrégation opportunité sans recherche |
| `agents/evidence_engine.py` | REWRITE | remplacer l'evidence par proximité de corpus par Evidence rattachée à un Claim ; garder seulement les utilitaires justifiés |
| `agents/problem_clustering.py` | DEPRECATE | le regroupement lexical ne doit pas créer le sujet de preuve ; une application peut proposer des groupes, hors noyau |
| `agents/opportunity_engine.py` | MOVE | filtre de découverte éventuel de l'application business, jamais moteur cognitif |
| `agents/opportunity_validation.py` | MERGE | ses invariants de cohérence deviennent des diagnostics de scope de Claim, sans second moteur lexical |
| `agents/evidence_quality_gate.py` | DEPRECATE | remplacer le score composite par des règles explicites appliquées par Claim |
| `agents/business_analysis.py` | MOVE | vue business consommatrice de décisions et d'evidences traçables |
| `agents/experiment_validation.py` | MERGE | son plan devient les Questions ouvertes d'un Claim ou d'une application |
| `agents/business_qualification.py` | DEPRECATE | les scores de valeur ne doivent pas décider du statut cognitif ; réintroduire seulement une vue humaine si nécessaire |
| `agents/ranking_engine.py` | DEPRECATE | priorité d'interface, non noyau ; ne pas reconstruire avant un besoin d'application démontré |
| `agents/source_reputation.py` | DEPRECATE | attribution causale par plateforme trop grossière pour pondérer une evidence ; conserver l'historique humain, pas un poids automatique |
| API et dashboard | REWRITE | exposer Questions, Claims, Evidences, relations, diagnostics et décisions plutôt qu'un score d'opportunité |
| `benchmark/` | MOVE conceptuellement, KEEP physiquement | archive de recherche et source de tests, jamais dépendance runtime |
| `memory/*.json` de sorties opportunités | DEPRECATE | migrer progressivement vers un journal d'Observations, Claims, Evidences et Decisions |

## 14. Si tout le code disparaissait

Nous reconstruirions seulement ces mécanismes, dans cet ordre :

1. un registre immuable d'Observations avec provenance complète ;
2. des Questions et Claims atomiques explicitement reliés ;
3. des Evidences verbatim qui prennent position sur un Claim ;
4. un contrôleur déterministe des relations de dépendance, contradictions, admission et transitions d'état ;
5. un journal de Décisions et d'Actions, dont les résultats redeviennent des Observations ;
6. une application business séparée qui lit ce noyau sans le contourner.

Ce sont les mécanismes indispensables. Les collecteurs spécialisés, LLM, clustering, scores, dashboards et ranking ne viennent qu'après, comme adaptateurs ou interfaces dont l'utilité est démontrée.

## 15. Risques résiduels assumés

- L'indépendance épistémique est souvent impossible à établir automatiquement. Le système doit préférer `INDEPENDENCE_UNKNOWN` à une certitude fictive.
- L'interprétation sémantique d'un passage peut rester ambiguë ; une sortie de modèle ne doit jamais masquer cette ambiguïté.
- Les seuils de décision sont des politiques explicites, pas des vérités universelles. Ils doivent être versionnés et testés sur des cas adversariaux.
- Un système ne peut pas apprendre automatiquement d'une erreur sans créer un nouveau risque de surapprentissage ; son apprentissage initial doit être la conservation des diagnostics et des tests, non un ajustement opaque de poids.

## 16. Critère de réussite

Une personne extérieure doit pouvoir suivre, pour toute décision :

```text
observation → question → claim → extrait de preuve → provenance
→ relation de dépendance / contradiction → règle appliquée → état
→ action et nouvelle observation éventuelle
```

Si l'une de ces transitions n'est pas montrable, le système doit répondre `UNKNOWN` plutôt que produire une conclusion ou un score convaincant.
