# Phase 35 — Pré-enregistrement, gelé AVANT tout calcul sur A/B/C

## Ce qui a été retrouvé, et ce qui ne l'a pas été

**Retrouvé** (`phase34_cycle_closure.md:105-110`) :
- sélection des candidats sans GOLD
- `θ_O_agg` **gelé sur la seule contrainte de non-régression des TP**
- groupe de sanité obligatoire, testé explicitement
- point de vigilance : le thème A est plus bruité que B et C, ne pas les traiter comme équivalents

**Non retrouvé** : la Partie 2 de la Phase 33 **n'a jamais été écrite**. Ses
en-têtes s'arrêtent à l'Étape 3 de la Partie 1, et le rapport déclare trois fois
« Partie 2 non exécutée ». La formule `O_agg` n'est définie nulle part
(3 occurrences dans le dépôt, toutes la désignant comme inexistante ou future).

Le propriétaire du projet, consulté, a laissé les deux choix ouverts à ma
décision. Ils sont donc fixés ici, en clair, avant toute mesure.

## 1. Formule d'agrégation — GELÉE

```
Phase 32 (gelé)  O      = |W(court) ∩ W(autre)|          / |W(court)|
Phase 35         O_agg  = |W(pivot) ∩ ⋃W(partenaires)|   / |W(pivot)|
```

Généralisation directe : « l'autre document » devient « la réunion de la
famille ». Une seule variable change. **Propriété vérifiable : avec un seul
partenaire, `O_agg` se réduit exactement à `O`.**

Les deux alternatives sont écartées pour raison structurelle, pas empirique :
la *moyenne* des `O` par paire ne peut pas franchir un seuil que chaque paire
échoue à franchir ; le *maximum* est identique à la baseline paire-à-paire et
rendrait le test vide par construction.

## 2. Seuil — DÉRIVÉ, non choisi

La règle imposée est « gelé sur la seule contrainte de non-régression des TP ».
`θ_O` avait été calibré en Phase 32 comme la valeur la plus haute encore
compatible avec 9/9 TP. Puisque `O_agg ≡ O` pour une famille d'un seul
partenaire, la contrainte de non-régression des TP donne :

```
θ_O_agg = θ_O = 0.2528735632
```

**Aucun degré de liberté.** Le seuil n'est pas ajusté sur les candidats A/B/C,
il est hérité. Sa validité sera vérifiée numériquement, pas supposée.

## 3. Critère de décision — TRANSPOSÉ VERBATIM DE H2

```
H2 (Phase 32) : falsifiée si  corrigés < 50 %  OU  TP régressés > 20 %  OU  sanité > 15 %
H3 (Phase 35) : falsifiée si  récupérés < 50 % OU  TP régressés > 20 %  OU  sanité > 15 %
```

Aucun seuil inventé. La clôture de la Phase 34 demande « exactement le même
formalisme déjà validé méthodologiquement ».

**Population de récupération** : les familles dont **aucun** partenaire ne
franchit `θ_O` individuellement (Niveau A en échec). Une famille déjà détectée
au Niveau A n'a rien à récupérer et n'entre pas au dénominateur.

## 4. Règle de rapport — reprise de la Phase 33, pas un nouveau critère

Si le résultat est porté par **une seule famille**, le verdict est
`ARTEFACT_PIVOT` et non `H3 CONFIRMÉE` — définition identique à celle employée
en Phase 33, et point de vigilance explicite de la clôture 34.

## 5. Groupe de sanité — DÉFINI ICI

Le risque propre à l'agrégation est mécanique : plus la famille est grande, plus
`⋃W(partenaires)` couvre de vocabulaire, donc plus `O_agg` monte — indépendamment
de tout rapprochement de sens.

```
Pour chaque pivot : famille de contrôle de MÊME TAILLE, composée de documents
tirés des AUTRES thèmes du corpus 34 (donc sans rapport thématique).
Faux positif = O_agg(pivot, famille de contrôle) >= θ_O_agg
```

Tirage déterministe (ordre du corpus), pas aléatoire, pour être reproductible.

## 6. Niveaux comparés

```
Niveau A (baseline) : pour chaque paire (pivot, partenaire_i), O >= θ_O ?
Niveau B (agrégation): O_agg(pivot, famille entière) >= θ_O_agg ?
```

Aucune autre variable ne change : mêmes documents, même normalisation, même
`content_words()`, même stemming, même seuil.

## 7. Sélection sans GOLD — vérifiée

Les trois familles proviennent de la Phase 34A, sélectionnées par critère
mécanique (≥4 mots de contenu partagés) puis contrôle de plausibilité par
lecture du titre. La méthode déclarée précise : « PAS une annotation GOLD
formelle : aucune détermination même-problème/problème-différent ». Aucun label
n'a servi à choisir les cas.

## 8. Ce qui est exclu de cette phase

Embeddings, LLM, IDF, traduction, reformulation, nouvelle fonction de
pertinence, nouveau seuil de production, modification du clustering,
modification de `agents/`.

---

**Gelé le 2026-09-07, avant exécution.** Aucune valeur ci-dessus ne sera
modifiée après lecture des résultats.
