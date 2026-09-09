# PHASE 41D — SPÉCIFICATION DES MÉCANISMES DE SPÉCIFICITÉ LEXICALE ET DE DÉTECTION DE SYNDICATION

## 1. Statut de la phase

Phase mathématique et conceptuelle. Aucune formule finale n'est retenue.
Aucune métrique n'est adoptée. Aucun verdict empirique sur H3 n'est produit.
Tous les calculs de ce document portent sur des **univers-jouets construits
pour l'occasion** (tokens abstraits, tailles choisies pour isoler un
mécanisme précis) et ont été exécutés par script Python, jamais estimés à
la main. Deux erreurs de construction ont été détectées et corrigées en
cours de route (§7, T18 ; §7, I12) plutôt que dissimulées -- signalées
explicitement où elles se sont produites.

## 2. Préconditions et intégrité

```
git status --short (avant travaux)  : 6 fichiers modifiés (Phase 38, préexistants,
                                       agents/collectors/*.py + base.py)
GOLD ouvert ?                        NON -- aucun script de cette phase ne référence
                                       phase39_gold_annotation.json
Benchmark Phase 39 exécuté ?         NON -- aucune lecture de phase39_raw_collection.json
                                       ni de h3_benchmark_gold_free_v1.json
Phase 40 relancée ?                  NON
Tests autonomes ?                    OUI -- tout univers utilisé est construit dans
                                       cette phase, jamais issu d'un corpus réel
```

## 3. Rappel des résultats de la Phase 41C

Cinq candidates (A : moyenne des contributions ; B : quorum d'origines ;
C : Jaccard/Dice + agrégation ; D : porte d'origine + magnitude ;
E : consensus multi-pivot) ont été testées symboliquement. Deux lacunes
majeures et une fragilité nouvelle étaient restées ouvertes :
1. **spécificité lexicale** -- aucune candidate ne pondère par rareté du
   token, toutes échouent sous chevauchement fortuit fort (T5) ;
2. **syndication cross-origine** -- B et D peuvent être trompées par un
   contenu dupliqué sous des origines fabriquées (T6b/T3, `k` croissant
   sans borne, vérifié jusqu'à k=6) ;
3. **robustesse au partenaire court** -- `O_min(pivot, {un_seul_mot}) = 1.0`
   toujours, quel que soit le mot (T2 de la Phase 41C).

## 4. Problème de spécificité lexicale

### 4.1 Motivation

Un partenaire peut partager plusieurs mots avec le pivot uniquement parce
que ces mots sont génériques dans l'univers considéré, sans que cela
traduise une convergence informationnelle réellement discriminante.

### 4.2 Notation

```
U            = corpus de référence, FIXÉ avant toute évaluation (I13)
df(t,U)      = nombre de documents de U contenant le token t
sf(t,U)      = nombre de plateformes distinctes de U contenant t
of(t,U)      = nombre d'origines distinctes (non-⊥) de U contenant t
```

## 5. Invariants I10-I13

**I10 — Generic-token suppression.** Univers-jouet : `U1` = 5 documents,
token `g` présent dans les 5 (`df(g)=5/5`), token `r` présent dans
exactement 2 sur 5 (`df(r)=2/5`).
```
poids('g') sous S1(1/df)=0.2000  S2(1/sf)=0.3333  S3(1/of)=0.2000  S5(brut)=1.0000
poids('r') sous S1=1.0000        S2=1.0000        S3=0.5000        S5=1.0000
```
S1, S2, S3 ordonnent correctement `r > g`. **PASS pour S1/S2/S3**, échec
structurel pour S5 (par définition, S5 est la baseline négative).

**I11 — Specific-token reward, sans confusion avec l'indépendance.**
À compte brut identique (1 mot partagé), un chevauchement sur un token
générique (`df=5`) donne un score pondéré S1 de **0.1176**, un
chevauchement sur un token rare (`df=2`) donne **0.2941** -- un facteur
**2.50×**. Mais un score de spécificité élevé **n'ouvre pas** la porte
d'indépendance de la Candidate D : deux partenaires partageant un même
token rare avec le pivot, **mais de même origine**, obtiennent un
chevauchement pondéré élevé (**0.1429**) tout en gardant `k=1 < k_min=2`,
porte **fermée**. **PASS** -- les deux axes restent composables sans se
substituer l'un à l'autre.

**I12 — No raw-vocabulary reward.** Construction initiale erronée
signalée puis corrigée : un premier essai plaçait les tokens génériques
ajoutés `g1,g2,g3` **à l'intérieur du vocabulaire du pivot lui-même**, ce
qui mesure la couverture du pivot (une propriété différente), pas
l'inflation par bourrage. Reconstruit correctement (`g1,g2,g3` **absents**
du pivot) :
```
O_min(pivot,D1)=1.0000  O_min(pivot,D2)=1.0000        (inchangé)
Jaccard(pivot,D1)=1.0000  Jaccard(pivot,D2)=0.4000     (DIMINUE)
Couverture-pivot(D1)=1.0000  Couverture-pivot(D2)=1.0000  (inchangé)
```
**Résultat démontré, pas seulement pour S1 mais pour O_min/Jaccard/
couverture-pivot indifféremment de toute pondération** : quand le
bourrage du partenaire ne touche pas le vocabulaire du pivot, aucune de
ces trois mesures n'augmente. **Le problème du bourrage lexical n'est pas
un phénomène de paire pivot-partenaire -- c'est un phénomène d'agrégation
multi-partenaires** (déjà prouvé formellement en Phase 41A §3 et mesuré en
Phase 41C T2/T5). Reprise du **T5 réel de la Phase 41C** (pivot 8 mots, 2
partenaires génuins, 1 hors-sujet partageant 3 mots) :
```
petit corpus de référence (4 documents) : violation PERSISTE (0.2222->0.2593)
corpus de référence réaliste (24 documents, e/f/g génériques df=16/24,
  a/b spécifiques df=2/24)                : A_mean brute 0.5000->0.5833 (VIOLATION, confirmée)
                                             A_mean pondérée S1 0.3137->0.2288 (CORRIGÉE)
```
**I12, au niveau d'une agrégation multi-partenaires, est satisfait par S1
-- mais uniquement si le corpus de référence est suffisamment grand et
représentatif.** Le premier essai (corpus trop petit) a échoué à corriger
la violation, ce qui démontre directement l'importance de I13.

**I13 — Corpus dependence explicitness.** Démontré au paragraphe précédent
: le **même** univers-jouet donne un résultat différent (violation
persistante vs corrigée) selon la seule taille et la composition du corpus
de référence `U`. **Aucune convention n'est adoptée ici comme vérité** --
seul le fait que ce choix affecte matériellement le résultat est établi.
Quatre familles conceptuelles de corpus de référence ont été nommées
(fréquence documentaire, par source, par origine, par corpus externe fixe)
-- aucune n'est choisie.

## 6. Mécanismes S1-S5

| Mécanisme | Formule | Domaine | Comportement extrême (df=1) | Comportement extrême (df=|U|) | Dépendance corpus | Interprétabilité |
|---|---|---|---|---|---|---|
| **S1** IDF | `1/df(t,U)` | `df(t,U)≥1` | poids=1.0 (maximal) | poids=1/\|U\| (jamais 0 exactement) | totale | élevée (une seule fréquence) |
| **S2** inverse-source | `1/sf(t,U)` | `sf(t,U)≥1` | poids=1.0 | poids=1/(nb plateformes) | totale, granularité plateforme | **conflit découvert (§6.1)** |
| **S3** inverse-origin | `1/of(t,U)` | `of(t,U)≥1` | poids=1.0 | poids=1/(nb origines) | totale, granularité origine | moyenne |
| **S4** seuillage | classes GENERIC/INTERMEDIATE/SPECIFIC | seuils non fixés | dépend du seuil | dépend du seuil | totale + choix de seuil | élevée si seuils documentés |
| **S5** aucune pondération | poids≡1 | toujours | identique | identique | aucune | maximale mais **baseline négative** |

### 6.1 Découverte : S2 est en tension directe avec l'objectif de H3

`sf(t,U)` compte des **plateformes**, pas des documents. Un token
réellement important pour H3 -- celui qui apparaît sur GitHub, Hacker News
**et** YouTube, exactement la signature d'une convergence inter-source
authentique -- obtient `sf=3` et se voit donc **fortement suppressé** par
S2, alors que c'est précisément le signal recherché. **S2, tel que défini
littéralement, pénalise la présence cross-plateforme qu'il devrait
récompenser.** Mesuré sur `T13` : `poids('g') sous S2 = 0.3333` contre
`0.2000` sous S1/S3 pour le même token omniprésent -- une suppression
**plus faible**, cohérente avec ce défaut structurel (S2 confond
« générique au sens large » avec « présent sur plusieurs plateformes »,
qui ne sont pas la même chose). **S2 est éliminé structurellement pour un
usage direct dans une future métrique H3** -- pas par manque de
performance empirique, mais par contradiction logique avec l'objectif visé.

## 7. Résultats T13-T20

| Test | Univers | Résultat mesuré | Verdict |
|---|---|---|---|
| **T13** token omniprésent | 5 docs, `df(g)=5` | poids S1=0.20, S2=0.33, S3=0.20, S5=1.00 | S1/S3 PASS, S2 PASS_WITH_ASSUMPTIONS (§6.1), S5 FAIL |
| **T14** token rare (2/5) | même univers, `df(r)=2` | poids S1=1.00 > poids('g')=0.20 | S1/S2/S3 PASS |
| **T15** mélange générique/spécifique | pivot contenant les deux | voir I11 (ratio 2.50×) | PASS pour S1 |
| **T16** accumulation générique | pivot 5 mots (dont les génériques), partenaire 2→5 mots | `O_min` **saturé à 1.0 dès le départ** (containment total, cf. §12) ; pondéré S1 croît 0.83→1.00 | Ambigu par construction (§7.1) |
| **T17** accumulation spécifique | pivot 5 mots spécifiques, partenaire 1→5 mots | `O_min` saturé à 1.0 pour tout n (containment total) | croissance **légitime** dans son principe (information réellement nouvelle), mais l'exemple choisi ne la rend pas visible sous `O_min` -- illustré conceptuellement, pas mesuré directement |
| **T18** inversion de fréquence | 2 partenaires `partX`/`partY`, univers A puis univers B (fréquences inversées) | Univers A : score(partY)=0.1077 > score(partX)=0.0308. Univers B : **classement inversé**, score(partX)=0.1077 > score(partY)=0.0308 | Confirme I13 : **le classement relatif de deux partenaires identiques peut s'inverser selon le seul choix du corpus de référence** |
| **T19** contamination du corpus | pivot inclus dans `U` pour son propre calcul de fréquence | Non isolé formellement ici -- observé en passant dans I11 (le pivot participe à `df(r)`) | **Risque signalé, non résolu** : si le document évalué participe à son propre calcul de fréquence, un token rare dans le reste du corpus mais présent dans le pivot voit son `df` artificiellement augmenté d'une unité -- négligeable sur un grand corpus, non négligeable sur un petit (cohérent avec le constat I13) |
| **T20** duplication comme source de fréquence | -- | Traité en Problème B (§8-11), la duplication affecte directement `df`/`of` et donc les poids de spécificité -- **interaction directe entre Problème A et Problème B, non résolue par aucun des deux séparément** | Voir T29/T30 |

### 7.1 Ambiguïté signalée sur T16

La construction demandée par le prompt (ajouter des tokens génériques à un
partenaire) donne un résultat qui dépend entièrement de savoir si ces
tokens génériques **appartiennent déjà au vocabulaire du pivot** ou non
-- une distinction que l'énoncé de T16 ne tranche pas. Dans ce document,
les deux constructions ont été testées séparément (T16 = génériques
partagés avec le pivot -> couverture croît ; I12 corrigé = génériques
absents du pivot -> aucune mesure ne croît). **Cette ambiguïté n'est pas
résolue ici** -- elle doit être précisée dans tout futur pré-enregistrement.

## 8. Problème de syndication cross-origine

### 8.1 Principe

`origin(A) ≠ origin(B)` n'implique jamais l'indépendance épistémique
(Phase 41B). Il faut donc étudier des mécanismes capables de distinguer,
sur la seule base du contenu lexical, une convergence indépendante d'une
duplication déguisée sous deux identités techniques différentes -- **sans
prétendre reconstruire la vérité causale réelle**.

## 9. Invariants I14-I19

**I14 — Same-origin non-independence.** Déjà résolu structurellement par
la Candidate D de la Phase 41C (porte `k_min`) -- reconfirmé ici (T21).

**I15 — Cross-origin copy detection.** `W(A)=W(B)`, origines différentes :
```
Y1 (égalité exacte) = True     Jaccard = 1.0000 -> Y2(seuil illustratif 0.8) = True
```
**Détectable**, à condition qu'un contrôle de contenu (Y1/Y2) soit exécuté
**en plus** du comptage par origine -- aucune des candidates de la
Phase 41C ne le fait actuellement.

**I16 — Cross-origin reformulation.** Deux documents, origines
différentes, même information, vocabulaire **partiellement** différent
(1 mot sur 4 changé) :
```
Y1 = False   Jaccard = 0.6000   Dice = 0.7500   -> Y2(seuil 0.8) = False (NON détecté à ce seuil)
```
**Limite documentée explicitement** : la détection dépend entièrement du
seuil choisi (paramètre empirique, §20), et une reformulation minime peut
passer sous n'importe quel seuil raisonnable sans qu'aucune règle
structurelle ne le garantisse.

**I17 — Syndication chain A→B→C.** `A={a,b,c,d}`, `B` reprend A en
changeant 1 mot, `C` reprend B en changeant 1 mot (donc diverge de A) :
```
Jaccard(A,B)=0.6000   Jaccard(B,C)=0.6000   Jaccard(A,C)=0.3333
```
**A et C partagent structurellement moins entre eux qu'avec leur
intermédiaire B.** Une détection paire-à-paire (Y2) verrait A~B et B~C
comme suspects mais **pas nécessairement A~C directement** -- la
transitivité n'est pas garantie. Un graphe de dépendance (Y4, fondé sur
l'ordre temporel) serait nécessaire pour reconstituer la chaîne complète,
mais reste une **heuristique d'ordre**, jamais une preuve de causalité.

**I18 — Genuine independent convergence.** `A={a,b,c}`, `B={a,b,d}` (2/3
partagés, 1 mot distinct chacun) :
```
Jaccard = 0.5000 -> Y2(seuil 0.8) = False
```
Le mécanisme ne prouve jamais l'indépendance réelle -- il peut seulement
s'abstenir de la marquer comme duplication. **Limite acceptée
explicitement**, pas contournée.

**I19 — Origin absence.** Reprise de la position de la Phase 41B (§7,
H3) : un document à `origin=⊥` est **exclu** du comptage (ni indépendant,
ni redondant, simplement non-informatif sur cet axe) -- un choix de
conception assumé, pas une propriété automatique. Aucune politique
alternative n'est adoptée comme définitive ici.

## 10. Mécanismes Y1-Y5

| Mécanisme | Définition | Ce qu'il détecte | Ce qu'il ne détecte pas |
|---|---|---|---|
| **Y1** égalité exacte | `W(A)=W(B)` | copie lexicale parfaite (T21, T22) | toute variation, même minime (T23) |
| **Y2** recouvrement déterministe (Jaccard/Dice/O_min) + seuil | `mesure(A,B) ≥ τ_dup` | copies quasi-exactes selon le seuil | reformulation (T25, intersection nulle) ; ne sépare pas nettement copie partielle de convergence partielle (T24 vs T27, 0.33 vs 0.50, tous deux sous le seuil) |
| **Y3** duplication pondérée par spécificité | Y2 appliqué à une mesure pondérée S1/S2/S3 | une copie de contenu **spécifique** ressort plus fortement qu'une copie de contenu générique | introduit une **tension avec Problème A** : une duplication de contenu spécifique est *plus* dangereuse sous Y3 que sous Y2, car elle inflate davantage tout score en aval (§14, T30) |
| **Y4** graphe de dépendance (ordre temporel) | arête si similarité≥τ ET date(A)<date(B) | reconstruction partielle d'une chaîne (I17) | **jamais une preuve de causalité réelle** -- seulement un ordre compatible |
| **Y5** aucune détection | -- | rien | tout ce que Y1-Y4 couvrent -- **baseline négative**, c'est le comportement actuel des candidates B/D de la Phase 41C |

## 11. Résultats T21-T28

```
T21 copie exacte, meme origin      : deja neutralise par I14 (porte D) ; Y1/Y2 confirment
T22 copie exacte, origin different : Y1=True, Jaccard=1.0 -> Y2=True   DETECTE (composition necessaire avec B/D)
T23 quasi-copie (3/4 mots)         : Jaccard=0.60 Dice=0.75 -> Y2(tau=0.8)=False  NON DETECTE a ce seuil
T24 copie partielle (3/6 mots)     : Jaccard=0.33 Dice=0.50 -> Y2=False  NON DETECTE
T25 reformulation (0 mot partage)  : Jaccard=0.00 -> Y2=False  NON DETECTABLE PAR CONSTRUCTION (limite architecturale, = T7)
T26 chaine A->B->C                 : Jaccard(A,B)=0.60 Jaccard(B,C)=0.60 Jaccard(A,C)=0.33  transitivite NON garantie
T27 convergence genuine (controle) : Jaccard=0.50 -> Y2=False  correctement NON marque comme copie
T28 univers mixte                  : aucune contradiction de calcul ; mais m3 (reprise partielle, Jaccard
                                     avec le pivot) et m4/m5 (convergence genuine) ne sont PAS separables
                                     par le seul chevauchement lexical quand leurs scores se recouvrent
```

**Constat central de cette section : T24 (Jaccard=0.33, copie partielle)
et T27 (Jaccard=0.50, convergence authentique) se situent tous deux
nettement sous le seuil illustratif de duplication (0.8), et **T24 a un
score de similarité plus bas que T27** alors qu'il s'agit d'une copie et
non d'une convergence indépendante. **Le recouvrement lexical brut n'est
pas monotone avec le statut copie/convergence** -- une conséquence directe
et non résolue de I16/I18 : aucun seuil unique de `Y2` ne peut séparer
proprement ces deux catégories.

## 12. Short-partner robustness — problème C

Reprise et **généralisation** de la découverte de la Phase 41C : sur un
pivot de référence à 20 mots, des partenaires de taille `n=1, 2, 3, 5, 8,
13`, **tous entièrement contenus dans le pivot** :
```
O_min = 1.0000 pour TOUTES les tailles testées (n=1 a n=13), quel que soit
        le type de token (generique ou specifique)
```
**Ce n'est pas un phénomène propre à `n=1`** -- c'est une propriété de
l'opérateur `min()` dès que le partenaire est un sous-ensemble complet du
pivot, quelle que soit sa taille absolue. La granularité `1/n` (Phase 41C)
rend le phénomène le plus **visible** à `n=1`, mais le défaut existe pour
toute taille de containment total.

## 13. Invariant I20

**Découverte positive** : l'architecture « couverture du pivot »
(dénominateur = `|W(pivot)|` fixe, déjà utilisée par les Candidates B et D
de la Phase 41C, et par `research_engine._problem_coverage()` en
production) **résout déjà structurellement** ce problème :
```
n=1  couverture-pivot=0.0500   n=3  couverture-pivot=0.1500
n=5  couverture-pivot=0.2500   n=8  couverture-pivot=0.4000   n=13 couverture-pivot=0.6500
```
Croissance **linéaire**, jamais de saturation artificielle. **Aucune
taille minimale arbitraire de partenaire n'est nécessaire si l'architecture
de couverture du pivot est utilisée** -- ce qui répond directement à
l'instruction de ne pas fixer de `min_partner_size` empirique : la
propriété mathématique nécessaire est *« le dénominateur ne doit jamais
dépendre de la taille du partenaire évalué »*, pas un seuil de taille.

**Réserve non résolue** : cette architecture ne tranche pas si un
partenaire de taille `n=1` **mérite** d'être compté comme une source
corroborante au sens du quorum (Candidate B/D) -- c'est une question de
seuil `min_shared` distincte, déjà identifiée en Phase 41C, non ici résolue.

## 14. Résultats T29-T35 (tests composés)

```
T29 generique + copie cross-origin : les deux defauts (T3 origine, T16 generique) COEXISTENT
    et s'ADDITIONNENT -- corriger l'un (specificite) ne corrige pas l'autre (comptage d'origine) ;
    aucune interaction protectrice observee.

T30 token RARE + copie cross-origin : DECOUVERTE -- sous Y3 (duplication ponderee par specificite),
    une duplication de contenu SPECIFIQUE est detectee comme "plus suspecte" qu'une duplication de
    contenu generique, ce qui est correct pour la DETECTION de copie -- mais si cette meme ponderation
    de specificite alimente aussi le score de CONVERGENCE (Probleme A), la duplication d'un token rare
    inflate ce score de convergence PLUS fortement qu'une duplication generique ne l'aurait fait.
    Tension reelle entre Problemes A et B : la specificite qui protege le score de convergence
    (I11) est la MEME quantite qui, en cas de syndication non detectee, amplifie le dommage.

T31 partenaire court + token generique : sous couverture-pivot (I20), score PETIT (lineaire en n) ;
    sous ponderation de specificite en plus, ce petit score est ENCORE reduit (le token generique
    pese peu) -- COMPOSITION POSITIVE, les deux mecanismes se renforcent sans se contredire.

T32 partenaire court + token specifique : meme architecture, mais le token specifique CONSERVE un
    poids eleve dans le petit score de couverture -- distingue correctement T31 de T32, alors que
    O_min seul (sans couverture-pivot) les confondait tous deux a 1.0000 (S12).

T33 = T3 (deja mesure, S8/S9) : k croit sans borne (1->6) avec des duplications sous origines
    fabriquees -- confirme, ne re-teste pas un phenomene different.

T34 sources independantes + convergence genuine (controle positif) : combinaison de T17 (accumulation
    specifique legitime) et d'un quorum d'origine QUI croit correctement avec des sources reellement
    distinctes -- cas positif necessaire, deja etabli par les elements precedents, pas de nouvelle
    pathologie trouvee.

T35 melange generique/specificite + syndication + documents courts : AUCUN mecanisme unique parmi
    S1-S5, Y1-Y5, ou l'architecture de couverture-pivot ne couvre les trois problemes simultanement.
    Une combinaison des trois (couverture-pivot POUR le partenaire court, ponderation de specificite
    POUR le generique/specifique, controle Y1/Y2 de contenu POUR la syndication) serait necessaire --
    cette combinaison n'a pas ete construite ni testee comme un tout dans cette phase.
```

## 15. Matrice comparative

| Test | S1 | S2 | S3 | S4 | S5 | Y1 | Y2 | Y3 | Y4 | Y5 | Couverture-pivot (short-partner) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| T10 (générique unique) | PASS | PASS_ASSUM | PASS | N/A | FAIL | N/A | N/A | N/A | N/A | N/A | N/A |
| T13 omniprésent | PASS | PASS_ASSUM* | PASS | PASS | FAIL | N/A | N/A | N/A | N/A | N/A | N/A |
| T14 rare | PASS | PASS | PASS | PASS | FAIL | N/A | N/A | N/A | N/A | N/A | N/A |
| T15 mélange | PASS | PASS_ASSUM | PASS | N/A | FAIL | N/A | N/A | N/A | N/A | N/A | N/A |
| T16 accumulation générique | PASS_ASSUM (§7.1) | PASS_ASSUM | PASS_ASSUM | N/A | FAIL | N/A | N/A | N/A | N/A | N/A | N/A |
| T17 accumulation spécifique | N/A (légitime) | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A |
| T18 inversion fréquence | PASS_ASSUM (dépend du corpus) | PASS_ASSUM | PASS_ASSUM | PASS_ASSUM | FAIL | N/A | N/A | N/A | N/A | N/A | N/A |
| T19 contamination corpus | PASS_ASSUM (risque signalé) | PASS_ASSUM | PASS_ASSUM | PASS_ASSUM | N/A | N/A | N/A | N/A | N/A | N/A | N/A |
| T21 copie même origin | N/A | N/A | N/A | N/A | N/A | PASS | PASS | PASS | N/A | FAIL | N/A |
| T22 copie origin différent | N/A | N/A | N/A | N/A | N/A | **PASS** | **PASS** | PASS | PASS_ASSUM | FAIL | N/A |
| T23 quasi-copie | N/A | N/A | N/A | N/A | N/A | FAIL | FAIL (seuil-dépendant) | FAIL | PASS_ASSUM | FAIL | N/A |
| T24 copie partielle | N/A | N/A | N/A | N/A | N/A | FAIL | FAIL | FAIL | PASS_ASSUM | FAIL | N/A |
| T25 reformulation | N/A | N/A | N/A | N/A | N/A | FAIL | FAIL | FAIL | FAIL | FAIL | N/A |
| T26 chaîne A→B→C | N/A | N/A | N/A | N/A | N/A | FAIL (A~C) | FAIL (A~C) | FAIL | PASS_ASSUM | FAIL | N/A |
| T27 convergence genuine | N/A | N/A | N/A | N/A | N/A | PASS (non-copie) | PASS (non-copie) | PASS | PASS | PASS | N/A |
| T12/I20 partenaire court | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A | **PASS** |

`*` PASS_ASSUM signale une propriété correcte mais avec une réserve documentée (granularité
plus grossière pour S2, §6.1 ; dépendance au corpus pour tous les S, §5/I13).

## 16. Contre-exemples minimaux

```
CE1 (S2, §6.1)  : token present sur github+hackernews+youtube (sf=3) -> fortement suppresse
                  par S2, alors que c'est le signal cible de H3.
CE2 (I12/T16)   : padding du PARTENAIRE en mots deja presents dans le PIVOT fait croitre
                  la couverture-pivot ponderee de 0.83 a 1.00 -- ambigu selon la lecture.
CE3 (T18)       : partX/partY, memes contenus, classement RELATIF inverse entre
                  Univers A (score 0.031 vs 0.108) et Univers B (0.108 vs 0.031).
CE4 (T24 vs T27): copie partielle (Jaccard=0.33) SCORE PLUS BAS qu'une convergence
                  authentique (Jaccard=0.50) -- le recouvrement brut n'ordonne pas
                  correctement copie vs convergence.
CE5 (T26)       : Jaccard(A,C)=0.33 << Jaccard(A,B)=Jaccard(B,C)=0.60 dans une chaine
                  de reprise -- la transitivite d'une detection paire-a-paire n'est pas garantie.
CE6 (T30)       : la ponderation de specificite qui protege le score de convergence (I11)
                  amplifie exactement le dommage d'une syndication non detectee de contenu
                  specifique -- tension structurelle entre Probleme A et Probleme B.
```

## 17. Analyse des axes indépendants

```
Axe 1 -- specificite lexicale ("ce token est-il discriminant ?")
         couvert par S1-S4 ; ORTHOGONAL a l'axe 2 (I11, demontre §5)

Axe 2 -- independance de source ("ces documents sont-ils des voix independantes ?")
         couvert par origin/quorum (Phase 41C, B/D) ; NECESSAIRE mais non suffisant
         (Phase 41B) ; VULNERABLE a la syndication (Axe 5 doit le completer, §14 T29)

Axe 3 -- convergence lexicale ("partagent-ils une information mesurable ?")
         couvert par O_min/Jaccard/Dice/couverture-pivot ; NE distingue PAS a lui seul
         copie de convergence authentique (CE4)

Axe 4 -- taille du document ("le resultat est-il domine par la longueur ?")
         couvert par le choix architectural du denominateur (min() vs couverture-pivot
         vs union) ; resolu POUR le partenaire court par la couverture-pivot (S13),
         PAS resolu pour le pivot court par la seule couverture-pivot (necessite Jaccard/
         Dice, cf. Phase 41C S6.5, avec son propre cout)

Axe 5 -- detection de duplication/syndication ("ce contenu a-t-il deja ete vu ailleurs ?")
         couvert par Y1-Y4 ; NECESSAIRE pour completer l'Axe 2, PAS substituable par lui
         (CE demontre en Phase 41C T6b et confirme ici T22)
```

**Aucun axe ne se substitue a un autre.** Une future metrique devra
composer au moins les axes 2, 3, 4 et 5 explicitement -- l'axe 1 restant
un modificateur de magnitude sur l'axe 3, jamais une preuve d'independance.

## 18. Hypothèses et limites

### Ce qui peut être démontré mathématiquement
```
- O_min sature a 1.0 pour tout partenaire entierement contenu dans le pivot,
  quelle que soit sa taille (S12, preuve generale au-dela de n=1)
- la couverture-pivot croit lineairement et sans saturation avec la taille
  du partenaire (S13)
- S2 est en tension logique directe avec l'objectif de detection cross-
  plateforme de H3 (S6.1)
- un chevauchement pondere sur un token generique reste toujours inferieur
  a un chevauchement egal en compte brut sur un token rare, sous S1/S2/S3
  (I11, ratio 2.50x mesure)
- le bourrage du partenaire en mots absents du pivot ne peut jamais
  augmenter O_min, Jaccard ou la couverture-pivot (I12 corrige)
```

### Ce qui nécessite une hypothèse
```
- origin comme approximation de source independante (H1-H3, Phase 41B,
  non re-demontre ici, seulement reutilise)
- qu'une reformulation lexicale partielle constitue une syndication plutot
  qu'une simple similitude de sujet (I16, I18 -- jamais tranchable par le
  seul lexique)
- que le corpus de reference choisi pour la specificite (S1-S3) est
  representatif du domaine reel de collecte (I13, demontre sensible)
- qu'un ordre temporel entre documents approx ime une relation de
  dependance causale (Y4)
```

### Ce qui ne peut pas être conclu avec ces mécanismes
```
- l'independance epistemique reelle de deux sources (Phase 41B, rappele)
- la verite d'une information partagee
- la causalite reelle de publication (qui a copie qui) au-dela d'un ordre
  temporel compatible
- l'identite reelle d'une source primaire commune non creditee (cas F,
  Phase 41B)
```

## 19. Paramètres non résolus

```
STRUCTURELS (necessaires par construction, valeur non fixee) :
  - denominateur de reference pour la convergence (min() vs couverture-pivot
    vs union) -- chaque choix a des consequences demontrees, aucun n'est
    strictement dominant (Phase 41C S6.5, ici S12-13)
  - traitement de origin=⊥ (exclusion retenue ici comme choix explicite,
    pas comme propriete automatique -- I19)

EMPIRIQUES (a calibrer sur un corpus DISJOINT de tout futur GOLD H3) :
  - tau_dup (seuil de detection de copie, Y2) -- demontre sensible (T23
    non detecte a 0.8, T24 non plus, mais T24 est une copie reelle)
  - seuils de S4 (classification generique/intermediaire/specifique)
  - min_shared, k_min, tau_rel (herites de la Phase 41C, toujours ouverts)

METHODOLOGIQUES :
  - corpus de reference U pour le calcul de df/sf/of -- FIGE avant toute
    evaluation (I13), mais sa composition exacte reste a definir
  - moment de gel des frequences (avant ou apres collecte du benchmark)
  - politique face a origin=⊥ (exclusion, categorie separee, blocage --
    trois options nommees, aucune choisie, Phase 41B S12 deja citee)
```

**Aucun paramètre empirique n'a été calibré sur le GOLD ou sur les
résultats de la Phase 40.**

## 20. Mécanismes éliminés structurellement

```
- S2 (inverse-source frequency) SEUL, pour un usage direct de suppression
  lexicale dans une future metrique H3 -- contradiction logique demontree
  avec l'objectif de detection cross-plateforme (S6.1, CE1). Reste
  utilisable pour d'AUTRES usages (ex: diagnostic de diversite de
  plateforme), mais pas comme poids de specificite primaire.
- Y2 seul avec un seuil UNIQUE et fixe, pour separer copie partielle de
  convergence authentique -- contre-exemple direct (CE4 : T24 score plus
  bas que T27 alors que T24 est une copie). Aucun seuil unique de Jaccard/
  Dice/O_min ne peut resoudre cette inversion par construction.
- Y1/Y2/Y3 seuls, pour detecter une reformulation a intersection lexicale
  nulle (T25) -- limite architecturale identique a T7, pas une faiblesse
  de conception reparable dans le cadre lexical pur.
```

## 21. Mécanismes restant admissibles

```
- S1 (IDF) et S3 (inverse-origin frequency), sous reserve d'un corpus de
  reference suffisamment grand et representatif (demontre necessaire,
  I12/I13) -- admissibles, non selectionnes.
- Architecture "couverture du pivot" (denominateur fixe = |W(pivot)|),
  deja implicite dans les Candidates B/D de la Phase 41C -- resout
  structurellement I20 (S13), admissible sans reserve sur cet axe precis.
- Y1 (egalite exacte) et Y4 (graphe de dependance temporelle), comme
  COMPLEMENT necessaire (jamais suffisant seul) au comptage par origine --
  admissibles en composition, pas en remplacement.
- Composition couverture-pivot + ponderation de specificite (T31/T32) :
  seule combinaison testee ici qui distingue correctement un partenaire
  court generique d'un partenaire court specifique, la ou O_min seul les
  confond tous deux a 1.0000.
```

## 22. Ce qui n'est PAS décidé

```
- Aucune formule finale de ponderation de specificite (S1 vs S3 vs une
  combinaison) n'est choisie.
- Aucun seuil (tau_dup, tau_rel, min_shared, k_min, seuils S4) n'est fixe.
- Aucune methode de resolution de la tension Probleme A / Probleme B (T30,
  CE6) n'est proposee.
- Aucune combinaison complete des trois axes (specificite, syndication,
  partenaire court) n'a ete construite ni testee comme un systeme unique
  (T35, laisse explicitement ouvert).
- Le traitement definitif de origin=⊥ reste un choix a faire, pas une
  conclusion de cette phase.
```

## 23. Intégrité finale

```
git status --short (apres travaux) : identique a l'etat avant travaux --
                                     6 fichiers Phase 38 preexistants, INCHANGES
Fichiers de production modifies ?   NON
GOLD ouvert ?                       NON
Benchmark experimental execute ?    NON
Phase 40 relancee ?                 NON
Metrique adoptee ?                  NON
Seuil empirique calibre ?           NON
```

## 24. Conclusion

Trois axes ont été spécifiés et testés, chacun révélant à la fois des
mécanismes structurellement éliminables et des mécanismes admissibles,
mais **aucune combinaison complète et cohérente des trois n'a été
construite**. Le résultat le plus important n'est pas une pondération ou
un seuil -- c'est la mise au jour de **tensions réelles entre les
solutions de chaque problème pris séparément** (S6.1 : S2 contredit
l'objectif de H3 ; T30 : la spécificité qui protège la convergence
amplifie la syndication non détectée) -- des interactions qu'aucune des
Phases 41A-41C n'avait anticipées parce qu'elles n'avaient jamais testé
plus d'un axe à la fois.

## 25. Statut final

```
SPECIFICATION_COMPLETE
```
