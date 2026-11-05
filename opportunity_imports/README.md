# Imports réels — marché pilote France

Ce dossier reçoit uniquement les trois exports réellement acquis pour le
premier marché pilote :

```text
MARKET_ID: FR_HOME_ORGANIZATION_SMALL_SPACES
Territoire: France (geo FR)
Domaine: Maison / organisation / rangement pour petits espaces
Période totale: 2025-09-09 → 2026-09-09
BASELINE: 2025-09-09 → 2026-06-09
MEDIUM: 2026-06-10 → 2026-08-12
SHORT: 2026-08-13 → 2026-09-09
```

Les seeds sont des points d’entrée d’observation, jamais des produits ou des
opportunités présélectionnés :

```text
rangement petit espace
rangement cuisine
rangement sous évier
organisateur tiroir
rangement salle de bain
rangement chaussures
rangement sous lit
organisateur câbles
rangement bureau
rangement placard
```

Ne placer ici ni fixture, ni simulation, ni token, ni clé API. Les exports
valides sont créés seulement par les commandes ci-dessous, puis contrôlés avant
tout import dans le Kernel. Aucune de ces étapes ne crée une opportunité, ne
fait d’achat, ne publie quoi que ce soit, ni ne lance le pipeline de production.

## Contrat de capture

Chaque fichier est une liste JSON de captures. Les quatre champs de base sont
toujours obligatoires :

```json
[
  {
    "locator": "https://source.example/export/row-42",
    "content": "Texte ou ligne source telle que capturée.",
    "captured_at": "2026-09-09T12:00:00+00:00",
    "data_classification": "LIVE"
  }
]
```

Le préflight réel exige en plus une `platform`, une `provenance` complète et,
pour les métriques, `value`, `unit`, `period`, `method` et `directness`.
`captured_at` et tout `published_at` doivent être ISO-8601 avec fuseau horaire.
Les seules classifications admises sont `LIVE` et `IMPORTED_REAL`.

La provenance doit déclarer au minimum :

```json
{
  "market_id": "FR_HOME_ORGANIZATION_SMALL_SPACES",
  "territory": "France",
  "geo": "FR",
  "source": "source autorisée",
  "acquisition_method": "méthode exacte",
  "source_record_id": "identifiant stable de la capture"
}
```

`FIXTURE` et `SYNTHETIC_TEST` restent possibles dans les tests unitaires du
dépôt, mais sont refusés par le gate réel. Une métrique visible reste une mesure
ou un proxy : ne jamais compléter ventes, volume de recherche absolu, stock,
revenu, marge, demande, part de marché ou indépendance non observés.

## Procédure reproductible

Utiliser l’interpréteur déjà fourni par le workspace :

```powershell
$py = 'C:\Users\travail\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe'
```

Les fenêtres et seeds sont déclarés dans
`opportunity_engine/market_pilot.py`. Un autre pilote peut être explicitement
passé via `--pilot-config .\pilot.json`; aucune fenêtre n’est cachée dans les
collecteurs.

### 1. `search.json` — export manuel Google Trends

Dans Google Trends, configurer `France`, la période **2025-09-09 →
2026-09-09**, et exporter le graphique en CSV. Google Trends fournit un indice
normalisé : il doit rester un indice `0–100`, jamais être présenté comme un
volume de recherches absolu.

Pour toute comparaison entre lots, conserver `rangement petit espace` comme
requête de référence dans chaque CSV, avec la même géographie et la même période
totale. Conserver le même `--series-id` et le même `--reference-query`. Les
fenêtres BASELINE/MEDIUM/SHORT sont ensuite dérivées de cette série commune;
ne pas exporter trois fenêtres indépendantes.

Exemple pour le premier CSV :

```powershell
& $py .\run_real_data_imports.py trends `
  --csv .\exports\google-trends-batch-1.csv `
  --output .\opportunity_imports\search.json `
  --series-id 'fr-small-spaces-common-reference-2025-09-09-2026-09-09' `
  --reference-query 'rangement petit espace'
```

Pour un lot suivant, refaire le même export avec la référence présente, puis
ajouter seulement les colonnes de nouveaux sujets afin de ne pas réimporter des
points de référence déjà écrits :

```powershell
& $py .\run_real_data_imports.py trends `
  --csv .\exports\google-trends-batch-2.csv `
  --output .\opportunity_imports\search.json `
  --series-id 'fr-small-spaces-common-reference-2025-09-09-2026-09-09' `
  --reference-query 'rangement petit espace' `
  --query 'rangement sous évier' `
  --query 'organisateur tiroir' `
  --append
```

Le convertisseur conserve la ligne CSV source, la query, `geo=FR`, le timestamp
et la période de chaque point, l’indice, la méthode, le locator et
`directness=DEMAND_PROXY`. Il s’arrête si la requête de référence n’est pas dans
le CSV ou si une valeur n’est pas un indice numérique honnête.

### 2. `marketplace.json` — eBay Browse API officielle

Avant de lancer cette commande, l’action humaine exacte est :

1. Ouvrir ou créer un compte au programme eBay Developers.
2. Créer/ouvrir l’application eBay de production et récupérer son **Client ID**
   et son **Client Secret**.
3. Créer localement `.env` à partir de `.env.example`, puis renseigner seulement
   `EBAY_CLIENT_ID=` et `EBAY_CLIENT_SECRET=`. `.env` est ignoré par Git.
4. Ne pas copier de token dans un fichier. L’exporteur demande l’Application
   access token par le grant `client_credentials`, le garde uniquement en
   mémoire, puis l’oublie à la fin du processus.

Ensuite, lancer explicitement l’API officielle :

```powershell
& $py .\run_real_data_imports.py ebay `
  --output .\opportunity_imports\marketplace.json `
  --limit 50 `
  --pages-per-topic 1
```

Cette commande utilise `GET /buy/browse/v1/item_summary/search` avec le
marketplace `EBAY_FR`. Elle déduplique par `itemId` et conserve, lorsqu’ils sont
renvoyés, l’identifiant, locator, titre/description observable,
`itemCreationDate`, prix/devise, vendeur observable, marketplace, condition,
aspects, disponibilité et livraison. Elle produit :

- un snapshot de page par seed : nombre de listings effectivement retournés,
  `SUPPLY_PROXY` ;
- un enregistrement par listing stable : prix visible `DIRECT` ou simple
  présence de listing `SUPPLY_PROXY` si aucun prix n’est retourné ;
- les comptes transparents des listings retournés dont `itemCreationDate` tombe
  dans chaque fenêtre, également `SUPPLY_PROXY`.

Ces comptes portent explicitement le périmètre « listings retournés par cet
export » : ils ne sont ni des ventes, ni du stock total, ni la taille du marché.
Sans les deux credentials, la commande s’arrête avant le premier appel réseau.

### 3. `community.json` — YouTube Data API officielle

Avant de lancer la commande, l’action humaine exacte est :

1. Dans Google Cloud, créer ou choisir un projet.
2. Activer **YouTube Data API v3** pour ce projet.
3. Créer une clé API, la restreindre à cette API et, si possible, à l’application
   ou l’environnement qui l’utilise.
4. Ajouter uniquement `YOUTUBE_API_KEY=` dans le `.env` local, jamais dans Git.

Puis lancer :

```powershell
& $py .\run_real_data_imports.py youtube `
  --output .\opportunity_imports\community.json `
  --videos-per-query 10 `
  --comment-pages-per-video 1
```

Le collecteur appelle `search.list` pour les seeds (`type=video`, `regionCode=FR`,
`relevanceLanguage=fr`, période déclarée), puis `commentThreads.list` et
`comments.list` pour les réponses publiques. Chaque commentaire est une
Observation distincte, dédupliquée par ID stable. Il préserve le texte public,
dates de publication/capture, IDs vidéo/thread/comment, chaîne vidéo et queries
d’origine dans la provenance. Il ne copie pas le profil de l’auteur du
commentaire. Une vidéo dont les commentaires sont désactivés est ignorée, jamais
transformée en zéro artificiel. Sans clé, l’arrêt intervient avant tout appel.

### 4. Valider les trois imports, sans Kernel

```powershell
& $py .\run_real_data_imports.py validate
```

Cette commande ne collecte rien et ne crée aucun journal Kernel. Elle produit
`REAL_DATA_IMPORT_READINESS.md` avec exactement les statuts demandés : schéma,
classification, dates/périodes, provenance, données synthétiques, secrets,
compatibilité du marché et comparabilité temporelle. Tant que
`READY_FOR_REAL_RUN: NO`, corriger uniquement l’action listée dans ce rapport;
ne pas lancer d’analyse d’opportunité.

### 5. Import Kernel — seulement après `READY_FOR_REAL_RUN: YES`

```powershell
& $py .\run_opportunity_engine.py `
  --kernel-journal .\opportunity_data\kernel-journal.json `
  --search-export .\opportunity_imports\search.json `
  --marketplace-export .\opportunity_imports\marketplace.json `
  --community-export .\opportunity_imports\community.json `
  --require-real-triplet
```

`--require-real-triplet` relance le préflight **avant** d’ouvrir le journal : un
échec ne crée donc aucun import partiel. L’import crée seulement `Source` et
`Observation`; il ne crée ni Evidence admise, ni Claim, ni Decision, ni
opportunité.
