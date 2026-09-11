# Phase 34, Partie B — Clôture du cycle diagnostique (Phases 29–34)

## 1. Rappel factuel, phase par phase

```
Phase 29  M1 (dilution par union) falsifié sur corpus indépendant.
          M2 (recouvrement lexical faible) répliqué. INTER_SOURCE_RECALL = 0/28.
Phase 30  28 cas inter-sources diagnostiqués : DILUTION 43%, LANGUE 25%,
          BRUIT_PLATEFORME 18%, VOCAB_DIFFERENT 14%. Ni l'option lexicale
          ni l'option sémantique ne couvre 61% des échecs (groupe L).
Phase 30bis  Les 6 paires SUPPORT hac-you douteuses sont FAUX_ECHEC_ANNOTATION
          (confiance haute). VOCAB_DIFFERENT retombe à 0% une fois corrigé.
Phase 31  H1 (pondération token IDF / masque) FALSIFIÉE : 0% de DILUTION
          corrigé, TP détruits (100% IDF, 56% masque). Mécanisme : sur un
          corpus dominé par des singletons, le vocabulaire non partagé a un
          IDF plus élevé que le vocabulaire partagé.
Phase 32  H2 (chevauchement asymétrique O) FALSIFIÉE sur 1 critère/3 : 19%
          de DILUTION corrigé (<50%), mais 0% de régression TP et 5.4% de
          sanité (<15%) — non destructrice.
Phase 33  Fragmentation confirmée pour le pivot Employee Onboarding
          (couverture individuelle max 30.5%, cumulée 62.7%) mais
          INOBSERVABLE ailleurs dans le corpus disponible (2 documents
          courts au total, dont 1 avec un seul partenaire). Verdict
          ARTEFACT_PIVOT. Partie 2 non exécutée.
Phase 34A Corpus élargi : 3 documents courts indépendants du pivot (revue de
          code, planification multi-fuseaux, notes de frais), chacun avec
          9 à 10 partenaires vérifiés. Cible atteinte.
```

## 2. Bilan des quatre leviers testés

| Levier | Phase | Verdict | Nature de l'échec |
|---|---|---|---|
| Lexical / Sémantique (Options 1/2) | 30 | Aucun ne couvre 61 % des échecs | — |
| Pondération token par token (H1) | 31 | **Falsifiée** | Destructrice (TP détruits : 100 % IDF, 56 % masque) |
| Forme du ratio (H2, `O`) | 32 | **Falsifiée** (1 critère/3) | Non destructrice (TP 0 %, sanité 5.4 %) |
| Agrégation familiale (H3) | 33 | **Non testée** | Bloquée par corpus insuffisant (`ARTEFACT_PIVOT`) |

Trois falsifications, zéro implémentation. Aucun de ces verdicts n'a été
obtenu en assouplissant un critère après lecture des résultats — chaque
phase a vérifié ce point explicitement dans son propre rapport.

## 3. Le constat transversal

**Formulé ici pour la première fois explicitement, bien qu'observable dans
chaque phase individuelle** : sur cinq phases consécutives (29 à 33), aucune
question de généralisation n'a été tranchée avec plus de 1 à 3 points de
données indépendants.

```
Phase 30  3 documents pivots couvrent 52 % des 28 cas inter-sources.
Phase 32  1 seul pivot porte 15 des 16 cas DILUTION (94 %).
Phase 33  2 documents courts au total dans tout le corpus DILUTION,
          dont 1 seul avec plusieurs partenaires.
```

Ce n'est pas un défaut de méthode expérimentale — chaque phase a appliqué des
critères de falsification pré-enregistrés et des contrôles de biais
rigoureux. C'est une **propriété du corpus** : 71 documents collectés sur 3
plateformes, avec deux thèmes (onboarding, support) qui ont capté une
majorité de résultats concentrés sur quelques documents pivots. Aucune
formule de score, aussi bien conçue soit-elle, ne peut être jugée générale à
partir d'un point de données.

La Phase 34A a été conçue précisément pour combler ce point faible avant
d'aller plus loin — pas pour retester une hypothèse déjà fermée.

## 4. Ce qui reste non résolu

- **`BRUIT_PLATEFORME`** (18 %, 5 cas de la matrice de Phase 30) : jamais
  investigué en profondeur. Contrairement à DILUTION, aucune hypothèse de
  correction n'a été formulée ni testée pour ce mécanisme.
- **Doute résiduel sur l'annotation de la Phase 32** : deux cas du groupe de
  sanité (« Support bus routes » / « Product review roadmap: tickets »)
  partagent un vocabulaire de billetterie/réservation qui n'est peut-être
  pas entièrement fortuit, alors qu'ils sont classés comme problèmes GitHub
  distincts par construction du GOLD. Le taux de sanité de 5.4 % pourrait
  inclure des artefacts d'annotation, pas uniquement des faux positifs
  mécaniques.
- **H3 n'est pas falsifiée** — contrairement à H1 et H2, elle est
  seulement **non testable** avec le corpus qui existait jusqu'à la Phase 33.
  La Phase 34A change cette situation (voir §5).

## 5. État du corpus élargi

```
3 documents courts indépendants du pivot Employee Onboarding
  A — revue de code            : 10 partenaires vérifiés (signal bruité)
  B — planification multi-fuseaux : 9 partenaires vérifiés (signal net,
                                     recouvrement 16-31 mots, supérieur
                                     au pivot original)
  C — notes de frais            : 9 partenaires vérifiés (signal net)
```

Ces trois familles, plus le pivot Employee Onboarding et Auxx.ai déjà
connus, offrent désormais **5 candidats indépendants** pour un futur test de
généralisation — contre 1 seul exploitable avant cette phase. Versionnés
avec empreintes SHA-256 dans `benchmark/phase30bis_corpus/`.

## 6. Recommandation conditionnelle

**La cible de la Partie A est atteinte.** En conséquence, la recommandation
est :

> Reprendre le protocole de la Phase 33 Partie 2 (H3 : agrégation
> familiale), avec exactement le même formalisme déjà validé
> méthodologiquement — sélection des candidats sans GOLD, seuil `θ_O_agg`
> gelé sur la seule contrainte de non-régression des TP, groupe de sanité
> obligatoire testé explicitement — appliqué cette fois sur les 5 candidats
> désormais disponibles plutôt que sur 1 seul.

Point de vigilance à porter dans le protocole de cette phase future,
puisqu'il est déjà visible dans les données collectées : le thème A (revue
de code) a un signal mécaniquement plus bruité que B et C. Un futur test ne
devrait pas traiter les 3 nouveaux thèmes comme équivalents sans le
mentionner — B et C sont structurellement plus proches d'une réplication
propre du mécanisme de fragmentation, A teste plutôt sa robustesse en
présence de bruit.

**Cette recommandation est conditionnelle et non engagée.** Aucune phase
suivante n'est ouverte par ce rapport ; elle nécessite une décision séparée,
comme toutes les phases de ce cycle.

## 7. Statut de production

```
PRODUCTION_CHANGED     = false   (aucune phase du cycle 29-34)
THRESHOLD_CHANGED      = false   (MIN_RELEVANCE=0.12, MIN_SHARED_CONTENT_WORDS=2
                                  inchangés ; θ_O et θ_O_agg n'existent que
                                  dans les harnais de test, jamais en production)
TESTS_CHANGED          = false
STOPWORDS_CHANGED      = false
CLUSTERING_CHANGED     = false
SEMANTIC_BACKEND_ADDED = false
DEPENDENCIES_CHANGED   = false
```

58 empreintes SHA-256 (`agents/*.py`, `agents/collectors/*.py`,
`run_pipeline.py`, `api/*.py`, `tests/*.py`) vérifiées identiques à chaque
phase du cycle, de la Phase 29 à la Phase 34, sans exception.

## Ce que ce cycle a établi, au-delà des verdicts individuels

Six phases pour fermer trois hypothèses de correction du score de pertinence
sans en valider aucune, et pour découvrir — pas supposer — que le corpus
disponible ne permettait de trancher aucune généralisation. C'est un résultat
utile en soi : il évite d'investir dans une architecture d'agrégation ou de
pondération sur la base d'un seul document, et il documente précisément quel
type de matière serait nécessaire pour aller plus loin. La discipline
d'arrêt — falsifier plutôt que confirmer, geler les seuils avant lecture,
refuser de forcer un verdict à 1 point de données — est ce qui a permis de le
voir plutôt que de le manquer.

**STOP.**
