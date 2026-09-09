# Contract d’import Opportunity Engine

Ce dossier reçoit uniquement des exports acquis de manière autorisée : API
publique autorisée, export manuel, ou snapshot public dont la collecte respecte
les conditions de la source. Il ne contient aucun fixture de test.

Un fichier JSON est une liste de captures :

```json
[
  {
    "locator": "https://source.example/export/row-42",
    "content": "Texte ou ligne exportée exactement telle que capturée.",
    "captured_at": "2026-09-09T12:00:00+00:00",
    "published_at": "2026-09-08T00:00:00+00:00",
    "publisher": "Nom observable",
    "origin": "origine déclarée si connue",
    "platform": "source",
    "primary_authenticated": false,
    "provenance": {"export_method": "manual_csv_export"},
    "observable_metric": {
      "value": 12,
      "unit": "queries/day",
      "period": {"start": "...", "end": "..."},
      "method": "méthode exacte",
      "directness": "DEMAND_PROXY"
    },
    "data_classification": "IMPORTED_REAL"
  }
]
```

`data_classification` est obligatoire et vaut `LIVE`, `IMPORTED_REAL`,
`FIXTURE` ou `SYNTHETIC_TEST`. Les deux dernières valeurs ne peuvent jamais
alimenter un rapport commercial réel. Une valeur absente, un volume de ventes,
un stock, une marge ou une attribution d’indépendance non observés restent
absents : ne pas les compléter.

Familles admises par `opportunity_engine.imports.load_json_export` :

- `SEARCH_TREND`
- `MARKETPLACE_COMMERCE`
- `COMMUNITY_CONVERSATION`

L’import produit seulement `Source` et `Observation` dans le Cognitive Kernel.
Il ne crée ni Evidence admise, ni Claim, ni Decision, ni opportunité.
