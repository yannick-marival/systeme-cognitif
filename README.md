# Systeme Cognitif — Evidence Engine (Phase 1-7)

Chasseur d'opportunites business automatise. La machine cherche, verifie et
structure ; l'humain decide. Voir le brief de cadrage pour la philosophie
complete du produit.

## Chaine actuelle (Phase 1)

```
memory/articles.json
        |
        v
Opportunity Engine   (agents/opportunity_engine.py)
  -> candidats "SIGNAL" (detection par mots-cles, PAS une preuve)
        |
        v
Problem Clustering    (agents/problem_clustering.py)
  -> regroupe les candidats qui parlent du meme probleme (mots de contenu
     partages, jamais les mots-cles generiques) au lieu d'evaluer chaque
     article isolement
        |
        v
Evidence Engine       (agents/evidence_engine.py)
  -> preuves structurees et tracables par cluster, dedupliquees par
     famille de source
        |
        v
Evidence Quality Gate (agents/evidence_quality_gate.py)
  -> statut + scores decomposables + raisons explicites, par cluster
     "y a-t-il ASSEZ de bonnes preuves ?"
        |
        v
Opportunity Validation (agents/opportunity_validation.py)
  -> "ces preuves decrivent-elles UN SEUL probleme, et lequel ?"
     verdict de coherence + formulation extractive du probleme
        |
        v
Business Analysis     (agents/business_analysis.py)
  -> dossier structure : FAITS / HYPOTHESES / INCONNUS, chaque
     affirmation tracee a sa source. Ne dit jamais "build this".
        |
        v
Experiment Validation (agents/experiment_validation.py)
  -> "que faut-il encore verifier avant experimentation ?"
     inconnues critiques + questions de validation priorisees
        |
        v
Opportunity Object    (agents/opportunity_object.py)
  -> objet normalise + explication humaine ("pourquoi cette opportunite ?")
```

Orchestration : `run_pipeline.py`. Lance la chaine complete sur
`memory/articles.json` et ecrit `memory/evidence.json`,
`memory/evidence_quality.json`, `memory/opportunities.json`.

## Lancer

```bash
pip install -r requirements.txt
python run_pipeline.py          # articles -> opportunites (memory/*.json)
uvicorn api.main:app --reload   # dashboard sur http://127.0.0.1:8000
pytest -q
```

L'API (`api/main.py`) ne fait que lire ce que `run_pipeline.py` a produit
dans `memory/*.json` -- elle ne relance jamais le pipeline elle-meme.
Endpoints : `GET /health`, `GET /stats`, `GET /opportunities`,
`GET /opportunities/{id}`, `GET /evidence/{id}`, et
`POST /opportunities/{id}/{validate|reject|investigate}` (le rejet exige
une raison, brief section 20). Les decisions humaines sont ecrites dans
`memory/decisions.json`, separement du statut calcule par le Quality
Gate -- `status` reste le jugement machine, `effective_status` est ce
que le dashboard affiche (la decision humaine si elle existe, sinon le
statut calcule). Le dashboard (`static/index.html`) est une page HTML/JS
simple sans build, servie par l'API elle-meme.

### Collecteurs (Phase 6)

```bash
python run_collectors.py            # ecrit/complete memory/collected_articles.json
python run_pipeline.py --input memory/collected_articles.json
```

`agents/collectors/` : chaque source est un module independant avec une
seule fonction `collect(**kwargs) -> list[dict]`, qui normalise ses
resultats via `agents/collectors/base.py` (id deterministe, forme
d'article identique a celle des fixtures). `run_collectors.py` orchestre
les sources declarees dans `SOURCES`, dedupliquer par id, et **n'ecrit
jamais dans `memory/articles.json`** (la fixture testee reste stable) --
tout va dans `memory/collected_articles.json`. Une source qui echoue est
loguee et n'interrompt pas les autres.

Sources implementees, sans cle d'API :

- **Hacker News** (`hackernews_collector.py`) -- API Firebase officielle,
  fonctionne de facon fiable.
- **GitHub** (`github_collector.py`) -- API Search Issues publique,
  fonctionne mais limitee a 60 requetes/heure sans token, et la qualite
  des resultats depend entierement de la requete de recherche (`SOURCES`
  dans `run_collectors.py`) -- affiner cette requete est un travail
  continu, pas une propriete figee du collecteur.
- **Reddit** (`reddit_collector.py`) -- endpoint JSON public, mais
  Reddit bloque agressivement les requetes non authentifiees selon le
  reseau/IP (403 constate depuis cet environnement de dev). Le
  collecteur est ecrit et teste, mais son fonctionnement en pratique
  depend d'ou tourne le systeme.

Verifie en conditions reelles : sur un echantillon de 16 articles bruts
(HN + GitHub, Reddit ayant echoue proprement), la chaine complete
produit 0 opportunite retenue -- comportement attendu (section 32), pas
un bug, sur un petit echantillon aleatoire non filtre.

Pas encore ajoutes : job postings, avis clients, recherche generaliste
(pas d'API gratuite/sans cle simple pour ces sources). Instagram, TikTok
et TikTok Shop ont ete evalues et ecartes deliberement : aucune API
publique de recherche par mot-cle n'existe pour ces plateformes, l'acces
"officiel" est scope a la gestion de son propre compte/boutique, et
scraper reviendrait a contourner leur detection anti-bot -- risque
juridique et operationnel (bannissement) pour un systeme cense tourner
en continu. A reconsiderer uniquement via un acces API legitime deja en
main (compte business a soi, ou abonnement a un outil d'analyse sous
licence).

Google Trends a aussi ete evalue : ses points d'acces gratuits sans cle
(l'API JSON historiquement utilisee par `pytrends`, le flux RSS) sont
**morts** (verifie en direct le 2026-09-03, tous en 404) suite a une
refonte de Google Trends -- pas de source "zero setup" viable la-dessus
pour l'instant.

### Apify (pages web publiques)

`apify_collector.py` -- **Apify est un capteur, jamais le cerveau.** Il
fournit des donnees, il ne juge rien : une page collectee est une
OBSERVATION, que la chaine cognitive evalue ensuite comme n'importe quelle
autre source.

Perimetre volontairement etroit : **pages web publiques** (forums
specialises, blogs, sites publics). Pas de reseaux sociaux, pas de
collecte de commentaires, pas de donnees personnelles de personnes
identifiables.

Configuration (`.env`) :

```
APIFY_API_TOKEN=...
APIFY_ACTOR_ID=          # optionnel, defaut : apify/website-content-crawler
```

Le token voyage dans l'en-tete `Authorization`, jamais dans l'URL, et
n'apparait dans aucun message d'erreur.

**Aucune nouvelle abstraction** : le collecteur reutilise
`normalize_article()`, `make_article_id()` et `CollectorError` de
`collectors/base.py`. Un article Apify est indiscernable d'un article HN
ou GitHub pour les moteurs -- c'est tout l'objet de l'integration, et
c'est teste (`test_architecture_the_cognitive_engines_never_learn_the_data_came_from_apify`).

**`origin` est le vrai editeur, jamais "apify"** : si toutes les pages
collectees partageaient `origin = apify`, elles formeraient une seule
famille et le mecanisme d'independance des preuves s'effondrerait.

Le schema de sortie exact de l'Actor n'a **pas** pu etre verifie sans
execution payante : le normalizer essaie donc plusieurs noms de champs
plausibles et renvoie vide quand une donnee est absente -- jamais une
valeur inventee. `scripts/apify_smoke_test.py` (hors pytest) permet de
confirmer le mapping sur une vraie execution.

Non branche dans `run_pipeline.py` : les appels Apify sont externes,
payants et variables, alors que le pipeline doit rester deterministe.

### YouTube Data API

`youtube_collector.py` -- API officielle, quota gratuit (10 000
unites/jour, ~100 recherches), cle Google Cloud sans OAuth ni
verification d'identite. Deux modes : `collect(query=...)` cherche par
mot-cle (meme logique que les autres collecteurs, branche par defaut
dans `SOURCES` avec une requete orientee douleur/business) ;
`collect()` sans requete recupere les videos tendance d'une region
(`chart=mostPopular`) -- pas encore branchee par defaut, la curation de
YouTube EST deja le signal d'attention ici, donc ca ne passe pas par le
filtre de mots-cles de l'Opportunity Engine de la meme facon ; utile
pour une future variante de detection par vitesse/popularite plutot que
par mots-cles de douleur.

Cle dans `.env` : `YOUTUBE_API_KEY=...`.

### Meta Ad Library (Phase 8 -- signal commercial "qui investit sur quoi")

`meta_ad_library_collector.py` interroge l'API officielle et publique de
Meta (`/ads_archive`) -- Meta est legalement tenu de publier toutes les
pubs actives sur Facebook/Instagram, precisement pour que n'importe qui
puisse les consulter. Rien a scraper, rien a contourner.

Contrairement aux autres collecteurs, celui-ci a besoin d'un token
gratuit (compte developpeur Meta, voir instructions donnees a
l'utilisateur). Le token va dans `.env` (gitignore, jamais commite) :

```
META_AD_LIBRARY_TOKEN=...
```

`agents/collectors/env.py` charge ce fichier au demarrage de
`run_collectors.py` (aucune dependance ajoutee, juste un parseur
KEY=VALUE de 10 lignes). Sans token, le collecteur echoue proprement
(`CollectorError`) et les autres sources tournent quand meme.

**Le signal recherche ici est different de celui des autres sources** :
ce n'est pas du langage de douleur ("frustrating", "manually") -- c'est
du texte publicitaire, ecrit pour vendre, pas pour se plaindre. Le proxy
retenu : une pub qui reste active longtemps, ou qu'on retrouve en
plusieurs variantes/annonceurs, indique que quelqu'un a mis de l'argent
derriere parce que ca convertit -- le meme phenomene que TikTok qui
pousse en pub payante (GMV Max) les videos d'affilies qui performent
deja bien. Ce n'est pas un pivot d'architecture : tout le reste du Radar
(clustering, preuves, quality gate, dashboard, apprentissage de
reputation) se branche dessus sans changement -- seule la logique de
detection de candidats change de nature pour cette source.

### Apprentissage de la reputation des sources (Phase 7)

`agents/source_reputation.py` ferme la boucle : chaque decision humaine
(valider/rejeter/investiguer) enregistree via l'API met a jour, pour
chaque plateforme derriere les preuves de cette opportunite, un compteur
`validated/rejected/investigated` et un **ajustement borne**
(`net * LEARNING_RATE`, plafonne a `MAX_ADJUSTMENT = 0.3`) applique par
dessus le poids de base statique de `evidence_engine.SOURCE_QUALITY_WEIGHTS`.
Persiste dans `memory/source_reputation.json`. `run_pipeline.py` charge
cette table et l'applique aux preuves avant le Quality Gate -- une
plateforme qui produit du bruit voit son `SOURCE_QUALITY` (et donc le
score `OPPORTUNITY`) baisser au fil des runs suivants, sans jamais
pouvoir dominer le jugement du Quality Gate (l'ajustement est plafonne et
pese pour 10% du score final).

L'API expose `GET /source-reputation` (poids de base, ajustement,
poids effectif, compteurs) et le dashboard a un lien "Reputation des
sources" qui l'affiche. Verifie en conditions reelles : rejet d'une
opportunite -> 7 plateformes impactees (-0.03 chacune) -> re-execution
du pipeline -> score legerement revu a la baisse (97.0 -> 96.7).

Limite assumee : la reputation est apprise au niveau **plateforme**
(reddit, github, ...), pas par source individuelle (un subreddit precis,
un domaine precis) -- coherent avec la granularite deja utilisee par
`SOURCE_QUALITY_WEIGHTS`. Descendre a une granularite plus fine serait
la suite naturelle si le volume de decisions le justifie un jour.

`memory/articles.json` contient 20 articles d'exemple couvrant
deliberement trois cas :

- un vrai cluster de probleme (reporting financier manuel, 8 articles,
  6 plateformes, avec signal commercial) ;
- un piege de faux positif lexical (`a07`-`a11` : Seed / DeepSeek / Vomit /
  Huzzah / TigerBeetle, qui ne partagent que des mots generiques comme
  "AI", "agent", "business", "API") ;
- une famille de doublons (`a12`-`a14` : un communique de presse et deux
  reprises quasi identiques).

`python run_pipeline.py` doit produire 1 opportunite corroboree (le
cluster "reporting financier manuel", 8 articles / 6 plateformes) et
laisser tous les autres clusters (piege lexical, doublons, bruit,
probleme isole `a20`) a `A_SURVEILLER`.

## Decisions importantes

**Opportunity Engine != Evidence Engine != Quality Gate.** Trois
responsabilites distinctes, trois fichiers distincts. Le score de
l'Opportunity Engine n'est jamais transmis tel quel comme "preuve" plus
loin dans la chaine ; seul le statut binaire SIGNAL/BRUIT franchit la
frontiere.

**Similarite lexicale != similarite semantique.** L'Evidence Engine ne
lie jamais deux articles seulement parce qu'ils partagent des mots des
categories de l'Opportunity Engine (ai, agent, business, api, ...). Ces
mots sont explicitement retires de la comparaison (`_GENERIC_WORDS` dans
`evidence_engine.py`). La comparaison se fait sur les mots de contenu
restants (Jaccard + stemming leger), avec un minimum de mots partages ET
un score minimal — un seul mot commun ne suffit jamais.

**Independance des preuves.** `build_source_families` regroupe en
familles les articles qui ne sont pas independants les uns des autres ;
une seule preuve par famille compte comme "independante". Deux regles :

1. **Texte quasi-duplique** (similarite >= 0.6) -- un communique de
   presse repris par deux blogs reste une seule source, pas trois.
2. **Meme origine** (champ `origin` : depot GitHub, chaine YouTube,
   subreddit, page annonceur, domaine lie sur HN) -- cinq issues d'un
   meme depot sont une seule voix qui se repete.

La regle 2 vient des donnees reelles, pas de la theorie : une collecte
live a remonte 12 issues auto-generees par un bot dans un seul depot,
comptees comme 12 corroborations independantes -- score eleve, faux
positif majeur. Le jeu de fixtures ne pouvait pas reveler ca (un article
par source). Les fixtures n'ont pas de champ `origin` et gardent donc le
comportement d'origine (voir `test_articles_without_origin_stay_independent`).

**Pas de preuve = pas d'affirmation.** Le Quality Gate bloque a
`A_SURVEILLER` (jamais plus haut) tant que : moins de 3 preuves
pertinentes, moins de 2 sources independantes, une seule plateforme, ou
aucune preuve de douleur/besoin concret. 0 opportunite retenue est un
resultat valide (voir `test_zero_retained_opportunities_is_a_valid_outcome`).

**Scores decomposables.** Chaque `OPPORTUNITY` score se justifie par 7
composantes (`PAIN`, `DEMAND`, `COMMERCIAL`, `EVIDENCE`, `INDEPENDENCE`,
`SOURCE_QUALITY`, `FRESHNESS`), jamais un chiffre magique opaque.

**Clustering de problemes (Phase 3).** `agents/problem_clustering.py`
regroupe les candidats mutuellement pertinents (meme test de mots de
contenu que l'Evidence Engine) par union-find, avant que le Quality Gate
ne les evalue. Sans ca, 8 articles decrivant le meme probleme produiraient
8 "opportunites" redondantes au lieu d'une seule, bien corroboree. Un
candidat sans pair pertinent reste un cluster de 1 -- c'est un resultat
valide, pas un echec du clustering.

**Le vocabulaire operationnel generique est aussi un piege lexical.**
Le piege de la section 5 du brief (AI/agent/business/API partages) a un
equivalent moins evident : des mots comme "team", "month", "process",
"repetitive" ou la forme adverbiale "manually" (dont le radical ne
correspondait pas a "manual" avant correction du stemmer) suffisaient a
lier deux problemes reellement differents (reporting financier vs.
reconciliation de factures) juste parce que les deux textes decrivent
"une equipe qui fait une tache manuelle et repetitive chaque mois". Ces
mots decrivent le *type* de douleur, pas le *sujet* du probleme, et sont
maintenant exclus au meme titre que les mots-cles de categorie. Voir
`test_generic_business_vocabulary_does_not_create_relevance` et
`test_invoice_reconciliation_is_a_distinct_problem_from_financial_reporting`.

### Opportunity Validation Engine

Le Quality Gate mesure la **solidite de la preuve**. Personne ne
verifiait la **coherence de ce qui est prouve**. Ce module comble ce
trou, et c'est le seul qui juge le *contenu* de ce qui a ete rassemble.

**Pourquoi il est necessaire, mesure et non suppose.** Le clustering est
un union-find : A-B et B-C mettent A et C ensemble meme si A et C n'ont
rien en commun. Mesure sur le cluster de demonstration, celui valide
`OPPORTUNITE_FORTE` a 97 : **densite de liens 54%** -- presque la moitie
des membres ne tiennent que par transitivite.

**Preuve du besoin, verifiee de bout en bout** (voir
`test_validation_catches_what_the_quality_gate_structurally_cannot`) :
cinq articles sans aucun rapport, repartis sur cinq plateformes ->
le Quality Gate repond `INTERESSANTE` (statut retenu : 5 preuves, 5
sources independantes, 5 plateformes) car **il compte, il ne lit pas**.
La Validation repond `INCOHERENT`. Sans elle, ce faux cluster serait
presente a l'humain comme une vraie opportunite.

**Mecanisme** : le noyau de mots de contenu partages par la majorite des
membres.

| Cas reel | Noyau | Couverture | Verdict |
|---|---|---|---|
| reporting financier manuel | `automat, excel, financial, report` | 75% | COHERENT |
| + reconciliation de factures | inchange | 69%, intrus a 25% | AMBIGU, a20 nomme |
| piege lexical IA (a07-a11) | vide | 0% | INCOHERENT |

La densite de liens a d'abord ete essayee comme critere principal puis
**ecartee** : 54% sur un cluster reellement coherent aurait produit des
fausses alertes. Elle reste affichee comme indicateur secondaire.

**Limite assumee** : sous 3 membres, "present chez >=50% des membres"
degenere (a 2 membres, cela veut dire "present chez un seul"). Le module
renvoie alors `INDETERMINABLE` -- dire "je ne sais pas" est une sortie
valide, pas un echec.

**La formulation du probleme est extractive, jamais generative** : le
module choisit une phrase reelle d'un article reel et trace sa source.
Au-dela de l'honnetete, cela garde cette couche deterministe, pour
qu'une future couche interpretative (Business Analysis, qui appellera
sans doute un LLM) ne travaille jamais que sur du materiau deja prouve
coherent -- meilleure protection contre l'invention.

Deux defauts de qualite trouves en inspectant la sortie reelle (les
tests verts ne les montraient pas) et corriges : le depart "phrase la
plus courte" selectionnait un titre d'offre d'emploi plutot qu'une vraie
description de douleur (remplace par : couverture du noyau, puis origine
DOULEUR, puis richesse) ; et `consultant` etait extrait comme audience
alors qu'il designe la solution de contournement actuelle, pas la
personne qui souffre.

**Regle de retention** : une opportunite n'atteint l'humain que si la
preuve est a la fois **suffisante** (Quality Gate) et **coherente**
(Validation) -- voir `is_retained()` dans `run_pipeline.py`.

### Business Analysis Engine (V1, deterministe)

Transforme une opportunite **deja prouvee et deja jugee coherente** en
dossier business. Ne decide pas qu'une idee est bonne, ne dit jamais
"build this" : la decision reste humaine.

Toute la structure repose sur une separation stricte :

- `FACT` -- litteralement observable dans les preuves, avec sa source
- `HYPOTHESIS` -- lecture raisonnable de ces faits, etiquetee comme telle
- `UNKNOWN` -- non etabli par les preuves, et le systeme le dit

Un inconnu n'est jamais promu en fait. Aucun montant, prix, taille de
marche, disposition a payer ou concurrent n'est invente :
`value.quantified_value` vaut toujours `unknown`, car aucun montant
n'est derivable de ces preuves.

**Audience vs contournement.** Le piege central : dans "our team pays a
reporting consultant", le consultant est la **solution actuelle**, pas
celui qui souffre. Tout terme du vocabulaire de contournement est exclu
de l'audience par construction, et les deux ensembles sont testes
disjoints.

**Un cluster incoherent n'est jamais analyse** : verdict `INCOHERENT` ou
`INDETERMINABLE` -> dossier `NON_EXPLOITABLE`, aucune affirmation
business produite. Le test de bout en bout verifie precisement le cas
dangereux : cinq articles sans rapport sur cinq plateformes passent le
Quality Gate, et n'atteignent malgre tout jamais le statut de dossier.

**Quatre defauts trouves en lisant la sortie reelle**, alors que tous
les tests etaient verts -- chacun a son test de regression :

| Defaut observe | Cause | Correction |
|---|---|---|
| `SaaS par abonnement` justifie par a04/a06 | "monthly financial reports" confondu avec un abonnement mensuel | un paiement recurrent exige argent **et** periode dans la meme phrase |
| `recrutement` attribue a a03 | "at my last job" pris pour une offre d'emploi | marqueur `job` supprime |
| `Need CSV` liste comme concurrent | heuristique de nom propre sans garde-fou | un nom n'est retenu que dans un contexte de produit |
| `tableur` et `Excel / tableur` dupliques | synonymes non fusionnes | synonymes mappes vers un meme libelle |

La confiance ne peut jamais valoir "high" : rien ici n'est valide par le
marche.

**Pret pour un LLM, sans LLM.** L'extraction est deterministe et se situe
sous toute etape generative : une couche LLM pourra plus tard
*interpreter* ce dossier, mais ne pourra jamais creer une preuve.

### Experiment / Market Validation Engine (V1, deterministe)

Repond a : *"que faut-il encore verifier avant de passer a
l'experimentation ou a une decision humaine ?"*. Ne decide jamais qu'une
opportunite est bonne ou mauvaise : aucun `GOOD_IDEA`, `PROFITABLE` ou
`BUILD_IT` n'existe dans son vocabulaire, seulement
`MORE_EVIDENCE_REQUIRED`, `READY_FOR_EXPERIMENT`, `INSUFFICIENT_DATA`,
`BLOCKED`.

Regle epistemique appliquee partout :
`UNKNOWN != FALSE`, `UNKNOWN != TRUE`, `UNKNOWN = non etabli`.

**Choix de conception : une grille de decision fixe.** Le module ne
recycle pas seulement les inconnues que le dossier a nommees ; il
**audite** le dossier contre `DECISION_CRITERIA` (disposition a payer,
taille du marche, frequence, concurrence, acces a la cible, cout,
faisabilite). Dire "ce dossier n'etablit rien sur la frequence" est une
affirmation sur *notre connaissance*, pas sur le monde -- rien n'est
invente, et les trous que la couche precedente n'avait pas penses sont
detectes.

Aucune couverture ne peut valoir "etabli" : quelques temoignages web
n'etablissent ni une taille de marche, ni une frequence, ni une
disposition a payer. Le plafond est `PARTIAL`.

**Trois defauts trouves en lisant la sortie reelle**, tests verts :

| Defaut observe | Consequence | Correction |
|---|---|---|
| `WHAT WE KNOW` ne contenait que des meta-affirmations ("les preuves decrivent ce type de penibilite") | la section la plus utile du plan etait inexploitable | remontee des constats reels du dossier (contournements, solutions, audience, activite economique) |
| `cout d'acquisition client` avale par `cout de resolution` | une inconnue declaree disparaissait sans jamais produire de question | rapprochement strict au lieu des deux premiers mots |
| 2 temoignages de paiement rétrogradaient la disposition a payer en MEDIUM | la question la plus decisive etait desamorcee par de l'anecdote | seuil de corroboration : sous 3 sources, la priorite reste HIGH |

**Concu pour la boucle future.** Chaque question porte un `status`
(`UNVERIFIED`/`VERIFIED`/`REFUTED`/`INCONCLUSIVE`) et le statut global se
recalcule a partir de ces statuts : la boucle
`UNKNOWN -> QUESTION -> RESEARCH -> EVIDENCE -> UNKNOWN UPDATED`
s'implementera en faisant evoluer ces statuts, sans reecrire le module.

**Aucun LLM ici, deliberement.** Un LLM pourra plus tard reformuler les
questions ou suggerer des pistes de recherche par-dessus cette sortie,
jamais produire une preuve.

### Research / Evidence Acquisition Engine (Chapitre 8, V1)

Transforme une question de validation en strategie de recherche, interroge
de vraies sources, et n'extrait que ce qu'elles disent **litteralement**.

    QUESTION -> SEARCH STRATEGY -> SEARCH -> SOURCES
             -> EXTRACTED EVIDENCE -> EVIDENCE QUALITY

**Extraction verbatim, verifiee mecaniquement.** `assert_verbatim()` leve
`HallucinatedEvidence` si l'extrait cite n'est pas dans la source, au
caractere pres. D'une page disant "our software costs CHF 49/month", le
module peut enregistrer *"une source affiche un prix"* ; il ne peut jamais
enregistrer *"les clients sont nombreux"* ou *"le marche vaut X"*.

**Absence de preuve n'est pas preuve d'absence.** Chercher et ne rien
trouver donne `CLAIM_NOT_SUPPORTED` ou `NO_SOURCE_FOUND`, avec une note
explicite : l'inconnue **reste inconnue**. Jamais `REFUTED`.

**Aucune recherche n'est simulee.** `execute()` exige un backend explicite ;
sans backend, statut `NOT_EXECUTED`. Pretendre avoir cherche serait
soi-meme une hallucination. Un backend qui plante n'invente rien non plus.

**Quatre defauts trouves en inspectant les sorties reelles** (dont trois
sur de vraies recherches reseau, tests verts) :

| Defaut | Correction |
|---|---|
| **Une issue GitHub sur Kubernetes declaree preuve de prix** parce qu'elle contenait le mot "pricing" | une source doit d'abord etre pertinente pour CE probleme avant qu'une phrase puisse soutenir une affirmation |
| La pertinence utilisait `any(mot present)` : un seul mot commun suffisait | reutilisation de `evidence_engine.relevance()` -- une seule notion de pertinence dans le projet, la stricte |
| Extrait retenu = titre ("FinReport pricing.") au lieu de la preuve ("CHF 49/month") | on retient la phrase portant le plus de marqueurs |
| Sortie affichant `EXECUTED` et "aucune recherche executee" deux lignes plus bas | note perimee purgee a l'execution |

Verifie sur 3 executions reseau reelles (HN Algolia + GitHub) : le premier
run produisait **10 fausses preuves** par collision de mots-cles ; apres
correction, 30 sources reelles examinees, **0 faux `CLAIM_SUPPORTED`**.

### Evidence Update -- etat de connaissance sous controle (Chapitre 9)

La separation qui justifie ce module :

    CLAIM_SUPPORTED      (observation locale de recherche)
        n'est PAS
    KnowledgeState.SUPPORTED   (croyance consolidee du systeme)

    CLAIM_NOT_SUPPORTED  (nous n'avons pas trouve)
        n'est PAS
    KnowledgeState.REFUTED     (nous avons trouve que c'est faux)

Une finding ne modifie jamais l'etat a elle seule. Elle doit passer cinq
conditions (pertinence au claim, extrait informatif, source identifiable,
independance, coherence), et il faut ensuite **plusieurs sources
independantes** pour bouger un etat. `UNKNOWN` reste normal et frequent.

Un conflit n'est jamais tranche silencieusement : support + refutation
-> `UNKNOWN` avec la raison `conflicting_evidence`. L'historique est
**ajoute, jamais ecrase** (`memory/knowledge_state.json`).

**Deux defauts trouves en ecrivant/inspectant, pas par les tests verts :**

| Defaut | Correction |
|---|---|
| Le claim produit par la chaine est en francais, les sources web en anglais : la pertinence claim<->extrait rejetait **100% des findings en production**, une panne mecanique deguisee en conclusion epistemique | le texte de reference doit etre le SUJET dans la langue des sources ; le module **diagnostique** desormais ce cas au lieu de le maquiller |
| `build_source_families()` reutilise tel quel fusionnait des extraits d'une phrase provenant de **sites differents** (regle concue pour des articles entiers) : plus la corroboration etait franche, plus elle etait annulee | meme principe applique a la bonne granularite -- domaine distinct = editeur independant, texte identique = copie |

Le second est le plus interessant : le mecanisme reutilise etait le bon,
la granularite ne l'etait pas.

### Opportunity Consolidation (Chapitre 10)

L'audit prealable a montre le vrai manque : l'objet Opportunity existait
deja (probleme, preuves, scores, business analysis, plan d'investigation)
mais **ne contenait ni `claims`, ni `knowledge_states`, ni `research`**.
Les chapitres 8 et 9 produisaient de la connaissance que l'opportunite ne
voyait jamais. Ce module comble ce trou -- **sans creer de nouveau modele
d'opportunite**.

**Consolidation != amplification.** Le module compte, regroupe, trace et
explique ; il ne conclut jamais. Verifie sur donnees reelles : un claim
`SUPPORTED` ne suffit pas a rendre l'opportunite connue, l'etat global
reste `UNKNOWN` tant que des questions critiques n'ont pas ete recherchees.

**Les deux vocabulaires `REFUTED` sont enfin resolus** (P2 de l'audit 9.5) :
`experiment_validation.REFUTED` est un *statut de question*,
`evidence_update.REFUTED` un *etat de connaissance*. Ils ne sont jamais
compares par egalite : `KNOWLEDGE_TO_QUESTION_STATUS` fait la traduction
explicite et refuse le raccourci dangereux -- un claim simplement non
soutenu reste `UNVERIFIED`, jamais `REFUTED`.

**Etat epistemique != statut operationnel** : une opportunite dont la
connaissance est `UNKNOWN` passe en `A_INVESTIGUER`. L'ignorance est une
raison de chercher, pas d'abandonner.

**Deux defauts de provenance trouves en testant, dans mon propre module :**

| Defaut | Correction |
|---|---|
| `source_type` perdu : `evidence_update` ne conservait que `{url, title, stance, excerpt}` dans ses `admitted_findings` | provenance complete conservee (`source_type`, `publication_date`, `retrieved_at`) |
| **Le bug de granularite du chapitre 9 reintroduit un etage plus haut** : rappel de `build_source_families()` sur des extraits d'une phrase, fusionnant deux paraphrases de deux sites differents | `independent_families()` de `evidence_update` rendue publique et reutilisee -- une seule notion d'independance pour les findings |

Le second est le plus instructif : j'avais documente ce piege au chapitre 9
et je l'ai refait au chapitre 10. La correction supprime la possibilite de
le refaire ailleurs.

### Business Qualification (Chapitre 11) -- deux axes independants

L'audit 10.5 avait mesure le probleme : le score `OPPORTUNITY` est
pondere a 50% par de l'epistemique, si bien que passer de 3 a 8 sources
le faisait monter de 64.1 a 75.1 -- franchissant le seuil
`OPPORTUNITE_FORTE` **sans aucune information business nouvelle**.

Ce chapitre remplace ce nombre unique par deux qui ne se melangent jamais :

    BUSINESS VALUE       -- "si le probleme est reel, est-ce que ca vaut de l'argent ?"
    EPISTEMIC CONFIDENCE -- "a quel point sommes-nous surs que le probleme est reel ?"

Ils ne sont ni moyennes ni multiplies ici. Le futur ranking decidera quoi
en faire.

**Ce que la valeur business lit** : `PAIN`, `DEMAND`, `COMMERCIAL`,
`business_analysis` (audience, monetisation).
**Ce qu'elle ne lit jamais** : `EVIDENCE`, `INDEPENDENCE`,
`SOURCE_QUALITY`, `FRESHNESS`, ni l'ancien `OPPORTUNITY`. Ces dimensions
sont listees dans `FORBIDDEN_INPUTS` et un test verifie qu'elles
n'apparaissent pas dans le calcul.

**UNKNOWN n'est pas ZERO.** Une dimension jamais recherchee est exclue du
calcul et les poids sont renormalises -- une opportunite n'est pas punie
pour l'ignorance du systeme. Sous 50% de poids connu, la valeur reste
`UNKNOWN` plutot qu'un chiffre calcule sur presque rien.

**COMPETITION est volontairement hors du calcul** : des concurrents
prouvent qu'un marche existe autant qu'ils l'occupent. Trancher cette
direction serait une certitude inventee ; la dimension est reportee comme
contexte.

**Seuils neufs** (85/70/50/30), pas ceux de l'ancien score : 60 et 75
venaient d'un score contamine et n'ont aucun sens sur un axe purement
business.

**Isolation demontree sur donnees reelles :**

| Variation | Business Value | Epistemic Confidence |
|---|---|---|
| memes donnees business, preuves faibles -> fortes | 95.5 -> **95.5** | 21.2 -> 97.2 |
| memes preuves, business faible -> fort | 31.5 -> 91.5 | 91.4 -> **91.4** |

L'opportunite reelle du depot affiche desormais **Business Value 95.5
(EXCEPTIONAL) / Epistemic Confidence 60.0 / Knowledge State UNKNOWN** --
piste business forte, preuves encore insuffisantes, sans contradiction.

L'ancien `OPPORTUNITY` reste en place (lu par l'API, le pipeline et le
dashboard) mais est **LEGACY** : jamais une entree de ce module.

## Pas encore construit

Toutes les phases du brief (1-7) ont une premiere version fonctionnelle.
Ce qui reste ouvert :

- Migration SQLite si `memory/*.json` devient un goulot d'etranglement
  (brief section 24) -- pas necessaire tant que le volume reste faible.
- Sources de collecte supplementaires (job postings, avis clients,
  recherche generaliste -- voir section Collecteurs ci-dessus).
- Reputation des sources a une granularite plus fine que la plateforme.

## Limites connues

- La detection de contenu partage repose sur un stemming naif (suffixes
  anglais uniquement) — insuffisant pour du multilingue ou des variations
  lexicales plus fortes que la simple flexion.
- Les poids de qualite de source (`SOURCE_QUALITY_WEIGHTS`) sont des
  valeurs de depart raisonnables, pas calibrees sur des donnees reelles.
- La detection de doublons (`SequenceMatcher` sur le texte brut) est O(n^2)
  sur le corpus — a revoir avant un passage a l'echelle avec des milliers
  d'articles.
# systeme-cognitif
# systeme-cognitif
