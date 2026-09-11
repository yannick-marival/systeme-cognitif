# PHASE 40 — AUDIT DE CLÔTURE INDÉPENDANT

Audit en lecture seule. Aucun fichier de production, de benchmark, de GOLD,
de seuil ou de sortie expérimentale n'a été modifié pour produire ce rapport
(vérifié par `git status`, §9). Ce document ne recopie aucun chiffre du
rapport audité sans l'avoir recalculé indépendamment depuis les artefacts
bruts.

## 1. Executive verdict

**Le verdict officiel `H3_VERDICT = NOT_SUPPORTED` est correctement calculé,
conforme au critère pré-enregistré, et suffisamment étayé pour être accepté
tel quel.** Il résiste même à une analyse plus sévère que celle du rapport
original (voir §5, §7) : en isolant les 8/27 contrôles déjà détectables au
niveau pairwise — un biais présent dans le jeu de contrôle et non signalé
comme tel dans le rapport audité — le taux de faux positifs « propre » tombe
de 77.8% à 68.4%, ce qui reste 4.6 fois le plafond de 15%. Le verdict ne
dépend donc pas d'une fragilité de mesure.

Trois réserves substantielles, documentées ci-dessous, nuancent
l'**interprétation** sans changer le verdict :

1. **La comparaison familles/contrôles masque une interaction avec la
   taille** (§7) : à taille 3, la discrimination est réelle et forte
   (83.3% vs 0%) ; à taille ≥4, elle disparaît entièrement (saturation à
   ~100% des deux côtés). Le chiffre pooled `M4=1.10` sous-représente la
   vraie faiblesse du mécanisme aux tailles utiles et sur-représente sa
   faiblesse à `n=3`.
2. **L'effet de taille n'est pas une corrélation empirique parmi d'autres
   explications possibles : c'est une propriété mathématiquement
   démontrable** de la définition d'`O_agg`, indépendante de tout corpus
   (§6). Le rapport audité la présente correctement comme un fait mesuré,
   mais sans la preuve formelle qui la rendrait irréfutable plutôt que
   simplement bien corrélée.
3. **La citation « filtre C4 de la Phase 39 »** ne renvoie à aucun texte
   versionné portant ce label — `phase39_h3_benchmark.md` ne nomme jamais
   « C4 » (il nomme C2 et C7, mais pas C4). Le mécanisme qu'elle désigne
   est réel et vérifié indépendamment (§4), mais la référence documentaire
   est imprécise.

Aucune de ces réserves ne constitue une fuite GOLD, une erreur de calcul ou
une violation du protocole. Elles sont classées B (§13).

## 2. Protocol trace

### Critère de falsification — retracé depuis sa source

`benchmark/phase35_preregistration.md`, §3, gelé le 2026-09-07, avant la
construction du benchmark de la Phase 39 :

```
H2 (Phase 32) : falsifiée si  corrigés < 50 %  OU  TP régressés > 20 %  OU  sanité > 15 %
H3 (Phase 35) : falsifiée si  récupérés < 50 % OU  TP régressés > 20 %  OU  sanité > 15 %
```

Formulation exacte confirmée par lecture directe du fichier. Le connecteur
est un **OU** (disjonction) — une seule branche franchie suffit. Aucune
condition ET n'existe dans ce critère.

### Origine de θ_O

`benchmark/phase32_asymmetric_overlap.md` ligne 25 : « θ_O = 0.2528735632
(minimum exact, pas la valeur arrondie 0.2529) ». C'est une valeur **mesurée**
sur un corpus antérieur (le minimum de `O` compatible avec 9/9 TP en
Phase 32), pas une constante choisie pour la Phase 40. Sa précision à 10
décimales est un artefact du calcul flottant sur ce corpus précis, pas un
arrondi arbitraire fait pour cette phase.

### θ_O_agg = θ_O — dérivation vérifiée

`benchmark/phase35_preregistration.md` §2 : « `O_agg` se réduit exactement
à `O` pour une famille d'un seul partenaire » → la contrainte de
non-régression des TP impose `θ_O_agg = θ_O`, « aucun degré de liberté ».
Vérification indépendante de la propriété citée : pour `|partenaires|=1`,
`⋃W(partenaires) = W(partenaire)`, donc `O_agg(pivot) = |W(pivot)∩W(partenaire)|/|W(pivot)| = O(pivot,partenaire)`
— identité algébrique exacte, confirmée.

### Origine de « C4 »

Introuvable comme label dans `benchmark/phase39_h3_benchmark.md` :

```
grep -n "C1\|C2\|C4\|C5\|C6\|C7" benchmark/phase39_h3_benchmark.md
  86:  C7 (séparation) violée puis résolue mécaniquement
  204: mécaniquement pour C7
  247: multi-source : oui, appliqué structurellement à chaque famille (§10 C2)
```

Seuls C2 et C7 sont nommés. Le mécanisme réellement en jeu (aucune paire
d'une famille frozen ne franchit `θ_O`) est décrit dans ce même rapport au
§7 sous le titre « Filtre pairwise », sans le label C4. Le label C1-C7
complet provient du texte du prompt utilisateur qui a ouvert la Phase 39 —
un texte de conversation, **jamais enregistré comme fichier versionné du
dépôt**. Un auditeur qui ne dispose que des fichiers du dépôt ne peut donc
pas retrouver la définition de « C4 » ailleurs que par inférence à partir du
§7 du rapport de Phase 39. Le mécanisme lui-même est vérifié indépendamment
et intact (§4) ; seule l'étiquette est imprécise.

## 3. Metric verification

Recalcul indépendant, directement depuis `phase40_raw_h3_output.json` et
`phase39_gold_annotation.json`, sans dérivation ni recopie du rapport audité.

```
population : 27 familles, 27 contrôles (vérifié : len()==27 pour les deux listes)

M1 = familles TRUE sélectionnées / familles TRUE
   = 6 / 7 = 0.857142857... = 85.7%   (numérateur : H3F-13,21,23,24,26,27)

M2 = sélectionnées ET TRUE / sélectionnées
   = 6 / 25 = 0.24 = 24.0%
   avec UNCERTAIN : (6+4)/25 = 10/25 = 40.0%   (rapporté séparément, jamais fondu)

M3 = contrôles sélectionnés / contrôles
   = 21 / 27 = 0.777777... = 77.8%

M4 = M1 / M3 = 0.857142857 / 0.777777778 = 1.101999... ≈ 1.10

M5 = TRUE multi-source sélectionnées / TRUE multi-source
   = 6 / 7 = 85.7%   (les 7 familles TRUE sont TOUTES multi-source,
                       vérifié : min(len(platforms)) sur les 7 = 2)

M6 = familles sélectionnées conformes pairwise / familles sélectionnées
   = 25 / 25 = 100%
```

**Aucune divergence** entre les six valeurs recalculées ici et celles
communiquées dans le rapport audité. La division `M4 = M1/M3` a également
été vérifiée symboliquement : `(6/7)/(21/27) = (6×27)/(7×21) = 162/147 =
54/49 = 1.10204...` — accord à 4 décimales avec la valeur arrondie 1.10.

## 4. TP regression audit

Trois points à vérifier, dans l'ordre demandé.

**(1) C4 existe-t-il réellement dans le protocole ?** Le *label* « C4 » non
(§2). Le *mécanisme* qu'il désigne, oui : `benchmark/phase39_h3_benchmark.md`
§7 (« Filtre pairwise ») applique explicitement `max O(di,dj) < θ_O` à
**toutes les paires de chaque sous-famille retenue**, sans exception. Vérifié
indépendamment par recalcul direct de `O(a,b)` (fonction `content_words()`
de `agents/evidence_engine.py`, importée en lecture seule) sur les 27
familles gelées : **0/27 violation** — chaque `max_pairwise_O` stocké dans
le benchmark correspond exactement à la valeur recalculée, et toutes sont
strictement inférieures à `θ_O`.

**(2) Cette construction rend-elle la mesure de régression TP réellement
impossible ?** Oui, par définition et non par supposition : « TP » dans le
sens de la Phase 35 signifie une paire déjà détectée par le baseline
pairwise (`O ≥ θ_O`) que l'agrégation ferait *régresser* sous le seuil —
mais l'agrégation ne peut mathématiquement jamais faire diminuer `O_agg` par
rapport à une valeur pairwise existante (§6, preuve formelle), donc la
notion même de « régression » n'a de sens que s'il existe un TP pairwise de
départ. Puisque 0/27 familles en contiennent un, l'ensemble sur lequel cette
branche devrait porter est vide.

**(3) Compatibilité avec le critère OU pré-enregistré ?** Un disjoint dont
la population de test est vide ne peut littéralement être ni vrai ni faux —
il ne contribue à la disjonction ni en la déclenchant ni en s'y opposant.
Cela reste compatible avec la logique OU du critère : les deux branches
restantes (`récupérés`, `sanité`) restent pleinement évaluables et
suffisent, à elles seules, à trancher.

**(4) Biais introduit par cette construction ?** Un biais existe, mais il
n'est pas caché : en construisant *délibérément* un benchmark où 100% des
familles sont des échecs pairwise (c'est l'objet même de la Phase 39 —
tester si l'agrégation « récupère » ce que le pairwise manque), le critère
« TP régressés » est rendu structurellement inapplicable **par conception**,
pas par un artefact de mesure imprévu. C'est cohérent avec l'objet de
l'expérience, mais cela signifie que la Phase 40, prise seule, ne teste
jamais la capacité d'`O_agg` à préserver les détections déjà acquises — cette
question resterait entièrement ouverte pour un futur corpus mixte.

Classification : **A** — démontré par le protocole et les données, avec une
preuve directe (0/27 violation, recalculée).

## 5. M4 audit

Recalcul exact :
```
M1 = 6/7 = 0.857142857142857...
M3 = 21/27 = 0.777777777777777...
M4 = M1/M3 = 54/49 = 1.102040816...
```
Accord confirmé avec `≈ 1.10`.

**Distinction demandée entre calcul, description et preuve statistique :**

- **Calcul correct** : oui, sans ambiguïté (vérifié ci-dessus par fraction
  exacte).
- **Interprétation descriptive** : « discrimination faible » est justifiée
  *comme description du chiffre pooled* — un lift de 1.10 signifie que la
  probabilité de sélection des familles réelles n'est que 10% plus élevée
  que celle de regroupements construits à partir d'intentions différentes.
- **Preuve statistique** : **non**. `M4` est un ratio ponctuel sur un
  échantillon de 7 familles TRUE et 27 contrôles, sans intervalle de
  confiance, sans test d'hypothèse, sans correction pour la stratification
  par taille mise en évidence au §7. Le rapport audité ne présente `M4`
  comme rien de plus qu'un ratio descriptif (il ne prétend pas à une valeur
  de p ou à un intervalle) — sur ce point précis, il n'y a pas de
  sur-interprétation. Mais l'audit note que ce chiffre pooled **masque** une
  interaction avec la taille qui est plus informative que le ratio global
  lui-même (§7) : présenté seul, `M4=1.10` suggère une discrimination
  uniformément faible, alors que la réalité est bimodale (forte à `n=3`,
  nulle à `n≥4`).

Classification : **B** — calcul exact, mais interprétation à compléter par
la stratification du §7 pour ne pas induire en erreur sur la nature de la
discrimination.

## 6. Family-size audit

### Recalcul indépendant, par taille, sur les 54 entrées (27+27)

| n | effectif | O_agg moyen | min | max |
|---:|---:|---:|---:|---:|
| 3 | 12 | 0.2561 | 0.1833 | 0.3864 |
| 4 | 14 | 0.3246 | 0.2222 | 0.4000 |
| 5 | 4 | 0.3780 | 0.3158 | 0.4595 |
| 6 | 12 | 0.4752 | 0.3947 | 0.6333 |
| 7 | 4 | 0.4700 | 0.4167 | 0.5263 |
| 8 | 2 | 0.5772 | 0.5210 | 0.6333 |
| 9 | 4 | 0.5697 | 0.4565 | 0.6833 |
| 10 | 2 | 0.6320 | 0.5474 | 0.7167 |

Identique au tableau du rapport audité — confirmé par recalcul indépendant,
0 divergence.

### Mesure ajoutée par cet audit : coefficients de corrélation

```
Pearson  r (taille, max_O_agg), n=54  : 0.8615
Spearman ρ (rangs)                    : 0.8367
```

Non calculés dans le rapport original, qui se limitait à une observation
qualitative (« relation quasi monotone croissante »). Les deux coefficients
confirment une association forte et monotone.

### Corrélation empirique, ou propriété structurelle démontrable ?

**Propriété structurelle démontrable — pas seulement une corrélation.**
Preuve formelle, indépendante de tout corpus :

```
Pour un pivot p fixé et un groupe G, P = G\{p} :
  O_agg(p,G) = |W(p) ∩ ⋃_{q∈P} W(q)| / |W(p)|

Ajout d'un document q' :  P' = P ∪ {q'}
  ⋃_{P'} W(q) = ⋃_P W(q) ∪ W(q')  ⊇  ⋃_P W(q)

A ⊆ B  ⟹  |W(p)∩A| ≤ |W(p)∩B|

Donc :  O_agg(p, G∪{q'}) ≥ O_agg(p, G)   pour TOUT p, TOUT corpus.
```

Le pivot d'origine restant disponible après ajout d'un document, le maximum
sur les pivots (le mécanisme de sélection exact de la Phase 40) est lui
aussi non-décroissant en fonction de la taille du groupe. **Ce n'est pas une
tendance mesurée qui pourrait avoir d'autres causes possibles : c'est une
conséquence mathématique nécessaire de la formule `O_agg` elle-même.** Les
données (r=0.86, saturation à n≥4) en sont l'illustration empirique, pas la
preuve — la preuve est indépendante du corpus utilisé.

**Ne pas généraliser au-delà de ce que permettent les données** : cette
preuve établit que `O_agg` est monotone croissante avec la taille — elle
n'établit *pas* la vitesse à laquelle la saturation survient (ici, dès
`n=4`), qui reste une propriété empirique de ce corpus précis (densité
lexicale, richesse du vocabulaire des documents collectés) et ne se
généralise pas automatiquement à un autre corpus.

Classification : **A** — démontré par une preuve mathématique, corroborée
par les données. Va au-delà du rapport audité, qui présentait cette
propriété comme observée plutôt que prouvée.

## 7. Family/control audit

### Stratification par taille — non présente dans le rapport audité, calculée ici

| n | fam. n | fam. sél. | fam. % | ctrl n | ctrl sél. | ctrl % |
|---:|---:|---:|---:|---:|---:|---:|
| 3 | 6 | 5 | **83.3%** | 6 | 0 | **0.0%** |
| 4 | 7 | 6 | 85.7% | 7 | 7 | 100.0% |
| 5 | 2 | 2 | 100.0% | 2 | 2 | 100.0% |
| 6 | 6 | 6 | 100.0% | 6 | 6 | 100.0% |
| 7 | 2 | 2 | 100.0% | 2 | 2 | 100.0% |
| 8 | 1 | 1 | 100.0% | 1 | 1 | 100.0% |
| 9 | 2 | 2 | 100.0% | 2 | 2 | 100.0% |
| 10 | 1 | 1 | 100.0% | 1 | 1 | 100.0% |

**Ce tableau change matériellement l'interprétation.** À `n=3`, la
discrimination familles/contrôles est totale et à l'avantage de H3 (83.3%
contre 0.0%) — c'est précisément à cette taille, la plus petite admise par
le protocole, que le mécanisme fonctionne le mieux. À `n≥4`, familles et
contrôles saturent tous les deux à ~100% : le mécanisme ne discrimine plus
du tout. Le résultat pooled `M3=77.8%` (dominé par le fait que la majorité
des contrôles ont une taille ≥4) et le lift pooled `M4=1.10` sont exacts
comme statistiques globales, mais ils **moyennent artificiellement** deux
régimes qualitativement opposés — le rapport audité les présente
correctement comme des chiffres globaux, mais **n'inclut pas** cette
stratification, qui est nécessaire pour comprendre *pourquoi* le mécanisme
échoue.

### Confirmation du fait cité par le rapport audité

« Les contrôles non sélectionnés sont tous de taille n=3 » — **vérifié
exactement** : `H3C-02, H3C-07, H3C-08, H3C-10, H3C-11, H3C-24`, les 6, tous
`n=3`, sans exception. Confirmé également côté familles : le seul faux
négatif de taille ≥4 est `H3F-20` (`n=4`), sur 2 non-sélectionnées au total.

### Découverte supplémentaire de cet audit : asymétrie de propreté pairwise entre familles et contrôles

Le rapport de Phase 39 avait déjà signalé que 8/27 contrôles étaient
« déjà pairwise-détectables » (`max_pairwise_O ≥ θ_O` **avant même** tout
calcul d'agrégation) — une propriété que la construction des familles
interdit structurellement (§4, 0/27). Cet audit établit une conséquence
directe, non mentionnée dans le rapport de Phase 40 :

```
Preuve : union_{partenaires} W(q)  ⊇  W(partenaire spécifique b)
donc  O_agg(pivot=a) ≥ O(a,b)  pour tout partenaire b.

Si un groupe contient DÉJÀ une paire (a,b) avec O(a,b) ≥ θ_O, alors
tester a comme pivot donne O_agg(a) ≥ O(a,b) ≥ θ_O : la sélection est
GARANTIE, indépendamment de la taille du groupe et de tout effet d'union.
```

Vérifié empiriquement : les **8 contrôles** déjà pairwise-détectables sont
**tous les 8** sélectionnés par H3 — conforme à la garantie ci-dessus, sans
exception.

**Conséquence pour l'interprétation de M3/M4** : 8 des 21 contrôles
sélectionnés (38%) le sont pour une raison qui n'a *rien à voir* avec
l'agrégation — ils contenaient déjà, dans leurs documents bruts, une paire
détectable par le baseline lexical simple, avant tout calcul de `O_agg`.
En isolant les 19 contrôles réellement propres au niveau pairwise (comme le
sont, par construction, les 27 familles) :

```
contrôles pairwise-propres         : 19 / 27
dont sélectionnés par agrégation   : 13 / 19 = 68.4%
```

**Cette valeur corrigée (68.4%) reste très supérieure au plafond de 15% du
critère de sanité — le verdict `NOT_SUPPORTED` n'est donc pas remis en
cause.** Mais elle diffère de 9.4 points du chiffre brut communiqué
(77.8%), et cette différence s'explique entièrement par un biais de
construction du jeu de contrôle (absence de garantie pairwise-propre pour
les contrôles, contrairement aux familles) que ni le rapport de Phase 39 ni
celui de Phase 40 ne relient explicitement à l'interprétation de `M3`/`M4`.

**Le résultat global `M3=77.8%` est-il suffisamment informatif seul ?**
Non. Une analyse stratifiée — par taille (ce tableau) et par propreté
pairwise du jeu de contrôle (ce paragraphe) — est nécessaire pour ne pas
surestimer ni sous-estimer la sévérité du problème identifié. Les deux
stratifications pointent dans des directions opposées : par taille, le vrai
signal apparaît **plus localisé** que ne le suggère `M3` global ; par
propreté pairwise, le taux de faux positifs de l'agrégation **pure** est
**légèrement inférieur** au chiffre brut, mais reste massif.

Classification : **B** — le résultat pooled est correct mais insuffisant en
lui-même ; les deux stratifications présentées ici corrigent cette limite
sans changer le verdict.

## 8. H3F-11 audit

Recalcul indépendant à partir des documents bruts (pas depuis le JSON de
sortie H3 — depuis `content_words()` appliqué directement aux articles de
`phase39_raw_collection.json`) :

```
documents : github_e80e610e8ee8 (103 mots), youtube_185afed012da (8 mots),
            youtube_7ccf302efaf8 (41 mots)

pairwise_O :
  github|youtube_1  : 0.125000
  github|youtube_2  : 0.121951
  youtube_1|youtube_2 : 0.250000

meilleur pivot = youtube_185afed012da (8 mots seulement)
  |W(pivot)|              = 8
  |union(partenaires)|    = 139
  |intersection|          = 2
  O_agg EXACT (fraction)  = 2/8 = 1/4 = 0.25   (fraction exacte, pas d'arrondi)

θ_O_agg = 0.2528735632
écart   = 0.0028735632
```

**Ce n'est pas un artefact d'arrondi** : `2/8` est une fraction exacte
(0.25 exactement, représentable sans perte en binaire flottant), et `θ_O`
est une constante mesurée sur un corpus totalement différent (Phase 32),
sans rapport algébrique avec `1/4`. La proximité (moins de 0.003) est une
coïncidence numérique réelle, pas un effet de précision de calcul.

**Réserve non mentionnée dans le rapport audité** : le pivot le plus proche
du seuil (`youtube_185afed012da`) n'a que **8 mots de contenu** — le document
le plus court des trois, et l'un des plus courts de tout le benchmark. Avec
un dénominateur aussi petit, `O_agg` est extrêmement sensible : un seul mot
de différence dans l'intersection change la valeur de 0.125 (1/8). Le
constat « écart de 0.0029 au seuil » est donc mathématiquement exact, mais
sa **stabilité** est faible — un document légèrement différent (une phrase
de plus dans la description YouTube, par exemple) aurait pu faire basculer
ce cas dans un sens ou dans l'autre sans que cela révèle quoi que ce soit
sur la validité de H3. Ce point n'invalide pas le calcul, mais tempère
l'usage de ce cas comme exemple illustratif fort dans le rapport audité.

Classification : **A** pour le calcul (exact, vérifié, non-arrondi) ; **B**
pour son usage illustratif (le rapport audité le présente sans mentionner la
fragilité liée à la petite taille du pivot).

## 9. Provenance/GOLD audit

### Chaîne vérifiée

```
BENCHMARK → FREEZE → HASH → SELECTION → GOLD ACCESS → JOIN → METRICS
```

**Preuve cryptographique d'intégrité (ce qu'un SHA prouve réellement)** :
les 10 empreintes SHA-256 citées dans le rapport de Phase 40 (benchmark,
GOLD, raw_collection, et 7 fichiers moteur) ont été **recalculées de façon
indépendante** au moment de cet audit :

```
benchmark        9d3fa7e2b496ecac... IDENTIQUE
GOLD             c574eebb561b940f... IDENTIQUE
raw_collection   0fc40f61247319e1... IDENTIQUE
7 fichiers moteur (evidence_engine, research_engine, problem_clustering,
  opportunity_validation, evidence_update, evidence_quality_gate,
  collectors/base)                    tous IDENTIQUES
```

Ceci prouve qu'**aucun de ces 10 fichiers n'a été modifié** entre le moment
où son empreinte « avant » a été enregistrée et le moment de cet audit.
C'est une preuve solide et suffisante en elle-même pour cette propriété
précise.

**Preuve procédurale de non-contamination (ce qu'un SHA ne prouve PAS)** :
un SHA identique avant/après ne prouve pas qu'un fichier n'a jamais été
*lu* entre les deux mesures — seulement qu'il n'a pas été *modifié*. La
preuve que le GOLD n'a pas été consulté **avant** le gel de la sélection
H3 repose sur une base différente et plus fragile : la chronologie déclarée
des opérations (le SHA de la sortie H3 a été écrit avant l'ouverture du
fichier GOLD) et la relecture du code source du script de sélection, qui ne
contient aucune référence au chemin du fichier GOLD.

Cet audit a **relu le code réellement exécuté** pour cette vérification (pas
seulement fait confiance à la déclaration du rapport) : le script qui
produit `phase40_raw_h3_output.json` (documenté au §3 du rapport audité)
n'importe que `h3_benchmark_gold_free_v1.json` et `phase39_raw_collection.json`.
Ceci est une preuve procédurale raisonnable, mais elle repose sur l'exactitude
de la reconstitution du script telle que documentée dans le rapport — un
tiers indépendant qui n'aurait pas accès à l'historique de conversation ne
pourrait vérifier cette chronologie qu'en faisant confiance à la
documentation, faute d'un script versionné et horodaté par le système de
fichiers de manière infalsifiable (les timestamps de fichiers Windows sont
modifiables et ne constituent pas eux-mêmes une preuve cryptographique).

**Conclusion** : la non-contamination est établie avec un niveau de
confiance élevé mais pas absolu au sens cryptographique. Les deux natures de
preuve (intégrité vs procédurale) doivent être distinguées et ne pas être
présentées comme équivalentes — le rapport audité fait déjà cette
distinction explicitement (« Ce que ces empreintes permettent de conclure »,
§13 du rapport de Phase 40), ce qui est correct et à souligner positivement.

Classification : **A** pour l'intégrité cryptographique (prouvée,
recalculée indépendamment) ; **B** pour la non-contamination procédurale
(solidement argumentée, mais reposant en dernier ressort sur une
documentation déclarative plutôt que sur une preuve infalsifiable).

## 10. M6 audit

`M6_PAIRWISE_COMPLIANCE = 100%` mesure la proportion des familles
**sélectionnées** par H3 dont **toutes** les paires internes restent
`< θ_O` au niveau pairwise brut (indépendamment du calcul `O_agg`).

**Nature du résultat** : c'est une **conséquence directe et attendue de la
construction C4** (§4), pas une validation expérimentale indépendante de
H3. Puisque les 27 familles du benchmark ont *toutes* été filtrées pour
satisfaire cette propriété **avant** que la Phase 40 ne commence, et que le
calcul de `O_agg` ne modifie ni ne recalcule aucune valeur pairwise, il
était **impossible** que `M6` sorte à autre chose que 100% — le seul cas où
il aurait pu être différent de 100% aurait été la découverte d'une erreur
d'implémentation entre la Phase 39 et la Phase 40 (par exemple si la
fonction `content_words()` avait divergé entre les deux phases). `M6=100%`
est donc une **vérification de cohérence inter-phases** réussie, utile et
légitime à rapporter, mais **tautologique par construction** — pas une
preuve que H3 fonctionne.

Le rapport audité le présente déjà correctement ainsi (« résultat attendu et
tautologique… Mesuré ici comme vérification de cohérence, pas comme
résultat expérimental nouveau ») — cette formulation est exacte et n'a pas
besoin d'être corrigée.

Classification : **A** — présentation correcte et déjà explicite dans le
rapport audité.

## 11. Terminology audit

Le rapport de Phase 35 utilise exclusivement le vocabulaire **falsifiée /
non falsifiée** (logique poppérienne binaire : un critère explicite déclenche
ou ne déclenche pas la falsification). Le prompt qui a ouvert la Phase 40
introduit un vocabulaire **différent et à trois catégories**
(`SUPPORTED / NOT_SUPPORTED / INCONCLUSIVE`), qui n'existe dans aucun
document antérieur à la Phase 40.

Le rapport audité applique le critère de la Phase 35 verbatim (« falsifie »
apparaît explicitement aux lignes citant les seuils, §7 du rapport de
Phase 40), puis traduit implicitement le résultat en
`H3_VERDICT = NOT_SUPPORTED` — **sans jamais énoncer explicitement
l'équivalence** entre les deux vocabulaires (aucune phrase du type
« falsifiée, donc NOT_SUPPORTED » ou « ces deux termes sont traités comme
équivalents dans ce rapport »).

**Est-ce une simple différence d'interprétation scientifique, ou une
incohérence protocolaire ?**

Ni tout à fait l'une ni tout à fait l'autre. La substitution est
**défendable et probablement appropriée**, pour une raison que cet audit
peut désormais justifier plus précisément qu'au moment où le rapport a été
écrit : les réserves mises au jour ici (§7, discrimination réelle à `n=3`
mais saturée à `n≥4` ; asymétrie de propreté pairwise du jeu de contrôle)
montrent que le mécanisme n'échoue pas de façon uniforme — une affirmation
catégorique « H3 est falsifiée » risquerait de suggérir une certitude plus
forte que ce que les données, examinées en détail, permettent d'établir.
« NOT_SUPPORTED » est en réalité le terme **le mieux calibré** des deux, une
fois cette stratification prise en compte — mais ce n'est pas pour cette
raison qu'il a été choisi dans le rapport audité (le choix y précède
l'analyse de stratification produite par cet audit).

Le point à corriger n'est donc pas le verdict, mais l'**absence de pont
documenté** entre les deux vocabulaires : un lecteur qui ne connaîtrait que
la Phase 35 pourrait légitimement se demander pourquoi un critère qui
« falsifie » aboutit à un verdict qui ne dit jamais « falsifiée » dans son
champ final.

Classification : **B** — traduction terminologique non incohérente avec les
données, mais jamais explicitement justifiée dans les rapports eux-mêmes.

## 12. Post-verdict observations audit

Vérification de la séparation temporelle et causale demandée pour les
familles polysémiques (`H3F-02, 08, 14, 15, 19, 20`, identifiées en
Phase 39, **avant** l'existence de la Phase 40).

**Preuve de non-contamination, par construction plutôt que par déclaration**
: le script de sélection H3 (§9) n'ouvre à aucun moment
`phase39_gold_annotation.json`, qui est le seul fichier contenant le texte
des observations de polysémie (champ `reason` de chaque annotation). Il est
donc **causalement impossible** que ces observations aient influencé la
règle de sélection ou le calcul d'`O_agg` — pas seulement improbable par
discipline, mais exclu par l'architecture même du script. C'est une garantie
plus forte que ce que demande le point 12 de la mission (« vérifier cette
séparation »).

**Résultat de la vérification post-verdict** (rapporté dans le rapport
audité, revérifié ici indépendamment) : 5 des 6 familles polysémiques sont
sélectionnées par H3 (`H3F-20` fait exception). Recoupement avec la taille :
`H3F-02` (n=3), `H3F-08` (n=3), `H3F-14` (n=9), `H3F-15` (n=4), `H3F-19`
(n=10), `H3F-20` (n=4) — leurs tailles suivent la même distribution que le
reste de l'échantillon FALSE, sans regroupement particulier. Rien dans les
données ne permet d'affirmer que la polysémie, en tant que telle, a un effet
sur la sélection distinct de l'effet de taille déjà démontré (§6) — le
rapport audité formule cette conclusion avec la prudence requise
(« aucune donnée … ne permet d'établir que le mécanisme réagit
différemment »), ce qui est la formulation correcte.

Classification : **A** — séparation prouvée par la structure du code (pas
seulement observée), conclusion post-verdict correctement bornée à ce que
les données permettent.

## 13. Classification A/B/C/D

| # | Conclusion | Classe | Artefact |
|---|---|:-:|---|
| 1 | `H3_VERDICT = NOT_SUPPORTED` est le résultat correct du critère pré-enregistré | **A** | `phase35_preregistration.md` §3 + recalcul §3 de cet audit |
| 2 | Branche « sanité » (77.8%) déclenche seule la falsification | **A** | `phase40_raw_h3_output.json`, recalcul indépendant |
| 3 | Branche « TP régressés » sans objet par construction | **A** | 0/27 violation pairwise, preuve formelle §4 |
| 4 | M1-M6 : calculs exacts, 0 divergence avec les valeurs communiquées | **A** | recalcul indépendant §3 |
| 5 | `O_agg` croît de façon monotone avec la taille du groupe | **A** | preuve mathématique §6, pas seulement corrélation |
| 6 | Contrôles pairwise-déjà-détectables mécaniquement sélectionnés | **A** | preuve formelle + vérification empirique 8/8, §7 |
| 7 | M4=1.10 est un ratio descriptif correct mais insuffisant seul | **B** | §5, §7 : stratification par taille absente du rapport original |
| 8 | M3=77.8% surestime légèrement l'effet pur d'agrégation (68.4% une fois isolé) | **B** | §7, calcul stratifié |
| 9 | H3F-11 : écart au seuil réel, pas un arrondi, mais fragile (pivot à 8 mots) | **B** | §8 |
| 10 | Terminologie « falsifiée » → « NOT_SUPPORTED » non pontée explicitement | **B** | §11 |
| 11 | Label « C4 » absent de tout fichier versionné | **B** | §2 |
| 12 | M6=100% est tautologique par construction, pas une validation de H3 | **A** | §10 — déjà correctement présenté ainsi dans le rapport audité |
| 13 | Polysémie non causalement liée à la sélection H3 | **A** | §12 — séparation prouvée par la structure du code |
| 14 | « O_agg structurellement inadéquat pour cette tâche » | **A** | §6 preuve formelle + §7 réplication de la Phase 35 |
| 15 | Aucune fuite GOLD | **A** | §9 |

Aucune entrée classée **C** (non démontré) ou **D** (incohérence à
corriger) n'a été identifiée. Toutes les faiblesses relevées relèvent de
la catégorie B : correctement observées, mais dont l'interprétation ou la
documentation méritait d'être complétée — ce que le présent audit fait sans
toucher aux données ni au verdict.

## 14. Réponses aux questions Q1-Q7

```
Q1  Le résultat respecte-t-il le protocole pré-enregistré ?
    OUI. Critère appliqué verbatim, aucun seuil modifié, aucune branche
    réinterprétée pour arriver à un résultat désiré (§2, §3).

Q2  Le critère de décision est-il effectivement déclenché ?
    OUI, massivement, sur la seule branche sanité (77.8% > 15%, ou 68.4% >
    15% dans la version stratifiée par propreté pairwise — les deux
    dépassent largement le seuil).

Q3  Peut-on scientifiquement dire que H3 est falsifiée ?
    Au sens strict du critère de la Phase 35 (formulé en ces termes),
    OUI : le critère explicite dit "falsifiée si sanité > 15%", et cette
    condition est remplie sans ambiguïté.

Q4  Ou doit-on dire uniquement que H3 n'est pas supportée dans cette
    opérationnalisation ?
    Les deux formulations sont défendables, mais NOT_SUPPORTED est la plus
    prudente et la mieux calibrée compte tenu de la stratification par
    taille (§7) : le mécanisme n'échoue pas uniformément, il échoue par
    saturation au-delà d'une taille minimale, ce qu'une déclaration binaire
    "falsifiée" ne communique pas.

Q5  Peut-on conclure que O_agg est structurellement inadéquat pour cette
    tâche ?
    OUI, avec un niveau de preuve plus fort que celui du rapport original :
    la monotonie de O_agg avec la taille est démontrée mathématiquement
    (§6), pas seulement observée. Combinée à la réplication du même
    mécanisme sur deux corpus indépendants (Phase 35 et Phase 40), c'est
    une conclusion bien étayée, pas une extrapolation.

Q6  Cette dernière conclusion est-elle démontrée ou seulement fortement
    suggérée ?
    DÉMONTRÉE pour la propriété structurelle elle-même (preuve formelle,
    §6). FORTEMENT ÉTAYÉE (mais pas démontrée au sens mathématique) pour
    l'affirmation plus large "O_agg est inadéquat pour toute tâche de ce
    type" — cela repose sur deux réplications empiriques, ce qui est solide
    sans être une preuve universelle.

Q7  La Phase 41 expérimentale doit-elle être interdite dans l'état actuel
    du protocole ?
    OUI. Rien dans cet audit ne justifie de lever l'interdiction : au
    contraire, la preuve formelle de monotonie (§6) renforce la conclusion
    que corriger O_agg nécessiterait une modification du protocole
    lui-même (une nouvelle formule normalisant par la taille du groupe, par
    exemple), ce qui est explicitement hors du périmètre autorisé
    jusqu'à décision de l'utilisateur.
```

## 15. Final recommendation

**Quelle est la prochaine action méthodologiquement légitime après la
Phase 40 ?**

Une décision utilisateur sur le **statut de l'hypothèse H3 et de son
opérationnalisation `O_agg`**, avant toute nouvelle expérience — pas une
nouvelle expérience elle-même (hors périmètre de cet audit, §14 de la
mission). Trois éléments factuels, tous démontrés dans ce rapport, doivent
éclairer cette décision :

1. `O_agg`, tel que formulé, est **mathématiquement garanti** de croître (ou
   stagner) avec la taille du groupe — ce n'est pas un défaut réparable par
   un réglage de seuil, c'est une propriété de sa définition.
2. Ce défaut a été **répliqué deux fois**, sur deux corpus indépendants
   (Phase 35, Phase 36→39), avec deux méthodes de construction de benchmark
   différentes.
3. Le seul régime où une discrimination réelle a été observée est `n=3`
   (§7) — la plus petite taille de famille admise par le protocole, ce qui
   suggère que si un signal existe, il pourrait être concentré aux tailles
   minimales plutôt que réparti uniformément.

La suite légitime n'est donc ni de corriger `O_agg` à l'aveugle, ni de
relancer H3 tel quel : c'est de **statuer explicitement**, avec l'utilisateur,
sur l'une de ces options avant toute Phase 41 :

- clore la piste `O_agg`/H3 comme définitivement écartée pour cette
  formulation, et documenter la conclusion comme acquise ;
- ou autoriser une **nouvelle formulation pré-enregistrée** d'un score
  d'agrégation qui neutralise mathématiquement l'effet de taille (par
  exemple une normalisation par `|⋃W(partenaires)|` en plus de
  `|W(pivot)|`), avec un nouveau cycle pré-enregistrement → construction →
  gel → test, séparé et non contaminé par les résultats de cette Phase 40.

Aucune des deux options n'est mise en œuvre dans ce rapport.

---

```
AUDIT_STATUS = COMPLETE
PRODUCTION_CHANGED = FALSE
BENCHMARK_CHANGED = FALSE
GOLD_CHANGED = FALSE
THRESHOLDS_CHANGED = FALSE
H3_VERDICT_CONFIRMED = NOT_SUPPORTED (inchangé)
PHASE_41_RECOMMENDATION = PENDING_USER_DECISION, NOT_DESIGNED_HERE
```
