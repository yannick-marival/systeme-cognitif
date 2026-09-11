# PHASE 41D-A — AUDIT CHIRURGICAL DE LA PHASE 41D

Audit ciblé, en lecture seule sur la production. Le rapport original
`phase41d_specificity_syndication_specification.md` n'est **pas** écrasé
-- ce document est autonome et le complète. Deux erreurs de construction
ont été détectées et corrigées **pendant cet audit lui-même** (§5, §7) --
signalées explicitement, comme le veut la discipline établie depuis la
Phase 40.

## 1. Objet de l'audit

Vérifier si les conclusions de la Phase 41D sont réellement démontrées ou
seulement déclarées, en ciblant précisément : le nouvel invariant I21 sur
`S3`, la quantification de `T30`, et le nettoyage des statuts
méthodologiques (`T16`, `T17`, `T19`, `I11`, `I20`, matrice complète).
Aucune formule n'est sélectionnée. Aucun test H3 empirique n'est exécuté.

## 2. Intégrité expérimentale

```
git status --short (AVANT)  : 6 fichiers modifies (Phase 38, preexistants,
                               agents/collectors/*.py + base.py)
git status --short (APRES)  : identique -- voir S23
GOLD ouvert ?                NON (aucun script de cet audit ne reference
                               phase39_gold_annotation.json)
Phase 39 executee ?          NON
Phase 40 executee ?          NON
Univers utilises             tous synthetiques, construits pour cet audit
```

## 3. Rappel des conclusions Phase 41D auditées

```
- S1 et S3 restent admissibles (§8, Phase 41D)          -> RÉOUVERT ici (S6)
- Architecture "couverture du pivot" résout le partenaire
  court (I20)                                            -> REFORMULÉ (S14)
- T30 montre une tension spécificité/syndication,
  décrite qualitativement, non quantifiée                -> QUANTIFIÉ ici (S7-10)
- T16/T17 formulés en termes de "convergence légitime"    -> CORRIGÉS (S13)
- I11 : rare > générique, formulation à surveiller        -> CORRIGÉ (S15)
- T19 marqué PASS_WITH_ASSUMPTIONS sans démonstration
  dédiée                                                  -> RÉTROGRADÉ (S12)
```

## 4. I21 — Cross-origin convergence non-penalization

**Définition formelle**, ajoutée à la spécification de la Phase 41A :

> Une mesure de spécificité utilisée **directement** pour pondérer la
> convergence H3 ne doit pas diminuer la contribution d'un token
> simplement parce que ce token apparaît dans plusieurs origines
> distinctes, lorsque ces occurrences participent à une convergence
> inter-source légitime.

Motivation : `S3 = 1/of(t,U)` réduit littéralement le poids d'un token à
mesure qu'il est corroboré par plus d'origines -- exactement l'inverse de
ce qu'une convergence inter-source authentique devrait produire.

## 5. Test numérique S3

**Erreur de construction détectée et corrigée pendant cet audit.** Le
premier essai donnait au pivot un `origin=None` ; ses propres mots
`p1..p4` obtenaient alors `of(t,U)=0` (aucune origine ne les porte), donc
un poids `w_S3` nul par la clause de garde -- ce qui réduisait
artificiellement le dénominateur au seul poids de `r`, donnant
`OW=1.0000` **trivialement**, quel que soit `of(r)`. Corrigé en attribuant
une origine propre au pivot (`orig_PIVOT`), de sorte que `p1..p4` aient
`of=1` constant, indépendant de la configuration testée.

### Configurations

```
Config A : of(r,U)=1   w_S3(r)=1.0000
Config B : of(r,U)=2   w_S3(r)=0.5000
Config C : of(r,U)=3   w_S3(r)=0.3333
```
(identique à ce que demandait le prompt, §3 -- confirmé.)

### Trois niveaux d'observation, calculés séparément

**Niveau 1 -- poids du token seul** (ce que la définition littérale de
`S3` mesure) : décroît comme attendu (1.0 → 0.5 → 0.333).

**Niveau 2 -- contribution par paire pivot-partenaire** (architecture
Candidate A/C, et magnitude de D), pivot à 5 mots dont `r` :
```
of(r)=1 : poids_total_pivot=4.5000  OW=0.1111
of(r)=2 : poids_total_pivot=4.3333  OW=0.0769
of(r)=3 : poids_total_pivot=4.2500  OW=0.0588

variation of=1 -> of=3 : delta_absolu=-0.0523  delta_relatif=-47.1%
```

**Niveau 3 -- agrégation MOYENNE sur les partenaires couvrants**
(architecture réellement utilisée par la magnitude de Candidate D, 41C) :
identique au Niveau 2 -- **aucune compensation par le nombre d'origines**,
puisque la moyenne de valeurs identiques reste cette valeur.

**Niveau 4 -- agrégation SOMME sur les partenaires couvrants**
(mécanisme **hypothétique**, non retenu par aucune des cinq candidates de
la Phase 41C) :
```
of(r)=1 : somme=0.1111
of(r)=2 : somme=0.1538
of(r)=3 : somme=0.1765     (croissance : I21 SATISFAIT sous cette agrégation)
```

### Cause mathématique de la variation

`w_S3(t) = 1/of(t)`. Sous une agrégation **moyenne** (ou une évaluation
par paire isolée), le score d'un lien pivot-partenaire ne dépend que du
poids du token partagé **à cet instant précis**, jamais du nombre d'autres
occurrences indépendantes -- il n'existe aucun terme qui **multiplie** le
poids par le nombre d'origines corroborantes. Sous une agrégation
**somme**, ce produit apparaît implicitement (`of(t) × w_S3(t) = of(t) ×
1/of(t) = 1`, une identité algébrique exacte), ce qui neutralise
exactement la décroissance du poids et laisse place à une croissance nette
liée au nombre de partenaires additionnels.

**Le mécanisme n'est donc pas propre à `S3`.** N'importe quelle pondération
inversement proportionnelle à une fréquence de comptage (`S1` inclus,
puisque `df(t)=of(t)` dans un univers où chaque origine ne contribue qu'un
seul document, comme c'est le cas ici) produirait la même violation sous
agrégation moyenne. **Ce point n'a pas été testé formellement pour `S1`
dans cet audit** -- signalé comme extension nécessaire, pas comme conclusion
acquise, pour rester dans le périmètre chirurgical demandé.

## 6. Décision méthodologique sur S3

```
S3 = INADMISSIBLE_FOR_DIRECT_H3_WEIGHTING  (sous agregation moyenne/par-paire,
                                             le mecanisme REELLEMENT utilise
                                             par la magnitude de Candidate D)
S3 = ADMISSIBLE_AS_DIAGNOSTIC_ONLY          (le compte brut of(t) reste une
                                             information descriptive valide,
                                             ex: decomposition Invariant VIII --
                                             "ce token est atteste dans N origines")
```
**Justification mathématique, pas arbitraire** : démontré (§5, Niveau 2/3)
qu'une convergence inter-source authentique, passant de 1 à 3 origines
corroborantes sur le **même** token, voit son score **diminuer de 47.1%**
sous l'agrégation moyenne effectivement utilisée par les candidates de la
Phase 41C. Une pondération qui pénalise mathématiquement le signal que H3
cherche à détecter ne peut pas être qualifiée d'admissible pour un usage
direct de pondération, quelle que soit sa performance par ailleurs sur
`I10`/`I11`/`I12`.

**La conclusion « S1 et S3 restent admissibles » de la Phase 41D est donc
invalidée pour S3 dans son usage direct de pondération**, et doit être
reformulée : *S3 reste admissible uniquement comme signal diagnostique
séparé, jamais comme facteur multiplicatif direct du score de convergence
sous une agrégation de type moyenne.*

## 7. T30 — Quantification générique vs spécifique

**Deux constructions ont été testées, avec un résultat instructif sur
l'importance du mécanisme d'agrégation choisi.**

### Tentative 1 (rejetée, mais rapportée) -- agrégation moyenne sans porte

```
score_without_copy_generic  = 0.018182
score_with_copy_generic     = 0.017241
Delta_generic (moyenne)     = -0.000940   (LEGERE BAISSE, pas une hausse)

score_without_copy_specific = 0.195402
score_with_copy_specific    = 0.139344
Delta_specific (moyenne)    = -0.056058   (BAISSE plus marquee)
```
**Sous pure agrégation moyenne, sans mécanisme de porte, une duplication
n'amplifie PAS le score -- elle peut même le faire légèrement baisser**,
parce que la présence de la copie dans le corpus de référence augmente
`df`/`of` du token partagé, ce qui **dilue son propre poids** avant même
que l'effet de duplication ne soit mesuré. **Ce résultat est une instance
concrète, non anticipée, de contamination du corpus (T19)** -- voir §12.

### Reconstruction correcte -- le mécanisme réel d'impact est la porte (gate)

Une copie **identique** ne peut pas faire bouger une moyenne de valeurs
identiques (`mean(x,x)=x`) -- ce n'est donc pas là que la duplication agit.
L'effet réel, déjà identifié en Phase 41C (T6b), passe par le **gate** de
la Candidate D : fermé (`k=1`, score forcé à 0) avant la copie, ouvert
(`k=2`, score = magnitude) après.

```
T30-G (porte) : avant D=0.000000 (gate=0,k=1)  apres D=0.017241 (gate=1,k=2)
                Delta_generic = 0.017241

T30-S (porte) : avant D=0.000000 (gate=0,k=1)  apres D=0.139344 (gate=1,k=2)
                Delta_specific = 0.139344
```

## 8. Δ_generic

```
Delta_generic = 0.017241
```

## 9. Δ_specific

```
Delta_specific = 0.139344
```

## 10. Comparaison / amplification

```
Delta_specific > Delta_generic : VRAI (0.139344 > 0.017241)
Amplification = Delta_specific / Delta_generic = 8.0820
```
**La spécificité augmente quantitativement l'impact d'une syndication non
détectée, d'un facteur de 8.08×, dans ce scénario précis.** Ce résultat
est **spécifique au mécanisme de porte** (Candidate D) -- il ne se
manifeste pas sous une agrégation moyenne pure sans porte (§7, tentative
1, où l'effet est nul voire inverse). La quantification doit donc être
présentée avec cette dépendance explicite au mécanisme d'agrégation.

## 11. Audit des statuts T13-T35

Taxonomie normalisée : `PASS`, `PASS_WITH_ASSUMPTIONS`, `FAIL`,
`INCONCLUSIVE`, `NOT_TESTED`, `N/A`. `PASS_ASSUM` (utilisé dans le rapport
original) est **remplacé** partout par `PASS_WITH_ASSUMPTIONS` dans le
tableau normalisé du §16.

## 12. Correction T19

Le rapport original indiquait : *« Non isolé formellement ici -- observé
en passant... Risque signalé, non résolu »*, mais le classait
`PASS_WITH_ASSUMPTIONS` dans sa matrice -- **incohérent** : aucun test
dédié n'avait été exécuté.

```
T19 (Phase 41D, tel qu'origine)  = NOT_TESTED
```
Justification : le rapport original ne construit aucune paire de mesures
« avec le document évalué inclus dans son propre corpus de référence » vs
« exclu » -- seule une remarque qualitative existait.

**Fait nouveau, incident à cet audit** : la tentative 1 de T30 (§7) a
**involontairement** produit une instance concrète et mesurée du phénomène
T19 (la copie, présente dans `U`, dilue le poids du token qu'elle
partage, avant même que son effet de duplication propre soit isolé).
```
T19, tel qu'observé DANS CET AUDIT (pas dans la Phase 41D elle-même) = PASS_WITH_ASSUMPTIONS
  (hypothèse : le document évalué participe à son propre calcul de
  fréquence -- démontré produire un effet de dilution mesurable, -0.000940
  à -0.056058 selon la spécificité du token concerné)
```
Ces deux lignes sont maintenues **séparément** dans la matrice §16 : le
statut de la Phase 41D reste `NOT_TESTED` (fidélité historique au rapport
audité), le statut de cet audit est noté à part.

## 13. Correction T16/T17

**T16.** Formulation originale correcte dans ses grandes lignes mais
l'ambiguïté relevée par l'audit (§7.1 du rapport original) est confirmée
et durcie : le toy universe construit ne permet de conclure qu'une chose,
*« le comportement dépend entièrement de savoir si les tokens ajoutés
appartiennent déjà au vocabulaire du pivot »* -- reformulation validée,
aucune sur-interprétation supplémentaire trouvée au-delà de celle déjà
signalée.

**T17.** Le rapport original écrivait : *« croissance légitime dans son
principe »*. Reformulation exigée et appliquée :

> Le toy test T17 est **compatible avec** un scénario de convergence
> légitime (accumulation de tokens réellement distincts et spécifiques).
> Il ne **démontre pas** formellement la légitimité de cette convergence
> -- le protocole ne permet pas de distinguer, sur cette seule base, une
> accumulation de tokens spécifiques génuinement corroborants d'un simple
> recouvrement lexical construit pour ressembler à une convergence.
> `O_min` reste d'ailleurs saturé à 1.0000 pour toute la séquence testée
> (containment total), ce qui ne permet même pas d'observer une croissance
> -- l'exemple original ne rend visible ni la légitimité ni l'illégitimité,
> seulement l'absence de saturation différentielle.

## 14. Correction I20

Formulation originale (§13, Phase 41D) : *« l'architecture couverture du
pivot résout déjà structurellement ce problème »*. Trop forte.

**Reformulation exigée et appliquée :**

> I20 satisfait la propriété mathématique de non-saturation étudiée
> (`coverage = k/N`, croissance strictement linéaire, vérifiée jusqu'à
> `k=13`), **sans résoudre à elle seule la question de la suffisance
> épistémique d'un partenaire très court.** Qu'un partenaire d'un seul
> token doive ou non être compté comme une source corroborante reste
> entièrement dépendant de `min_shared`, `k_min`, du quorum, et du nombre
> d'origines distinctes déjà présentes -- aucun de ces éléments n'est
> déterminé par la seule propriété de non-saturation démontrée ici.

## 15. Correction I11

Formulation originale (§5, Phase 41D) déjà correcte sur le fond (« cela ne
signifie PAS qu'un token rare doit automatiquement être considéré comme
une preuve indépendante »), mais l'audit demande une garde supplémentaire,
ajoutée ici explicitement :

> I11 démontre qu'un mécanisme lexical attribue une contribution
> supérieure à un token rare par rapport à un token générique, à compte
> brut identique (facteur 2.50× mesuré). **Cela ne signifie ni que
> « rare = indépendant », ni que « rare = preuve plus fiable ».** Un token
> rare peut être informatif lexicalement tout en étant syndiqué, copié, ou
> issu d'une source primaire unique relayée sous plusieurs identités
> techniques (cas F, Phase 41B) -- et l'audit T30 (§10) montre précisément
> que cette rareté, une fois combinée à une syndication non détectée,
> **amplifie** le dommage plutôt qu'elle ne le prévient.

## 16. Matrice finale normalisée

| Test | Statut Phase 41D (original) | Statut normalisé (cet audit) | Justification de l'écart |
|---|---|---|---|
| T13 | PASS(S1/S3)/PASS_ASSUM(S2)/FAIL(S5) | inchangé, `PASS_ASSUM`→`PASS_WITH_ASSUMPTIONS` | renommage taxonomique seulement |
| T14 | PASS | PASS | confirmé |
| T15 | PASS | PASS | confirmé |
| T16 | PASS_ASSUM(§7.1) | **INCONCLUSIVE** | l'ambiguïté de construction rend le résultat non tranchable sans reconstruction (§13) |
| T17 | "légitime" (texte), non classé formellement | **INCONCLUSIVE** | `O_min` saturé, ne peut ni confirmer ni infirmer (§13) |
| T18 | FAIL(S5)/PASS_ASSUM(S1-S4) | PASS_WITH_ASSUMPTIONS (S1/S3/S4), FAIL(S5) | confirmé, aucun changement de fond |
| T19 | PASS_ASSUM (Phase 41D) | **NOT_TESTED** (Phase 41D) ; **PASS_WITH_ASSUMPTIONS** (observé incidemment dans cet audit, §12) | aucun test dédié n'existait dans le rapport original |
| T21 | PASS(Y1/Y2/Y3) | PASS | confirmé |
| T22 | PASS(Y1/Y2), PASS_ASSUM(Y4) | PASS(Y1/Y2), PASS_WITH_ASSUMPTIONS(Y4) | renommage seulement |
| T23 | FAIL(Y1/Y2/Y3) | FAIL | confirmé, seuil-dépendant documenté |
| T24 | FAIL | FAIL | confirmé, `CE4` (§17 rapport original) reste valide |
| T25 | FAIL | FAIL (limite architecturale) | confirmé |
| T26 | FAIL (A~C) | FAIL | confirmé, non-transitivité démontrée |
| T27 | PASS | PASS | confirmé |
| T28 | -- (pas de contradiction) | N/A (test qualitatif, pas de statut binaire applicable) | reclassé explicitement |
| T30 | tension qualitative, non quantifiée | **PASS_WITH_ASSUMPTIONS** | quantifié §7-10 ; dépend du mécanisme d'agrégation (porte vs moyenne) |
| I20 | "résout" (trop fort) | **PASS_WITH_ASSUMPTIONS** (non-saturation démontrée ; suffisance épistémique NON couverte) | reformulé §14 |
| I21 (nouveau) | -- | **S3 : FAIL sous agrégation moyenne ; PASS sous agrégation somme (hypothétique, non utilisée)** | §5-6, nouveau |

Les tests non explicitement révisés ci-dessus (`T1-T12` de la Phase 41C,
non repris dans ce périmètre chirurgical) conservent leur statut d'origine
-- non ré-audités ici, hors périmètre de la Phase 41D-A.

## 17. Conclusions strictement démontrées

```
- S3, sous agregation moyenne (le mecanisme reellement utilise par les
  candidates de la Phase 41C), viole I21 : -47.1% de score pour une
  convergence a 3 origines contre 1, a contenu partage identique.
- L'identite algebrique of(t) x (1/of(t)) = 1 explique EXACTEMENT pourquoi
  une agregation SOMME neutraliserait cette violation, alors qu'une
  agregation MOYENNE ne le peut pas -- preuve mathematique, pas observation.
- T30 : Delta_specific=0.139344, Delta_generic=0.017241, amplification=8.08x,
  mais UNIQUEMENT via le mecanisme de porte (gate) de Candidate D -- nul
  voire inverse sous moyenne pure sans porte (Delta_generic=-0.000940,
  Delta_specific=-0.056058).
- I20 demontre une non-saturation lineaire stricte (k/N) jusqu'a k=13,
  rien de plus.
- I11 : facteur de 2.50x mesure entre chevauchement specifique et generique
  a compte brut egal -- rien au-dela de cette mesure precise.
```

## 18. Conclusions non démontrées

```
- Que S1 souffre du meme defaut que S3 sous I21 -- PLAUSIBLE par l'identite
  df=of dans un univers a un document par origine, mais NON TESTE ici.
- Que la reformulation legitime (T17) constitue une preuve de convergence
  reelle -- le toy universe ne permet que la compatibilite, jamais la preuve.
- Que I20 resout la question de suffisance d'un partenaire court -- CORRIGE,
  ce n'etait jamais demontre, seulement suggere par une formulation trop forte.
- Que l'amplification 8.08x de T30 se generalise a d'autres seuils de k_min,
  d'autres tailles de corpus de reference, ou d'autres mecanismes
  d'agregation que le gate de Candidate D -- non teste au-dela du cas
  construit ici.
```

## 19. Points encore ouverts

```
- Statut de S1 vis-a-vis de I21, non teste dans cet audit (perimetre
  chirurgical limite a S3, comme demande).
- Aucune combinaison n'a ete proposee pour neutraliser la violation I21
  de S3 sans abandonner l'agregation moyenne (l'agregation somme, qui la
  neutralise, n'a jamais ete testee contre les autres invariants I10-I13,
  T1-T12 de la Phase 41C -- pourrait echouer ailleurs).
- La dependance du resultat T30 au choix precis de k_min=2 n'a pas ete
  exploree (k_min=3 ou plus donnerait un mecanisme de porte different).
- Le lien exact entre la dilution T19 (tentative 1, S7) et une politique
  de gel du corpus de reference (avant vs apres collecte) reste a
  specifier formellement, pas seulement illustre.
```

## 20. Décision finale de l'audit

Chaque point du critère de réussite (S19 du prompt) a été rempli :
I21 défini et testé numériquement (§4-5) ; S3 réévalué avec verdict motivé
mathématiquement (§6) ; T30 quantifié avec Δ exacts et amplification
calculée (§7-10) ; statuts normalisés sans utiliser `PASS_ASSUM` comme
catégorie non définie (§11, §16) ; T19 rétrogradé fidèlement à ce qui a
été réellement exécuté (§12) ; I20 limité à la non-saturation
mathématique (§14) ; T16/T17 corrigés pour ne plus surinterpréter les toy
universes (§13) ; aucune métrique sélectionnée, aucun paramètre calibré,
aucun test H3 empirique exécuté, GOLD strictement inaccessible (§2, §23).

```
PHASE_41D_A_STATUS = AUDIT_COMPLETE
```

Justification concise : les corrections demandées ont toutes été
appliquées avec preuve numérique reproductible, deux erreurs de
construction ont été détectées et corrigées pendant l'audit lui-même
(§5, §7) plutôt que dissimulées, et aucun blocage méthodologique
n'empêche de considérer la Phase 41D comme désormais propre **sous
réserve explicite** des points encore ouverts listés au §19 -- en
particulier l'extension non testée de I21 à S1, qui devra être traitée
avant qu'une conclusion générale sur « les pondérations de spécificité »
puisse être formulée.

## 21. Intégrité finale

```
git status --short (apres travaux) : identique a l'etat avant travaux --
                                     6 fichiers Phase 38 preexistants, INCHANGES
Fichiers de production modifies ?   NON
GOLD ouvert ?                       NON
Benchmark experimental execute ?    NON
Phase 39/40 relancees ?              NON
Metrique adoptee ?                  NON
Seuil/parametre calibre ?           NON (k_min=2 reutilise tel quel de la
                                     Phase 41C, non recalibre)
Nouvelle phase lancee automatiquement ? NON
```
