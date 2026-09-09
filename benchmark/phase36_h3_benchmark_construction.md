# Phase 36 — Construction et validation d'un benchmark H3

## VERDICT

```
H3_BENCHMARK_V1 = BENCHMARK INSUFFISANT
PHASE_37 = NON LANCÉE
PRODUCTION_CHANGED = FALSE
```

Deux raisons indépendantes, l'une combinatoire, l'autre empirique. Chacune
suffit seule. Aucune donnée n'a été inventée pour atteindre un effectif cible.

---

## 1. READINESS CHECK

```
GOLD accessible mais masquable          : NON  (voir §2)
population brute identifiable sans GOLD : OUI  (phase34_theme_of.json — 45/33/31)
baseline lexical disponible             : OUI  (content_words + O de la Phase 32)
θ_O déjà défini                         : OUI  (0.2528735632, gelé Phase 32)
méthode de constitution des familles    : NON  (définie ici, §3)
données multi-sources disponibles       : OUI  (github, hackernews, youtube)
mécanisme de versionnage disponible     : OUI  (benchmark/phase30bis_corpus/ + SHA-256)
production protégée                     : OUI  (vérifié, §7)
```

## 2. Le GOLD n'est masquable dans aucun corpus — et la substitution retenue

| Corpus | GOLD existant | Signal de regroupement indépendant du GOLD |
|---|---|---|
| Phase 29 — 67 docs | **OUI**, 2211 paires | **NON** — `p29_families.json` *est* le produit de l'annotation |
| Phase 31 — 71 docs | OUI (dérivé) | NON — même origine |
| Phase 34 — 109 docs | **NON** — « PAS une annotation GOLD formelle » | **OUI** — thème issu des requêtes de collecte |

Réutiliser les familles de la Phase 29 comme candidates serait une fuite de
GOLD : elles ont été définies **en lisant les documents pour produire le GOLD**.

**Déviation déclarée au §9 du protocole.** Le §9 demande de *révéler* le GOLD
après le gel, ce qui suppose qu'il préexiste. J'ai fait l'inverse : travaillé sur
le corpus 34, gelé la liste, **puis produit** le GOLD par lecture. Ce montage
rend la fuite impossible par construction — les étiquettes n'existaient pas au
moment de la sélection. Limite non levée : l'annotateur reste moi, et je connais
l'hypothèse testée.

## 3. Règle de sélection — gelée avant toute lecture

```
Signal            : thème A/B/C (métadonnée de requête, GOLD-free)
Filtre structurel : >= 3 documents, >= 2 plateformes
Filtre P2         : AUCUNE paire de la famille n'atteint θ_O
Énumération       : par thème, couverture déterministe en ensembles
                    mutuellement non-détectables, parcours par ordre d'id
Aucun pivot choisi. Aucune contrainte de mots partagés (celle de la Phase 34
— « >= 4 mots de contenu partagés » — est abandonnée : elle présuppose le
signal que H3 doit précisément récupérer).
```

Artefacts gelés le 2026-09-07 :

```
4241a90e6f18268639021fb0479f2a65a2b385c83235cd1fabd7729610924143  h3_benchmark_v1_candidates.json
6382e2a3d1fadf55c0f501b9b448413a71f332a5a7154b9de711ab61cc763776  phase34_corpus.json
c3def5b27f21580c8357589c467ccbf3a822bd742193e60f219037f8a9d11d0f  phase34_theme_of.json
```

13 familles, 84 documents. Aucun titre n'avait été lu à cet instant.

## 4. Première raison — l'espace candidat est hors de portée de l'annotation

Métadonnées réellement présentes dans les 109 documents :

```
id, url, title, text, platform, source, origin, date, content_status(45/109)
query / search_query / keyword / tags / topic : TOUTES ABSENTES
```

Le thème est le **seul** signal de regroupement indépendant du GOLD, et sa
granularité est de 31 à 45 documents — très loin d'une « famille décrivant un
même problème ». Toute granularité plus fine doit donc être construite.

Familles candidates de taille 3, multi-plateformes, toutes paires sous θ_O :

| thème | docs | C(n,3) | candidates |
|---|---:|---:|---:|
| A | 45 | 14 190 | 2 803 |
| B | 33 | 5 456 | 2 229 |
| C | 31 | 4 495 | 2 144 |
| **total** | | | **7 176** |

```
capacité d'annotation par lecture : ~40 familles (ordre de grandeur)
facteur de réduction nécessaire   : x179
réduction non circulaire dispo.   : AUCUNE
```

Toute réduction fondée sur la similarité lexicale trierait les candidates selon
le signal même que H3 doit récupérer. La seule réduction non circulaire
disponible est celle du §3 — qui sélectionne par **dis**similarité, donc sans
présupposer le signal. Elle a été appliquée, et mesurée ci-dessous.

## 5. Seconde raison — l'annotation post-gel ne laisse pas de population

Annotation P1 (« ces documents décrivent-ils le **même problème**, et pas
seulement le même domaine ? »), lecture des 84 titres, familles gelées :

| Famille | thème | n | P1 | Motif de rejet |
|---|---|---:|---|---|
| F09 | B | 4 | **RETENUE** | convergence réelle : trouver un créneau commun entre fuseaux (free/busy overlap + 3 how-to de planification inter-fuseaux) |
| F10 | B | 4 | rejetée | un document (`CalendarHero`) est un nom de dépôt nu, sans énoncé de problème : le même-problème est indécidable |
| F02 | A | 3 | rejetée | moteur de workflow de design vs revue de code |
| F08 | B | 3 | rejetée | bots d'enregistrement de réunion vs affichage de fuseaux vs conseils génériques |
| F05 | A | 4 | rejetée | bug de documentation + « code lisible » ≠ culture de revue |
| F04 | A | 6 | rejetée | contient « améliorer ses compétences dans un mauvais poste » |
| F12 | C | 6 | rejetée | même **domaine** (notes de frais), problèmes distincts : bug d'affichage vs déductions fiscales |
| F13 | C | 6 | rejetée | idem — domaine commun, problèmes distincts |
| F07 | B | 7 | rejetée | nettoyage de fichiers temporaires + pilote commercial UAE |
| F03 | A | 8 | rejetée | contient une **offre d'emploi** et une question de tarification de support |
| F01 | A | 10 | rejetée | VAE tiling CUDA, CLI scientifique, bug ExternalIVR |
| F11 | C | 10 | rejetée | correctif de schéma JSON mêlé aux notes de frais |
| F06 | B | 13 | rejetée | graphe de connaissances, filtre de saillance, messagerie vidéo |

```
familles gelées      : 13
survivantes P1       : 1   (F09)
taux de survie       : 8 %
```

**Une seule famille survivante est déjà disqualifiante sans nouveau critère.**
Le §4 du pré-enregistrement de la Phase 35, gelé avant la Phase 36, énonce : si
le résultat repose sur une seule famille, le verdict est `ARTEFACT_PIVOT` et non
`H3 CONFIRMÉE`. Un benchmark à une famille ne peut donc, par une règle déjà
écrite, produire autre chose qu'un artefact.

Régularité observée, à valeur d'explication et non de preuve : **le taux de
rejet croît avec la taille**. Les familles de 6 à 13 documents sont des agrégats
thématiques, pas des convergences. C'est mécaniquement attendu — maximiser la
non-détectabilité revient à sélectionner les documents qui partagent le moins,
donc en premier lieu ceux qui n'ont réellement rien en commun.

## 6. Un troisième obstacle, indépendant des deux premiers

Les familles produites font 3 à 13 documents. La Phase 35 a été falsifiée sur le
critère de sanité à **100 % de faux positifs**, précisément parce que
`⋃W(partenaires)` croît avec la taille et fait monter `O_agg` sans aucun
rapprochement de sens. Un benchmark à tailles hétérogènes reconduirait ce
confondant. Je ne le corrige pas : borner la taille par le haut après avoir vu
les résultats serait de l'ajustement, exactement ce que le pré-enregistrement
interdit.

## 7. Ce qui n'a pas été fait

```
H3 non exécutée · aucune agrégation testée · aucun seuil recherché
O_agg non calculé · aucun embedding · agents/ inchangé
```

`git status` sur `agents/`, `run_pipeline.py`, `run_collectors.py`,
`api_main.py`, `memory/`, `tests/` : **aucune entrée**.

*Écart de procédure signalé* : l'empreinte de référence des 58 fichiers de
production avait été relevée dans `/tmp/p36_before.sha`, fichier disparu entre
deux exécutions. J'ai substitué une vérification par `git status`, qui porte sur
l'arbre entier plutôt que sur une liste que j'avais moi-même choisie.

## 8. Ce qui manquerait pour un benchmark valide

Le manque n'est pas dans le benchmark, il est **en amont, dans la collecte** :
aucun document ne conserve la requête qui l'a ramené. Avec cette provenance, les
familles candidates seraient définies par une métadonnée d'entrée — ni lexicale,
ni annotée — à une granularité de quelques documents au lieu de quarante, et le
§9 du protocole serait applicable tel quel.

C'est une modification des collecteurs, hors du périmètre de la Phase 36. Elle
est énoncée ici comme prérequis, pas implémentée.

## 9. Limites de cette conclusion

- `BENCHMARK INSUFFISANT` porte sur **ce corpus et cette règle de sélection**.
  Ce n'est pas une falsification de H3 : H3 reste **non testée**.
- L'annotation P1 s'appuie sur les titres. Une lecture des textes intégraux
  pourrait déplacer une ou deux décisions ; elle ne peut pas faire passer 1
  survivante à un effectif exploitable.
- La règle du §3 est une couverture gloutonne déterministe, pas l'énumération
  exhaustive des ensembles non-détectables maximaux. Une autre couverture
  donnerait d'autres familles — la mesure du §4 montre que le problème d'échelle
  resterait identique.
- Un seul annotateur, connaissant l'hypothèse.

---

**Arrêt.** La Phase 37 n'est pas lancée.
