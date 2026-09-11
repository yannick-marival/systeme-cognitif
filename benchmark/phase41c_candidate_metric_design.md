# PHASE 41C — CONCEPTION MATHÉMATIQUE DES MÉTRIQUES DE CONVERGENCE INTER-SOURCES

Phase mathématique et conceptuelle uniquement. Tous les calculs de ce
document portent sur des **univers-jouets construits pour l'occasion**
(symboles abstraits `a, b, c, …`, tailles choisies pour illustrer un
mécanisme). **Aucune donnée du corpus Phase 39, aucune annotation GOLD,
aucun résultat de la Phase 40 n'a été lu, ouvert ou utilisé pour construire,
choisir ou calibrer quoi que ce soit ici.** Chaque nombre cité a été calculé
par un script Python exécuté sur ces univers-jouets, jamais recopié ou
estimé à la main.

## 0. Lecture préalable

`benchmark/phase41a_metric_specification.md`, `benchmark/phase41b_origin_independence_audit.md`
et `benchmark/phase40_h3_execution.md` relus avant toute conception. Le
GOLD n'a pas été ouvert.

## 1. Problème formel — notations

```
G = {d1, ..., dn}                    une famille de documents
W(d)                                 ensemble des mots de contenu de d
                                      (content_words(), lexical, deterministe)
origin(d)                            chaine de provenance technique, ou ⊥ si absente
platform(d)                          plateforme de collecte

O_min(A,B) = |A∩B| / min(|A|,|B|)    mesure de reference (Phase 32), RAPPELEE
                                      uniquement comme outil de construction,
                                      jamais comme metrique candidate en soi
Jaccard(A,B) = |A∩B| / |A∪B|
Dice(A,B) = 2|A∩B| / (|A|+|B|)

O_agg(p,G) = |W(p) ∩ ⋃W(partenaires)| / |W(p)|   -- BASELINE NÉGATIVE (Phase 35),
                                                      rappelée uniquement pour
                                                      comparaison, jamais réutilisée
                                                      comme candidate corrigée
```

Aucune des cinq candidates ci-dessous ne réutilise la construction par
**union** de `O_agg`. C'est un choix de conception délibéré : la preuve
formelle de la Phase 41A (§3) montre que la monotonicité de `O_agg` est une
conséquence directe de l'opérateur union — toute candidate construite sur
une union de vocabulaire hériterait de la même preuve. Les cinq candidates
étudiées ici évitent l'union comme mécanisme central.

## 2. Cinq candidates étudiées

### CANDIDATE A — Moyenne des contributions partenaires

```
A(p,G) = agg_i( mesure(W(p), W(qi)) )     pour qi dans partenaires(G)
mesure ∈ {O_min, Jaccard, Dice}           (interchangeable, voir Candidate C)
agg ∈ {moyenne, médiane, moyenne tronquée, max}
```
Domaine : défini pour `|partenaires| ≥ 1`. Non défini pour un document seul.

### CANDIDATE B — Quorum d'origines distinctes couvrantes

```
rel(p,q) = 1 ssi |W(p)∩W(q)| >= min_shared  ET  O_min(W(p),W(q)) > τ_rel
B(p,G) = |{origin(q) : q relevant, origin(q)≠⊥}| / |{origin(q) : q∈partenaires, origin(q)≠⊥}|
k(p,G) = |{origin(q) : q relevant, origin(q)≠⊥}|     (compte brut, pas seulement le ratio)
```
Domaine : défini si au moins un partenaire porte un `origin` non-`⊥`. Les
documents sans `origin` sont **exclus** du dénominateur et du numérateur —
un choix de conception explicite (§8), pas un défaut du système.

### CANDIDATE C — Renormalisation paire à paire (Jaccard/Dice) puis agrégation

Structurellement identique à la Candidate A, mais remplace la mesure
asymétrique `O_min` (dénominateur = plus petit ensemble) par une mesure
**symétrique** (`Jaccard` ou `Dice`, dénominateur = union ou somme).
Présentée séparément parce que le changement de dénominateur a des
conséquences opposées sur l'Invariant V (§6.5), pas parce que sa structure
d'agrégation diffère de A.

### CANDIDATE D — Porte d'origine (gate) + magnitude

```
gate(p,G) = 1 si k(p,G) >= k_min (k_min >= 2, paramètre structurel NON fixé),
            0 sinon
D(p,G) = gate(p,G) × moyenne_{q relevant}( O_min(W(p),W(q)) )
```
Différence de conception avec B : l'indépendance de source devient une
**condition booléenne bloquante**, pas un simple facteur continu — un score
ne peut jamais être positif si moins de `k_min` origines distinctes
corroborent, quelle que soit la force de la corroboration elle-même.

### CANDIDATE E — Consensus multi-pivot (stratégie d'agrégation, pas une formule indépendante)

```
Pour chaque pi ∈ G comme pivot candidat : si = (A, B, C ou D)(pi, G\{pi})
E_mean(G)   = moyenne(si)
E_median(G) = médiane(si)
E_quorum(G) = |{i : si >= τ}| / |G|
```
**E n'est pas une sixième formule indépendante** : c'est une couche
d'agrégation qui se compose avec A, B, C ou D pour remplacer le mécanisme
« maximum sur tous les pivots » utilisé (et critiqué) en Phase 40. Présentée
séparément parce qu'elle répond à un axe de fragilité distinct
(Invariant V, volatilité du pivot unique) plutôt qu'à un nouveau mécanisme
de contenu.

## 3. Tests symboliques T1-T12 — résultats vérifiés

Chaque résultat provient d'une exécution Python sur un univers-jouet dédié
(script conservé, aucune donnée réelle). Verdict : `PASS`, `FAIL`,
`PASS_WITH_ASSUMPTIONS`, `NOT_APPLICABLE`.

### T1 — ajout d'une source à intersection strictement vide

Univers : pivot `p` (8 mots), `q1` (origine X, partage {a,b}), `q2` (origine
Y, partage {c,d}), `q3` ajouté avec `W(q3)∩W(p)=∅`.

```
O_agg           : 0.5000 -> 0.5000   (inchangé -- cas facile, déjà signalé en 41A T2)
A (mean, O_min) : 0.5000 -> 0.3333   PASS (dilution)
A (max, O_min)  : 0.5000 -> 0.5000   PASS (invariant, q3 ne bat pas le max existant)
C (mean, Jaccard): 0.2000 -> 0.1333  PASS
B (quorum)      : 1.0000 -> 0.6667   PASS (dilution du dénominateur)
D (gate+mag.)   : 0.5000 -> 0.5000   PASS
```
**Verdict : A, B, C, D = PASS.** Toutes les candidates respectent T1 dans
le cas le plus simple (intersection réellement vide).

### T2 — répétition d'un même mot générique unique

Univers : pivot 8 mots, `k` copies d'un partenaire `{a}` (un seul mot
générique partagé), chacune avec une origine distincte.

```
O_agg           : plafonne à 0.1250 pour tout k (l'union de {a} répété reste {a})
A (mean, O_min) : CONSTANT à 1.0000 pour tout k
B (quorum)      : CONSTANT à 1.0000 pour tout k (saturé dès k=1)
```
**Découverte non anticipée par les invariants de la Phase 41A** :
`A_mean = 1.0000` n'est pas un signe de robustesse -- c'est un **artefact
de `O_min`** : quand un partenaire ne contient qu'**un seul mot**,
`O_min(pivot, {a}) = |∩|/min(|pivot|,1) = 1/1 = 1.0`, la valeur maximale
possible, **quel que soit le mot partagé, générique ou non**. C'est la
même fragilité de granularité que l'Invariant V (pivot court), mais côté
**partenaire court** -- et la Candidate A, construite sur `O_min` par
paire, en hérite directement. `B` sature au même endroit pour la même
raison structurelle (un partenaire à un seul mot générique franchit
trivialement n'importe quel `min_shared=1`).
**Verdict : A, B = FAIL (nouvelle fragilité, symétrique à Invariant V, non
prévue par les 8 invariants de la Phase 41A -- voir §7).**

### T3 — syndication d'un contenu identique sous des origines croissantes

Univers : un document réel `real1` (`{a,b}`, origine `orig_REAL_1`), plus
`N` copies **exactes** du même contenu, chacune sous une origine
**distincte et fabriquée** (`orig_DUP_0`, `orig_DUP_1`, …).

```
N_dup=0 : B=1.0000  D=0.0000 (gate=0, k=1)
N_dup=1 : B=1.0000  D=1.0000 (gate=1, k=2)
N_dup=2 : B=1.0000  D=1.0000 (gate=1, k=3)
N_dup=3 : B=1.0000  D=1.0000 (gate=1, k=4)
N_dup=5 : B=1.0000  D=1.0000 (gate=1, k=6)
```
**`k` croît sans borne avec le nombre de copies, sans qu'aucune information
nouvelle n'existe.** C'est la confirmation numérique, à l'échelle, du
contre-exemple T6/T8 ci-dessous -- pas un artefact isolé mais un phénomène
qui s'aggrave linéairement avec le nombre de duplications.
**Verdict : B, D = FAIL.**

### T4 — convergence indépendante réelle (contrôle positif)

Réutilise l'état « avant » de T1 : deux partenaires genuinement pertinents,
d'origines distinctes, chacun apportant une part disjointe du signal.
```
A(mean)=0.5000  B=1.0000  C(mean,Jaccard)=0.2000  D=0.5000(gate=1)
```
Tous les scores sont strictement positifs et non nuls.
**Verdict : A, B, C, D = PASS.** Aucune candidate n'est si conservatrice
qu'elle rejette une convergence authentique.

### T5 — source non pertinente mais partageant du vocabulaire fortuit

Univers : deux partenaires genuinement pertinents (origines X, Y), plus une
troisième source hors-sujet mais partageant soit **1** mot (chevauchement
faible) soit **3** mots (chevauchement fort, simulant le bruit lexical déjà
mesuré Phases 24-33).

```
Chevauchement FAIBLE (+1 mot) :
  A(mean) 0.5000->0.4444 PASS   A(max) 0.5000->0.5000 PASS
  C(mean,Jaccard) 0.2000->0.1667 PASS   B 1.0000->1.0000 PASS   D 0.5000->0.4444 PASS

Chevauchement FORT (+3 mots) :
  A(mean) 0.5000->0.5833 FAIL   A(max) 0.5000->0.7500 FAIL
  C(mean,Jaccard) 0.2000->0.2444 FAIL
  B (dénominateur NON saturé, vérifié séparément) 0.6667->0.7500 FAIL
  D 0.5000->0.5833 FAIL
```
**Verdict : A, B, C, D = FAIL sous chevauchement fort.** Aucune des cinq
candidates ne résiste à un partenaire hors-sujet dont le recouvrement brut
avec le pivot est élevé -- parce qu'aucune ne pondère par la spécificité du
mot partagé. C'est le résultat le plus important de cette phase (§7).

### T6 / T8 — collision d'origine et son inverse (mêmes constructions, traitées ensemble)

**T6a -- même contenu, même origine** (une seule voix qui se répète) :
```
O_agg 0.2500->0.2500 (inchangé)   A(mean) 1.0000->1.0000 (inchangé)
B 1.0000(k=1)->1.0000(k=1)        D 0.0000(gate=0,k=1)->0.0000(gate=0,k=1)
```
D bloque correctement ce cas dès le départ (`k=1 < k_min=2`) -- **PASS**
pour D, **FAIL** pour A/O_agg qui ne distinguent pas ce cas de deux voix
réellement indépendantes.

**T6b -- même contenu, origine DIFFÉRENTE (syndication non détectée)** :
```
O_agg 0.2500->0.2500       A(mean) 1.0000->1.0000
B 1.0000(k=1)->1.0000(k=2)         D 0.0000(gate=0,k=1)-> 1.0000(gate=1,k=2)
```
**Contre-exemple confirmé pour B et D.** Une duplication exacte, simplement
étiquetée sous une deuxième chaîne `origin`, fait passer la porte de D de
fermée à ouverte, et fait passer `k` de B de 1 à 2 -- exactement le
« cas F » identifié dans l'audit de la Phase 41B (§5, §7) : `origin`
différent ne garantit jamais l'indépendance épistémique, et ici, la
candidate D **traite ce cas exactement comme si l'indépendance était
acquise**.
**Verdict : B, D = FAIL sur T6b/T8-inverse. A, C, O_agg = FAIL également**
(aucun des cinq ne détecte la duplication cross-origine, puisque aucun
d'entre eux ne compare le CONTENU des deux documents entre eux -- seule une
vérification de similarité de texte, externe à ces cinq formules, pourrait
le faire).

### T7 — polysémie

Univers conceptuel : `q1={x, contexte_A}`, `q2={x, contexte_B}`, `x` un
même token à deux sens.

**Aucune des cinq candidates ne peut réussir ce test.** Toutes sont
construites exclusivement sur `W(d)` (ensembles de mots, lexical pur, sans
modélisation de contexte ni de co-occurrence). Le token `x` est compté de
façon identique quel que soit son sens dans chaque document -- c'est une
limite **architecturale**, pas un défaut réparable dans le cadre de cette
conception.
**Verdict : A, B, C, D, E = FAIL (limite architecturale déclarée, pas
masquée -- cf. Invariant VI, Phase 41A).**

### T9 — concentration vs distribution, couverture totale identique

Cas A (concentration, 1 origine, couverture combinée `{a,b,c,d}`) vs Cas B
(distribution, 3 origines, même couverture combinée) :
```
                 O_agg    A_mean   B(ratio,k)      D(gate,mag,k)
Cas A (1 origine) 0.5000  1.0000   1.0000 (k=1)    0.0000 (gate=0, k=1)
Cas B (3 origines) 0.5000 1.0000   1.0000 (k=3)    1.0000 (gate=1, k=3)
```
**O_agg et A_mean sont IDENTIQUES sur les deux cas -- ils ne distinguent
pas concentration et distribution, `FAIL`.**
**B distingue via `k` (1 contre 3) mais son RATIO normalisé sature à 1.0000
dans les deux cas** -- si seul le ratio est rapporté (sans le `k` brut), B
échoue aussi. `PASS_WITH_ASSUMPTIONS` (nécessite de rapporter `k`, pas
seulement le ratio -- voir Invariant VIII/§6).
**D est la seule candidate qui bloque structurellement le Cas A** (`gate=0`)
tout en laissant passer le Cas B (`gate=1`). `PASS` pour D.

### T10 — séquence monotone, chaque ajout = bruit pur

```
       O_agg    A_mean   B(quorum)   D(gate,magnitude)
G1     0.5000   1.0000   1.0000      1.0000 (g=1)
G2     0.5000   0.6667   0.6667      1.0000 (g=1)
G3     0.5000   0.5000   0.5000      1.0000 (g=1)
G4     0.5000   0.4000   0.4000      1.0000 (g=1)
```
`O_agg` reste artificiellement stable à 0.5 dans ce cas précis (le bruit
ajouté ici est à intersection nulle avec le pivot -- rappel : sous
chevauchement fortuit fort, la preuve formelle de la Phase 41A §3
garantirait sa croissance, non testée à nouveau ici). `A_mean` et `B`
**décroissent** strictement à chaque ajout de bruit -- comportement
correct et démontré, pas seulement observé sur cet exemple (propriété
générale d'une moyenne/ratio quand on ajoute des termes nuls). `D` reste
stable une fois la porte ouverte : ni pénalisé ni artificiellement gonflé
par le bruit supplémentaire.
**Verdict : A, B, D = PASS (monotonicité artificielle évitée). O_agg = FAIL
par construction (preuve Phase 41A §3, rappelée).**

### T11 — symétrie familles/contrôles

Ceci est une exigence de **protocole de construction du benchmark**
(Invariant IV), pas une propriété qu'une formule seule peut garantir.
Vérification effectuée : aucune des cinq candidates ne lit un indicateur
« famille » ou « contrôle » -- toutes s'appliquent identiquement à
n'importe quel ensemble de documents. Aucune candidate n'introduit
d'asymétrie structurelle qui empêcherait une construction symétrique.
**Verdict : NOT_APPLICABLE au niveau de la formule -- la garantie doit
venir du protocole de construction du prochain benchmark (Invariant IV),
pas d'une des cinq candidates.**

### T12 — décomposition / audit du score

```
O_agg : NON DÉCOMPOSABLE (preuve Phase 41A §4 -- l'union efface l'attribution)
A     : décomposable SI la liste des valeurs par partenaire est exposée
        (pas seulement le scalaire agrégé) -- PASS_WITH_ASSUMPTIONS
B     : (ratio, k) -- décomposition à deux niveaux déjà native -- PASS
D     : (gate, k, magnitude) -- décomposition à trois niveaux, la plus
        interprétable des cinq -- PASS
C     : identique à A structurellement -- PASS_WITH_ASSUMPTIONS
```

## 4. Analyse de `origin` (Candidates B, D)

**Réponses explicites aux quatre questions, sans jamais écrire « origin
différent = source indépendante »** (cf. Phase 41B) :

1. **Que garantit mathématiquement `origin` ?** Rien de plus que ce que la
   Phase 41B a établi : une identité technique de publieur, à l'intérieur
   d'une même plateforme, construite de façon déterministe par le
   collecteur.
2. **Que ne garantit-il pas ?** L'absence de source primaire commune non
   créditée entre deux `origin` distincts (cas F, confirmé ici par contre-
   exemple numérique concret, T6b/T3).
3. **Quelle hypothèse supplémentaire est nécessaire ?** Que, dans le
   corpus et la fenêtre de collecte considérés, deux documents d'`origin`
   distincts ne partagent pas de source primaire commune -- une hypothèse
   **non vérifiable depuis `origin` seul**, à énoncer explicitement dans
   tout futur pré-enregistrement (formulation reprise de la Phase 41B §7,
   H1).
4. **Que se passe-t-il quand `origin` est absent ?** Par construction des
   Candidates B et D ici : le document est **exclu** du numérateur et du
   dénominateur -- ni compté comme indépendant, ni comme redondant. C'est
   un choix de conception fait dans ce document, cohérent avec la
   recommandation de la Phase 41B (ne jamais transformer une absence
   d'information en preuve d'indépendance), mais c'est un **choix**, pas
   une propriété automatique de `origin`.

Formulation retenue dans tout ce document, jamais la formulation interdite :
> `origin` différent = provenance technique distincte, utilisée comme
> contrainte de comptage sous les hypothèses H1-H3 explicites (§4 ci-dessus),
> jamais comme preuve d'indépendance épistémique.

## 5. Analyse des paramètres

| Paramètre | Candidate(s) | Nature | Comment le fixer sans GOLD |
|---|---|---|---|
| `τ_rel` (seuil de pertinence pairwise) | B, D | empirique | non fixé ici ; nécessiterait une calibration sur un corpus disjoint de tout futur GOLD H3 |
| `min_shared` (nombre minimal de mots partagés) | B, D | structurel, déjà précédenté | pourrait hériter `MIN_SHARED_CONTENT_WORDS=2`, déjà en production pour un usage voisin -- **hypothèse à valider, pas une décision prise ici** |
| `k_min` (quorum minimal d'origines) | D | structurel | `k_min=2` est la valeur minimale qui donne un sens non trivial à « inter-source » (1 = pas encore inter-source) ; toute valeur supérieure reste à justifier, non fixée ici |
| choix d'agrégation (moyenne/médiane/max) | A, C, E | structurel | la médiane est la seule option démontrée (§3, Candidate E) résistante à un pivot/partenaire isolé aberrant ; non choisie de façon définitive |
| mesure de base (`O_min` vs `Jaccard` vs `Dice`) | A, C | structurel, avec compromis démontré (§6.5) | dépend d'un arbitrage explicite entre robustesse au pivot court et fidélité à la couverture complète d'un partenaire court -- non tranché ici |
| seuil de consensus `τ` (Candidate E, mode quorum) | E | empirique | non fixé |

**Aucun paramètre n'a été calibré sur la Phase 40 ou sur le corpus
Phase 39.** Chaque paramètre non fixé est explicitement laissé ouvert.

## 6. Comparaison des candidates

### 6.1 Matrice T1-T12

| Candidate | T1 | T2 | T3 | T4 | T5 | T6/T8 | T7 | T9 | T10 | T11 | T12 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| **A** (moyenne partenaires) | PASS | FAIL | N/A¹ | PASS | FAIL | FAIL | FAIL | FAIL | PASS | N/A | PASS_ASSUM |
| **B** (quorum origine) | PASS | FAIL | FAIL | PASS | FAIL | FAIL | FAIL | PASS_ASSUM | PASS | N/A | PASS |
| **C** (Jaccard/Dice + agg.) | PASS | FAIL² | N/A¹ | PASS | FAIL | FAIL | FAIL | FAIL | PASS | N/A | PASS_ASSUM |
| **D** (porte origine+mag.) | PASS | FAIL | FAIL | PASS | FAIL | FAIL | FAIL | **PASS** | PASS | N/A | PASS |
| **E** (consensus multi-pivot) | -- stratégie orthogonale, hérite du statut de la candidate combinée sur T1-T10 ; apporte un gain propre et démontré sur la stabilité au pivot volatil (§6.4), non couvert par T1-T12 tel quel -- |

¹ T3 tel que défini (syndication cross-origine) ne s'applique qu'aux
candidates lisant `origin` (B, D) ; A et C, construites sur le contenu
seul, n'ont pas de mécanisme équivalent à mettre en échec de cette façon
précise -- classées `NOT_APPLICABLE` sur T3, pas `PASS`.
² Nouvelle fragilité, symétrique de l'Invariant V, découverte pendant
cette phase (§3, T2) -- pas anticipée par les 8 invariants de la Phase 41A.

### 6.2 Matrice de propriétés

| Candidate | Size robustness | Inter-source | Origin | Short pivot | Polysemy | Decomposability | Paramètres | Mode d'échec principal |
|---|---|---|---|---|---|---|---|---|
| A | Partielle (moyenne dilue) | Non (T9 FAIL) | N/A | Fragile (O_min hérité) | Non | Oui, sous condition | 0 structurel | T5 fort ; T2 (partenaire court) |
| B | Partielle | Partielle (k brut nécessaire) | Nécessaire, non suffisant | Fragile (hérité de `rel`) | Non | Oui | τ_rel, min_shared | T3/T6b (syndication cross-origine) |
| C | Partielle | Non (T9 FAIL) | N/A | **Corrigée pour pivot court, dégradée pour partenaire court en couverture totale** (§6.5) | Non | Oui, sous condition | mesure + agrégation | T5 fort ; sous-crédite la couverture complète |
| D | Partielle | **Oui, structurellement (seule à passer T9)** | Nécessaire, non suffisant, **vulnérable prouvé** (T6b/T3) | Fragile (hérité) | Non | **La plus interprétable (3 niveaux)** | τ_rel, min_shared, k_min | T3/T6b -- syndication peut ouvrir la porte |
| E | N/A (stratégie) | N/A (stratégie) | N/A | **Corrige la volatilité du pivot unique** (§6.4), orthogonal aux autres lignes | N/A | Dépend de la candidate composée | τ (mode quorum) | Hérite des faiblesses de la candidate composée |

### 6.3 Constat transversal n°1 — Invariant II n'est résolu par AUCUNE candidate seule

Sous chevauchement lexical fortuit **fort** (T5), les cinq candidates
échouent, y compris les deux (B, D) construites spécifiquement pour
résoudre l'Invariant III. C'est une découverte structurante de cette
phase : **l'indépendance de source (Invariant III) et la robustesse
lexicale (Invariant II) sont deux axes orthogonaux.** Résoudre l'un ne
résout pas l'autre. Aucune des cinq candidates n'intègre de pondération
par spécificité du mot (IDF ou équivalent) -- la Famille « agrégation
pondérée par spécificité » de la Phase 41A §6 reste, à ce stade, non
composée avec aucune des cinq candidates ici. C'est un manque identifié,
pas une candidate supplémentaire proposée.

### 6.4 Constat transversal n°2 — le pivot unique reste le point faible de toute candidate A-D

```
scores par pivot candidat : [0.10, 0.12, 0.09, 0.90]
max()    = 0.90   (mécanisme Phase 40 -- amplifie l'aberration)
médiane()= 0.11   (supprime l'aberration)
moyenne()= 0.30   (atténue partiellement)
quorum(seuil=0.5) = 25% des pivots franchissent -> NE PASSE PAS un quorum majoritaire
```
Le mécanisme « maximum sur tous les pivots » utilisé en Phase 40 est
directement responsable de la fragilité mesurée sur `H3F-11` (audit de
clôture §8). N'importe laquelle des candidates A-D, combinée avec la
stratégie **médiane** ou **quorum** de la Candidate E plutôt qu'un maximum,
neutralise mathématiquement ce mode de défaillance précis -- démontré ici
sur un cas construit pour reproduire l'ordre de grandeur du problème réel,
pas sur les données réelles elles-mêmes.

### 6.5 Constat transversal n°3 — le compromis Jaccard/Dice (Candidate C) est réel, pas gratuit

```
Cas H3F-11 (pivot court, 8 mots ; partenaire 41 mots ; 2 partagés) :
  O (min)  = 0.2500   granularité = 1/8  = 0.1250
  Jaccard  = 0.0426   granularité = 1/47 = 0.0213   (5.9x plus fine)
  Dice     = 0.0816   granularité = 1/24.5 = 0.0408  (3.1x plus fine)

Cas inverse (pivot long, 100 mots ; partenaire court, 3 mots, ENTIÈREMENT
contenu dans le pivot -- corroboration complète) :
  O (min)  = 1.0000   (capture correctement la couverture totale)
  Jaccard  = 0.0300   (sous-crédite fortement)
  Dice     = 0.0583   (sous-crédite, moins sévèrement)
```
Remplacer `O_min` par `Jaccard` (Candidate C) **prouve** une amélioration
quantifiable sur l'Invariant V pour un **pivot** court (granularité
divisée par 5.9), mais **introduit un coût symétrique et démontré** pour
un **partenaire** court en couverture complète -- un cas que `O_min`
traitait correctement (score 1.0) et que `Jaccard` traite mal (0.03). Ce
n'est pas une raison d'écarter `Jaccard`/`Dice` -- c'est une raison de ne
jamais les présenter comme une correction strictement dominante.

## 7. Distinction propriété vs performance

**Ce qui est DÉMONTRÉ (preuve formelle ou contre-exemple numérique
reproductible, indépendant de tout jugement) :**
```
- Aucune des cinq candidates ne réutilise l'union comme mécanisme central
  -> aucune n'hérite automatiquement de la preuve de monotonicité de la
     Phase 41A §3 (vérifié par construction de chaque formule)
- A, B décroissent formellement sous ajout de termes nuls (moyenne/ratio) :
  propriété mathématique générale, pas seulement observée sur l'exemple T1
- D est la seule des quatre candidates de contenu à bloquer structurellement
  le cas de concentration totale sur une origine (T9), par construction
  de la porte gate
- Le remplacement de O_min par Jaccard réduit la granularité d'un facteur
  |union|/|pivot| -- une relation algébrique, pas une observation
- Aucune des cinq candidates ne peut résister à T7 (polysémie) -- limite
  architecturale du bag-of-words, démontrable directement depuis leur
  définition
```

**Ce qui est RÉFUTÉ (contre-exemple explicite construit et vérifié) :**
```
- B et D peuvent être trompées par une syndication cross-origine d'un
  contenu identique (T6b, T3 à l'échelle) -- contre-exemple numérique
  reproductible, croissance sans borne de k démontrée jusqu'à k=6
- A et C sont vulnérables à un partenaire très court partageant un mot
  générique unique (T2) -- O_min(pivot, {mot}) = 1.0 toujours, quel que
  soit le mot
- Toutes les candidates échouent sous chevauchement lexical fortuit FORT
  (T5) -- aucune pondération de spécificité n'est présente dans aucune
```

**Ce qui reste CONDITIONNEL (vrai seulement sous hypothèses explicites) :**
```
- distinct(origin) comme approximation d'indépendance : valide seulement
  sous les hypothèses H1-H3 (§4), jamais garanti
- La décomposabilité de A et C : vraie seulement si l'implémentation
  expose les valeurs par partenaire, pas seulement le score agrégé
- Le bénéfice net de Jaccard/Dice sur Invariant V : vrai pour un pivot
  court, inversé pour un partenaire court (§6.5) -- conditionnel au profil
  de longueur du corpus réellement rencontré
```

**Ce qui reste EMPIRIQUE (ne peut être tranché que par un futur benchmark,
pas ici) :**
```
- La fréquence réelle, dans un futur corpus de collecte, des cas T2/T5/T6
  mis en évidence ici symboliquement
- La valeur appropriée de tout paramètre non fixé (§5)
- Si une combinaison D + pondération de spécificité + consensus médian
  (E) suffirait en pratique -- une hypothèse de conception plausible,
  jamais testée ici
```

**Une bonne tenue théorique sur T1-T12 ne constitue en aucun cas une
validation empirique de H3.** Rien dans ce document ne mesure, n'estime ou
ne prédit un taux de succès sur un futur test H3.

## 8. Décision de fin de phase

**Aucune métrique n'est adoptée.**

1. **Candidates mathématiquement plausibles pour une poursuite** : D
   (seule à résoudre structurellement T9/Invariant III), combinée à E en
   mode médiane ou quorum (résout la fragilité du pivot unique,
   Invariant V), **à condition de composer une pondération de spécificité
   lexicale non encore spécifiée** (§6.3) pour couvrir l'Invariant II, et
   de traiter le paramètre `k_min` et le risque de syndication (T6b/T3)
   comme des limites déclarées, pas résolues.
2. **Candidates éliminées en l'état** : A et C seules (sans porte
   d'origine) échouent structurellement à T9 -- elles ne peuvent pas
   distinguer concentration et distribution, ce qui est central à la
   question scientifique de H3. Elles restent utiles comme **composants**
   (la mesure de base d'une magnitude, par exemple sous D) mais pas comme
   candidates autonomes.
3. **Hypothèses nécessaires restant à énoncer avant tout pré-
   enregistrement** : H1-H3 (§4) sur `origin` ; le choix et la
   justification de `k_min`, `min_shared`, `τ_rel` ; le choix entre
   `O_min`/`Jaccard`/`Dice` en fonction du profil de longueur attendu du
   futur corpus.
4. **Problèmes nécessitant une nouvelle spécification, non résolus ici** :
   aucune des cinq candidates ne neutralise la syndication cross-origine
   (T6b/T3/cas F de la Phase 41B) -- cela nécessiterait une vérification
   de dissimilarité de contenu **entre les documents mêmes qui comptent
   comme origines distinctes**, un mécanisme non conçu dans ce document.
   Aucune des cinq candidates n'intègre de pondération de spécificité
   lexicale -- nécessaire pour clore l'Invariant II, non conçue ici.
5. **Ne peuvent entrer dans une future phase de pré-enregistrement qu'à
   condition que ces deux manques (syndication, spécificité lexicale)
   soient explicitement adressés par une conception supplémentaire, ou
   explicitement acceptés comme limites documentées du même type que T7
   (polysémie).**

```
FINAL_STATUS = CANDIDATE_DESIGN_COMPLETE
```

Justification de ce choix plutôt que `BLOCKED` : la phase a produit des
résultats mathématiques exploitables (une candidate structurellement
supérieure sur l'axe qui a fait échouer H3 en Phase 40 -- concentration de
source, T9), des contre-exemples reproductibles, et une liste précise de
ce qui manque encore -- ce n'est pas une impasse méthodologique, c'est un
état d'avancement normal avant pré-enregistrement.

## 9. Contrôle d'intégrité final

```
- GOLD ouvert ?                    NON (aucun fichier GOLD référencé dans aucun script)
- Benchmark Phase 39 exécuté ?     NON (aucune lecture de phase39_raw_collection.json
                                        ni de h3_benchmark_gold_free_v1.json)
- Fichiers de production modifiés ? NON (verifié par git status, uniquement les 6
                                        modifications Phase 38 preexistantes, inchangees)
- Phase 40 relancee ?               NON
- Metrique adoptee ?                NON
- Seuil empirique calibre ?         NON (tous les parametres §5 laisses ouverts)
- T1-T12 appliques a chaque candidate ? OUI (voir §3, matrice §6.1)
- Contre-exemples documentes ?      OUI (T2, T3, T5, T6b -- §3)
- origin jamais presente comme preuve d'independance ? OUI (formulation
                                        controlee tout au long du document, §4)
```

---

```
PHASE41C_STATUS = CANDIDATE_DESIGN_COMPLETE

CANDIDATES_ANALYZED = 5   (A, B, C, D, E -- E etant une strategie
                           d'agregation composable, pas une formule de
                           contenu independante)

T1...T12_DEFINED = YES

T1...T12_TESTED_SYMBOLICALLY = YES

GOLD_ACCESSED = NO

PHASE40_EXECUTED = NO

EMPIRICAL_CALIBRATION = NO

METRIC_ADOPTED = NO

H3_RETESTED = NO

PRODUCTION_MODIFIED = NO
```

Aucune candidate ne devient la métrique officielle. Une phase ultérieure de
pré-enregistrement indépendant, suivie de la construction d'un benchmark
symétrique (Invariant IV) et d'une nouvelle expérience, reste nécessaire
avant toute conclusion sur H3.
