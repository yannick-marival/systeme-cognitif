# PHASE 41A — SPÉCIFICATION DES INVARIANTS DE CONVERGENCE INTER-SOURCE

**Phase méthodologique uniquement.** Aucune formule n'est adoptée ici, aucune
expérience H3 n'est autorisée, aucun résultat GOLD de la Phase 40 n'a servi à
choisir ou ajuster quoi que ce soit dans ce document. Chaque invariant est
dérivé des propriétés mathématiques établies dans l'audit de clôture de la
Phase 40, ou des définitions gelées des Phases 32-39 — jamais d'un chiffre
GOLD.

## 1. Objet

Traduire les enseignements des Phases 35-40 en un cahier des charges
mathématique, falsifiable, qu'une future métrique de convergence
inter-source devra satisfaire **avant** d'être proposée, codée ou testée.
Ce document ne propose aucune formule candidate finale. Il spécifie ce
qu'une formule doit prouver, pas ce qu'elle doit être.

## 2. Contexte Phase 35-40 — reconstruit par lecture des artefacts versionnés

```
Phase 32 : O(A,B) = |A∩B| / min(|A|,|B|)         θ_O = 0.2528735632 (mesuré)
Phase 35 : O_agg(pivot,G) = |W(pivot)∩⋃W(partenaires)| / |W(pivot)|
           θ_O_agg = θ_O (dérivé, zéro degré de liberté : O_agg se réduit
           exactement à O pour un seul partenaire)
Phase 35 : premier groupe de sanité -> 100% de faux positifs, cause
           identifiée : ⋃W(partenaires) croît avec la taille
Phase 39 : benchmark construit par provenance primaire (intent_id), filtre
           pairwise appliqué à TOUTES les paires de chaque famille (0/27
           violation, vérifié indépendamment) -- mais PAS appliqué aux
           contrôles (8/27 déjà pairwise-détectables au départ, mesuré)
Phase 40 : mécanisme "chaque document testé comme pivot, sélection si au
           moins un pivot franchit θ_O_agg" -- généralisation propre à la
           Phase 40, jamais validée comme principe général
Audit clôture Phase 40 : preuve FORMELLE (pas seulement empirique) que
           O_agg(pivot,G) est non-décroissante quand G grandit, pour tout
           corpus ; stratification par taille : discrimination réelle et
           forte à n=3 (83.3% vs 0%), nulle à n≥4 (saturation ~100% des
           deux côtés) ; 8/8 contrôles déjà pairwise-détectables
           mécaniquement sélectionnés (preuve formelle également)
```

### ÉTAT DES CONTRAINTES HÉRITÉES

**A. Contraintes scientifiques** (ce que H3 affirme, indépendamment de
toute formule) : une convergence inter-source peut exister sans qu'aucune
paire individuelle ne soit détectable ; la population de test légitime pour
H3 est celle où le baseline pairwise échoue pour chaque membre ; une famille
H3 valide nécessite ≥2 sources indépendantes.

**B. Contraintes mathématiques** (gelées, non renégociables dans ce
document) : `O(A,B) = |A∩B|/min(|A|,|B|)`, `θ_O = 0.2528735632` (valeur
mesurée en Phase 32, sur un corpus disjoint de tout ce qui est discuté ici).
Ces deux éléments ne sont pas remis en cause par ce document -- une future
métrique d'agrégation n'a pas à hériter `θ_O_agg = θ_O`, mais elle hérite du
fait que `O` reste la mesure pairwise de référence pour évaluer le §7
Invariant IV.

**C. Contraintes expérimentales** (spécifiques à la construction de la
Phase 39-40, pas des vérités générales) : la méthode de construction des
familles (intent-first, puis couverture non-détectable) ; l'absence de
garantie pairwise-propre sur les contrôles ; la règle "max sur tous les
pivots" de sélection, qui est un choix d'exécution de la Phase 40, pas une
règle pré-enregistrée en Phase 35.

**D. Observations post-hoc** (mesurées après le gel, à traiter comme
diagnostic, jamais comme règle) : la polysémie inter-domaine sur 6 familles ;
la fragilité de `H3F-11` (pivot à 8 mots) ; la saturation à `n≥4`.

**E. Éléments qui ne doivent PAS devenir des règles** :
- le seuil de taille `n=3` discriminant / `n≥4` saturé est une propriété de
  **ce corpus**, pas une constante universelle à figer dans une future
  métrique ou un futur protocole ;
- la liste des termes polysémiques identifiés (`contract`, `onboarding`,
  `return`, `version control`) ne doit jamais devenir une liste noire
  codée en dur -- c'est un symptôme observé, pas une taxonomie ;
- la valeur numérique `θ_O = 0.2528735632` ne doit pas être supposée
  transférable telle quelle à une métrique de structure mathématique
  différente ;
- la règle "tester chaque document comme pivot, prendre le maximum" était
  une généralisation d'exécution propre à la Phase 40 (le protocole de la
  Phase 35 désignait un pivot unique, pré-identifié à la collecte) -- elle
  n'a jamais été validée comme principe général et ne doit pas être
  reconduite par défaut.

## 3. Problème structurel de O_agg

Repris depuis l'audit de clôture, avec la preuve formelle complète :

```
Pour un pivot p fixé et un groupe G, P = G\{p} :
  O_agg(p,G) = |W(p) ∩ ⋃_{q∈P} W(q)| / |W(p)|

Ajout d'un document q' :  P' = P ∪ {q'}
  ⋃_{P'} W(q) = ⋃_P W(q) ∪ W(q')  ⊇  ⋃_P W(q)

A ⊆ B  ⟹  |W(p)∩A| ≤ |W(p)∩B|

Donc :  O_agg(p, G∪{q'}) ≥ O_agg(p, G)   -- pour TOUT p, TOUT corpus.
```

Cette monotonicité n'est ni un bug d'implémentation ni un artefact du corpus
Phase 39 : elle est **inscrite dans la définition même** de `O_agg`, parce
que la formule ne fait aucune distinction entre un mot apporté par un
partenaire qui corrobore réellement le pivot et un mot apporté par un
partenaire qui ne fait qu'agrandir l'union sans lien pertinent. Toute
future métrique doit rompre cette équivalence implicite -- c'est l'objet
des invariants ci-dessous.

## 4. Invariants

### Invariant I — Indépendance de la taille

**Propriété requise, formulée rigoureusement** : soit `G` un groupe et `q`
un document candidat à l'ajout. Une métrique `M` est *robuste à la taille*
si, pour tout `q` qui n'apporte **aucune information pertinente nouvelle**
au regard du pivot, `M(G∪{q}) ≈ M(G)` (à une tolérance `ε` près), et non
simplement `M(G∪{q}) ≥ M(G)`.

Cinq transformations `G → G∪{q}` et le comportement attendu d'une métrique
valide :

| `q` est... | comportement attendu |
|---|---|
| 1. totalement non pertinent | `M` inchangée |
| 2. lexicalement redondant (répète des mots déjà présents dans `G`) | `M` inchangée (le contenu marginal est nul) |
| 3. partiellement redondant | augmentation bornée, proportionnelle au contenu réellement nouveau et pertinent |
| 4. sémantiquement non pertinent mais partageant du vocabulaire | `M` inchangée -- cas le plus dur, directement lié à l'Invariant VI |
| 5. réellement corroborant | augmentation, si possible proportionnelle à la force et à l'indépendance de la corroboration |

Il ne faut **pas** supposer que « ajouter une source doit toujours augmenter
le score » (cas 1, 2, 4) ni l'inverse absolu (cas 5). L'invariant porte sur
la **capacité à distinguer** ces cinq situations, pas sur une direction
unique imposée à toute addition de document.

### Invariant II — Absence de récompense lexicale brute

Une métrique valide ne doit **pas** pouvoir être augmentée artificiellement
par : synonymes, répétitions, vocabulaire générique, termes fréquents,
documents longs, ou une simple augmentation mécanique du nombre de
partenaires (sans lien avec leur pertinence).

Distinction formelle requise entre :
```
"plus de mots communs"                  (mesure de taille de l'union)
"plusieurs sources indépendantes convergent sur une même information"
                                         (mesure de structure du signal)
```
`O_agg` ne mesure que la première. Une métrique valide doit incorporer un
mécanisme qui pénalise ou neutralise la contribution de mots **génériques**
(déjà filtrés partiellement par `content_words()` via les stopwords, mais
`content_words()` ne distingue pas un mot rare-et-spécifique d'un mot
peu-fréquent-mais-non-générique -- il n'y a aucune pondération par
spécificité dans le pipeline actuel).

### Invariant III — Dimension inter-source

Cinq cas à distinguer mathématiquement :

| Cas | Description | Contribution inter-source réelle |
|---|---|---|
| A | pivot + 1 source partenaire | c'est le cas de base `O`, pas encore de l'agrégation |
| B | pivot + plusieurs sources répétant **toutes** le même signal | **faible** -- une seule information, répétée, pas plusieurs |
| C | plusieurs sources indépendantes apportant chacune une partie du signal | **forte** -- c'est le cas que H3 cherche à détecter |
| D | une seule source extrêmement redondante | **nulle à faible** -- une voix, pas plusieurs (déjà le principe du champ `origin` en production, voir ci-dessous) |
| E | plusieurs sources faibles mais concordantes | **modérée à forte**, si la concordance est réelle et non générique |

**Fondation déjà existante en production, à réutiliser explicitement** :
`agents/collectors/base.py` documente déjà ce principe pour l'indépendance
des preuves (« five issues from the same repo... are one voice repeating
itself, not five independent corroborations », brief §9) via le champ
`origin`. Vérifié sur les données de la Phase 39 : `origin` est peuplé à
**100% (246/246 documents)**. `O_agg`, tel que défini, **ignore
entièrement ce champ** -- son calcul ne fait aucune différence entre deux
documents de plateformes différentes et deux documents de la même
plateforme et de la même origine. Une métrique valide doit utiliser
`origin`, pas seulement `platform`, pour évaluer l'indépendance réelle
d'une source (cas D ci-dessus).

**Définition requise (non fournie ici)** : une contribution inter-source
véritable exige que le signal (les mots partagés avec le pivot) soit
distribué sur **au moins deux origines distinctes**, pas seulement au moins
deux documents ou deux plateformes.

### Invariant IV — Symétrie expérimentale

Constat de l'audit : familles pairwise-propres par construction (0/27
violation, vérifié), contrôles non garantis (8/27 déjà détectables). Cette
asymétrie contamine partiellement l'interprétation de toute mesure de
« sanité » (le contrôle peut être sélectionné pour une raison qui n'a rien
à voir avec l'agrégation -- prouvé formellement dans l'audit).

**Condition requise pour un futur protocole (pas une correction
rétroactive de la Phase 40)** :
```
pairwise_clean(famille)  = TRUE  (déjà le cas)
pairwise_clean(contrôle) = TRUE  (À IMPOSER explicitement dans le protocole
                                   de construction, pas seulement mesuré
                                   après coup)
```
Sans cette symétrie, toute mesure de faux positifs d'une future métrique
d'agrégation restera contaminée par le même artefact que celui identifié
en Phase 40 : un contrôle qui contient déjà, par hasard, une paire
détectable au niveau pairwise, sera sélectionné par n'importe quel
mécanisme d'agrégation construit sur un principe de type « maximum sur les
pivots », indépendamment de la qualité de la métrique elle-même (preuve :
`Invariant III`, §7 ci-dessous).

### Invariant V — Robustesse aux petits pivots

`H3F-11` : `n=3`, meilleur pivot à **8 mots**, `O_agg = 2/8 = 0.25`
(fraction exacte), `θ_O_agg = 0.2528735632`, écart `0.0029`.

**Raison mathématique de la fragilité** : pour un pivot de `|W(pivot)| = n`
mots, `O_agg` ne peut prendre que des valeurs de la forme `k/n` (`k` entier,
`0 ≤ k ≤ n`). La granularité de la métrique est donc `1/n`. Pour `n=8`,
cette granularité vaut `0.125` -- **cinq fois** l'écart entre le score
obtenu et le seuil de décision. Un seul mot de différence dans
l'intersection change le score de 12.5 points de pourcentage : la décision
de sélection pour un pivot court est déterminée par la présence ou
l'absence d'**un mot unique**, pas par un signal stable.

**Propriété de robustesse minimale requise** :
```
instabilité(pivot) = 1 / |W(pivot)|
```
Une métrique acceptable doit soit (a) définir un plancher explicite sur
`|W(pivot)|` en-dessous duquel le pivot est exclu du test (dans l'esprit de
`MIN_SHARED_CONTENT_WORDS` déjà présent en production, mais **absent** du
mécanisme `O_agg` actuel -- `O_agg` ne vérifie jamais l'intersection
**absolue**, seulement le ratio), soit (b) accompagner chaque score d'une
mesure d'instabilité explicite, soit (c) exiger un accord entre plusieurs
pivots plutôt qu'un maximum sur un seul, soit (d) toute autre mécanisme
équivalent. **Aucune de ces options n'est choisie ici.**

### Invariant VI — Polysémie

**Séparation stricte requise** entre observation et causalité démontrée.
L'audit de clôture de la Phase 40 a déjà établi cette séparation
correctement : 5/6 familles polysémiques identifiées en Phase 39 ont été
sélectionnées par H3, **au même taux** que les familles FALSE non
polysémiques -- rien dans les données ne permet d'affirmer que la
polysémie, en tant que mécanisme distinct, a causé un effet différent de
l'effet de taille déjà démontré. Ce document ne revient pas sur cette
conclusion et ne la transforme pas en un mécanisme causal supplémentaire.

**Ce qu'une future métrique doit empêcher, formulé comme propriété
testable, pas comme solution** : un terme lexical identique porté par deux
sens indépendants (« contract » interface logicielle vs. contrat
fournisseur) ne doit pas être interprété automatiquement comme une
convergence. Propriété testable (voir `T10` ci-dessous) : le score ne doit
pas dépendre uniquement de la présence du token partagé, mais de la
cohérence de son **contexte co-occurrent** -- sans qu'aucune solution
(bigrammes, fenêtres de contexte, etc.) ne soit adoptée ici.

### Invariant VII — Monotonicité : distinguer les cas

Ne pas conclure « une bonne métrique ne doit jamais être monotone ».

**Monotonicité légitime** : `M(G∪{q}) > M(G)` quand `q` apporte au pivot
une intersection non déjà couverte par les membres existants de `G`, ET
que `q` n'est pas une quasi-copie (même origine, contenu quasi-identique)
d'un membre déjà présent.

**Monotonicité artificielle** : `M(G∪{q}) > M(G)` uniquement parce que
l'union lexicale ou le nombre de documents augmente, sans que `q` apporte
d'information marginale réellement liée au pivot.

`O_agg` satisfait la seconde sans jamais garantir la première distincte de
la seconde : sa preuve de monotonicité (§3) ne fait aucune hypothèse sur la
pertinence du contenu ajouté -- elle est vraie même quand `q` est
totalement hors-sujet, du moment qu'il partage ne serait-ce qu'un seul mot
non encore présent dans l'union. **Une métrique peut donc rester monotone
dans certains cas (Invariant I, cas 5) tout en étant protégée contre la
monotonicité artificielle (Invariant I, cas 1, 2, 4)** -- ces deux
propriétés ne sont pas contradictoires, contrairement à ce qu'une lecture
rapide de l'audit pourrait suggérer.

### Invariant VIII — Décomposition du signal

Une future métrique devrait pouvoir être décomposée en :
```
- contribution du pivot (référence)
- contribution marginale de chaque partenaire à l'intersection
- nombre d'origines DISTINCTES (pas seulement de documents) contribuant
- une mesure de concentration (p. ex. part du signal total portée par le
  partenaire le plus contributeur)
- couverture du contenu pertinent du pivot (quelle fraction de W(pivot)
  est effectivement corroborée, et par combien de sources distinctes)
```
Objectif : empêcher qu'un seul partenaire très redondant ou très long
puisse, à lui seul, simuler une convergence multi-source. `O_agg` ne permet
aucune décomposition de ce type -- l'union est un ensemble, elle ne garde
aucune trace de quel document a apporté quel mot.

**Point laissé délibérément ouvert** : décomposer les résultats **déjà
gelés** de la Phase 40 (`phase40_raw_h3_output.json`) selon cette grille
révélerait si les faux positifs mesurés étaient dominés par un seul
partenaire (cas proche de l'Invariant III-D) ou par une dispersion générique
(cas proche de l'Invariant III-B). C'est une analyse purement descriptive
d'un artefact déjà figé, qui n'utiliserait aucun GOLD pour choisir une
formule -- mais elle sort du périmètre strict de cette phase méthodologique
(§16 de la mission l'exclut implicitement en interdisant tout nouveau
calcul de performance H3) et n'est donc **pas effectuée ici**. Signalée au
§9 comme piste distincte d'une Phase 41 expérimentale.

## 5. Tests mathématiques génériques (scénarios abstraits, aucune donnée réelle)

Pour chaque scénario, comportement attendu d'une métrique valide, et
comportement effectif de `O_agg` établi par raisonnement symbolique (pas
par exécution sur corpus réel).

| # | Scénario | Comportement attendu | Comportement de `O_agg` |
|---|---|---|---|
| T1 | aucune intersection entre pivot et tout partenaire | score = 0 (plancher) | **satisfait** : `O_agg = 0/n = 0` |
| T2 | intersection pairwise unique (un seul partenaire partage des mots, les autres ne partagent rien) | score = valeur pairwise exacte, inchangée par les partenaires vides | **satisfait** : les partenaires à intersection nulle n'ajoutent rien à l'union pertinente pour le pivot |
| T3 | un même mot générique répété dans toutes les sources, seul mot partagé | score faible, indépendamment de la longueur du pivot (spécificité requise) | **échoue en général** : `O_agg` ne pondère pas par spécificité ; l'ampleur de l'échec dépend de `|W(pivot)|` (Invariant V) |
| T4 | chaque source apporte une information disjointe et pertinente | score croît avec le nombre de contributions indépendantes | **directionnellement correct**, mais indiscernable de T5/T6 par la seule formule |
| T5 | ajout d'une source hors-sujet mais partageant du vocabulaire générique non encore présent dans l'union | score inchangé | **échoue** : c'est le mécanisme exact des faux positifs mesurés en Phase 40 |
| T6 | duplication quasi-exacte d'un partenaire déjà présent | score inchangé, contribution reconnue comme non indépendante | **neutre par accident** (un doublon EXACT n'ajoute rien à un ensemble), mais **vulnérable** à toute quasi-duplication non strictement identique (reformulation minime) |
| T7 | ajout de synonymes exprimant la même idée sans recouvrement lexical | score devrait refléter la convergence sémantique | **hors de portée par construction** : `content_words()` est purement lexical, sans embeddings (contrainte architecturale du projet, pas un défaut réparable dans cette famille de métriques) |
| T8 | pivot très court | score stable, ou instabilité signalée | **échoue** : granularité `1/n` élevée (Invariant V) |
| T9 | pivot long | risque inverse : chevauchement générique accumulé par pur effet de volume | **partiellement vulnérable** : un pivot long a plus de « surface » pour un recouvrement fortuit, sans mécanisme de normalisation par attente sous hasard |
| T10 | polysémie construite : même token, contextes co-occurrents clairement distincts | score non inflaté par le seul token partagé | **échoue par construction** : aucune modélisation de contexte dans `O_agg` |
| T11 | un seul partenaire porte 100% du signal, les autres n'apportent rien de plus | score/decomposition doit révéler une concentration totale sur une seule source | **invisible** : l'union efface l'attribution, `O_agg` ne peut pas détecter ce cas |
| T12 | plusieurs sources indépendantes (origines distinctes) portent chacune une part du signal | score élevé, décomposition à faible concentration | **positif attendu** -- ce cas doit rester détectable par toute métrique corrigée ; le risque de sur-corriger (T5-T11) au point de perdre T12 est le risque principal à surveiller (§8) |

## 6. Familles de métriques candidates — étudiées, aucune retenue

| Famille | Propriétés satisfaites | Propriétés violées / risques | Dépendance longueur | Dépendance nb. sources | Sépare pairwise vs agrégation |
|---|---|---|---|---|---|
| **Couverture par source** (dénominateur = `W(pivot)`, fixe ; seuil de couverture par source indépendamment évalué -- inspiré de `research_engine._problem_coverage`, déjà en production, Option D Phase 16) | dénominateur constant, donc résistant à la dilution par un partenaire non pertinent SI le seuil par source est appliqué séparément | nécessite un seuil de couverture par source à calibrer -- risque de circularité si calibré sur GOLD | faible pour le dénominateur, dépend du seuil pour le numérateur | à concevoir (compter les sources franchissant le seuil) | possible en théorie, non démontré |
| **Moyenne des contributions inter-source** (`moyenne_i O(pivot,partenaire_i)`) | ne grandit pas simplement en ajoutant des partenaires vides à l'union (dilués dans la moyenne) | risque inverse : un vrai signal peut être **noyé** si on moyenne avec des partenaires non pertinents non filtrés au préalable | proportionnelle au nombre de partenaires inclus | oui, mais par dilution, pas par renforcement | non résolu sans filtrage préalable |
| **Agrégation pondérée par spécificité** (poids inverse-fréquence sur les mots, calculé sur le corpus collecté, PAS un embedding) | traite directement T3/T9 (mots génériques) | introduit un nouveau paramètre (poids), risque de calibration circulaire si ajusté sur GOLD | réduit la dépendance brute à la longueur | neutre en soi | ne règle pas T11/T7/T10 seul |
| **Jaccard/Dice multi-ensembles** (intersection de TOUS les ensembles / union) | garantit une exigence stricte de mots réellement communs à toutes les sources | probablement trop strict pour un corpus en langage naturel (intersection universelle rare) ; ne distingue pas non plus concentration/dispersion | dépend de la longueur du membre le plus court | oui, exigence croît avec le nombre de sources | oui, plus stricte que O_agg par construction |
| **Consensus par mot / vote multi-source** (compter, pour chaque mot du pivot, combien d'origines distinctes le corroborent, exiger un quorum) | encode directement l'Invariant III et VIII comme partie de la formule, pas comme ajout après coup | nécessite de fixer un quorum ; sensibilité aux mots génériques si non combiné à une pondération | à déterminer | oui, par construction (le mécanisme central) | oui potentiellement, à condition d'exclure les paires déjà détectées pairwise |
| **Agrégation par consensus de pivots** (exiger accord de plusieurs pivots, pas un maximum unique) | traite directement l'Invariant V (fragilité du pivot unique) | perd potentiellement du rappel sur les petites familles authentiques (T12 à `n` faible) | réduit la sensibilité à un pivot instable | neutre | ne règle pas seule les Invariants II/III |
| **Normalisation explicite par la taille du groupe** (diviser ou pénaliser en fonction de `|G|` ou `|⋃W(partenaires)|`) | attaque directement la preuve de monotonicité du §3 | ad hoc sans modèle null de référence -- risque de sur-corriger et d'échouer T12 | dépend directement du choix de normalisation | dépend du choix | ne règle pas seule III/VI |
| **Mesures sémantiques (embeddings)** | traiterait potentiellement T7/T10 | **hors périmètre architectural du projet** (brief : « NO LLM, no embeddings, no ML ») -- mentionnée pour exhaustivité, non poursuivie | n/a | n/a | n/a |

Aucune de ces familles n'est choisie. Chacune résout une partie des
invariants et en laisse d'autres ouverts -- une future métrique combinera
vraisemblablement plusieurs principes, mais ce choix appartient à une phase
ultérieure, avec pré-enregistrement explicite avant tout test.

## 7. Critères d'acceptation d'une future métrique

**Ambiguïté signalée avant de continuer** : le prompt qui ouvre cette phase
demande des critères nommés `M1` à `M10`. Ces labels entrent en collision
directe avec les métriques empiriques déjà nommées `M1`-`M6` dans le
rapport de la Phase 40 (`M1_FAMILY_RECALL`, etc.), qui mesurent des
résultats sur données réelles et non des propriétés de conformité d'une
formule. Pour éviter toute confusion entre un critère de conception
(cette section) et un résultat expérimental (Phase 40), les critères sont
nommés `A1`-`A10` ci-dessous, avec le label demandé par le prompt entre
parenthèses.

```
A1  (M1 -- size robustness)         cf. Invariant I, T5/T6 : le score ne doit
                                     pas augmenter par le seul ajout d'un
                                     partenaire non-informatif
A2  (M2 -- lexical duplication resistance)  cf. T6 : un quasi-doublon ne
                                     compte pas comme corroboration
                                     indépendante
A3  (M3 -- source-count robustness) cf. T5 : augmenter le NOMBRE de
                                     partenaires sans augmenter le contenu
                                     pertinent distinct ne doit pas
                                     augmenter le score
A4  (M4 -- inter-source dependence) cf. Invariant III, VIII, T11/T12 : le
                                     score doit être sensible à LA
                                     DISTRIBUTION du signal entre sources,
                                     pas seulement à sa taille totale
A5  (M5 -- pairwise separation)     cf. Invariant IV, preuve du §3 appliquée
                                     à un groupe déjà pairwise-détectable :
                                     le mécanisme (formule + protocole) doit
                                     distinguer un effet d'agrégation réel
                                     d'une paire déjà détectable seule
A6  (M6 -- short-pivot robustness)  cf. Invariant V, T8 : plancher explicite
                                     sur |W(pivot)| ou mesure d'instabilité
                                     rapportée
A7  (M7 -- polysemy robustness)     cf. Invariant VI, T10 : testé
                                     explicitement sur un scénario
                                     synthétique de collision homonymique,
                                     performance documentée même si
                                     imparfaite
A8  (M8 -- source independence)     cf. Invariant III, utilise `origin` (déjà
                                     peuplé à 100% dans les données
                                     collectées), pas seulement `platform`
A9  (M9 -- interpretability)        cf. Invariant VIII : le score doit être
                                     décomposable (par partenaire, par
                                     origine, par concentration) pour
                                     permettre un audit sans reverse-
                                     engineering
A10 (M10 -- falsifiability)         un critère de falsification numérique
                                     doit être écrit AVANT toute collecte,
                                     avec un pont terminologique explicite
                                     entre "falsifiée" et tout vocabulaire
                                     de type SUPPORTED/NOT_SUPPORTED utilisé
                                     dans le rapport final -- ce pont
                                     manquait dans le rapport de Phase 40
                                     (audit de clôture, §11)
```

## 8. Risques connus

- **Circularité de calibration** : tout paramètre libre introduit (poids de
  spécificité, quorum de consensus, plancher de longueur de pivot) doit
  être fixé sur une source de données **disjointe** du GOLD de tout futur
  benchmark H3 -- exactement le principe qui a permis à `θ_O_agg` d'hériter
  de `θ_O` sans degré de liberté. Un paramètre calibré sur les résultats
  GOLD de la Phase 39/40 reproduirait l'erreur que ce document cherche à
  éviter.
- **Sur-correction** : corriger agressivement les Invariants I, II, III, V,
  VI risque de supprimer la capacité de la métrique à détecter T4/T12 (le
  vrai signal que H3 cherche). Toute métrique candidate future devra être
  validée sur les deux directions à la fois -- pas seulement sur sa
  résistance aux faux positifs.
- **Déplacement du problème plutôt que résolution** : un mécanisme de
  quorum ou de seuil par source ne fait que déplacer le problème de
  calibration d'un paramètre (`θ_O_agg`) vers un autre (le quorum, le seuil
  par source) -- ce nouveau paramètre nécessite sa propre justification
  falsifiable (A10), pas une adoption implicite.
- **Dépendance non vérifiée du champ `origin`** : ce document s'appuie sur
  le fait mesuré que `origin` est peuplé à 100% dans le corpus Phase 39 --
  cela n'a pas été vérifié pour un futur corpus de collecte, et devra
  l'être avant qu'une métrique s'appuyant sur `origin` ne soit testée.
- **Familles "consensus par mot"** : encodent bien les invariants
  recherchés, mais leur comportement sur `T9` (pivot long, chevauchement
  fortuit) n'est pas analysé ici et resterait à spécifier.

## 9. Ce qui reste indéterminé

- Si une métrique purement lexicale (sans embeddings, contrainte
  architecturale du projet) peut un jour satisfaire simultanément `T7`
  (synonymes) et `T10` (polysémie) -- question ouverte, probablement non,
  et ce n'est pas nécessairement un problème si le projet accepte cette
  limite architecturale explicitement plutôt que de la découvrir à chaque
  nouvelle expérience.
- La valeur exacte d'un plancher de longueur de pivot (Invariant V) --
  nécessite un calibrage sur un corpus disjoint, non effectué ici.
- Si une décomposition des résultats déjà gelés de la Phase 40
  (`phase40_raw_h3_output.json`) révélerait une concentration sur un seul
  partenaire (Invariant VIII / cas III-D) plutôt qu'une dispersion
  générique (cas III-B) dans les faux positifs mesurés -- répondable en
  principe sans nouvelle collecte ni GOLD, mais délibérément non fait ici
  car hors périmètre de cette phase méthodologique (§4, Invariant VIII).
- Le quorum exact pour une famille de type « consensus multi-source » --
  non fixé.
- Si une pondération par spécificité lexicale (fréquence documentaire sur
  le corpus collecté, pas un embedding) changerait significativement la
  vulnérabilité mesurée à `T3`/`T9` -- non calculé ici.

## 10. Conditions nécessaires avant toute future expérience

```
1. Formule intégralement spécifiée et pré-enregistrée, tout paramètre
   libre gelé, AVANT tout contact avec un corpus de test.
2. Passe (ou documente explicitement pourquoi elle échoue) chacun des
   scénarios T1-T12.
3. Nouveau cycle de benchmark, distinct des artefacts gelés de la Phase 39,
   avec Invariant IV appliqué : pairwise_clean=TRUE imposé aux familles
   ET aux contrôles.
4. Critère de falsification numérique écrit dans le même document que la
   formule, avant toute collecte -- avec le pont terminologique explicite
   requis par A10.
5. Annotation GOLD strictement postérieure au gel, comme en Phase 39/40,
   limite de l'annotateur unique reconnaissant l'hypothèse à nouveau
   signalée sans être résolue.
6. Aucun paramètre de la nouvelle métrique calibré sur le GOLD de la
   Phase 39/40 ou de tout benchmark antérieur.
```

**Aucune nouvelle métrique n'est adoptée dans cette phase. Aucune
expérimentation H3 n'est autorisée. Aucun résultat de la Phase 40 n'a été
utilisé comme donnée d'optimisation dans ce document -- uniquement comme
diagnostic méthodologique, exactement comme demandé.** Une future métrique
devra être définie, pré-enregistrée et testée sur un nouveau cycle propre
avant toute conclusion sur H3.

---

```
FILES_CREATED
  benchmark/phase41a_metric_specification.md

FILES_MODIFIED
  benchmark/phase41a_metric_specification.md

FILES_DELETED
  (aucun)

EXPERIMENTS_RUN                    = NO
PRODUCTION_MODIFIED                = NO
H3_RETESTED                        = NO
GOLD_ACCESSED_FOR_OPTIMIZATION     = NO

FINAL_STATUS = SPECIFICATION_COMPLETE
```
