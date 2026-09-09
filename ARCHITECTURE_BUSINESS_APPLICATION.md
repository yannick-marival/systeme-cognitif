# Application business du noyau cognitif

## 1. Position

Le business est une application en lecture du noyau cognitif.

    Cognitive Kernel → Decisions historisées → Business Application

Il ne produit ni Claim.knowledge_state, ni Evidence ADMITTED, ni relation de
dépendance, ni confirmation d’indépendance. Il peut créer une Question,
demander une recherche bornée, présenter les décisions et proposer une Action
humaine.

## 2. Opportunity

Opportunity est une projection applicative, identifiée par un ensemble de
Claims. Elle ne possède pas de vérité ou score épistémique propre.

    Opportunity
      ├─ Claim A → SUPPORTED
      ├─ Claim B → UNKNOWN
      ├─ Claim C → REFUTED
      └─ Claim D → SUPPORTED

La vue affiche chaque état, Decision, Policy, Evidence, provenance,
dépendance, contradiction et diagnostic. Elle ne les agrège pas en confidence
ou ranking épistémique.

## 3. Autorisations

| Action | Business application |
|---|---|
| lire Observation, Claim, Evidence, Relation, Diagnostic, Decision | autorisée |
| créer Question ou proposition de Claim | autorisée, via noyau |
| demander recherche bornée | autorisée |
| proposer Action humaine | autorisée |
| définir métrique business séparée | autorisée si clairement étiquetée |
| changer knowledge_state | interdite |
| admettre Evidence | interdite |
| confirmer indépendance | interdite |
| résoudre contradiction | interdite |
| injecter score dans une Decision | interdite |

## 4. Métriques business

Une métrique de valeur ou priorité peut exister dans l’application uniquement
si elle est séparée de la Decision épistémique, affichée avec son origine et ne
modifie aucun Claim. Elle ne doit jamais masquer UNKNOWN, une contradiction ou
une provenance incomplète.

## 5. Migration

Les anciens business_analysis, business_qualification, ranking_engine, API et
dashboard deviennent progressivement des consommateurs de cette vue. Ils
restent hors du noyau jusqu’à ce qu’un adaptateur explicite remplace leurs
chemins de score historiques.

