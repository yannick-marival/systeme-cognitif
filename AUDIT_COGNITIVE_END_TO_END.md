# Audit end-to-end initial du Cognitive Kernel

## Chemin vérifié

Les tests initiaux vérifient le chemin :

    Observation → Question → Claim → recherche bornée
    → Candidate Evidence → admission verbatim
    → dépendance/indépendance → Policy → Decision

Le test de recherche confirme que celle-ci produit uniquement Observations et
Candidates Evidence. L’admission et l’évaluation restent des opérations
séparées et déterministes.

## Résultats initiaux

| Scénario | Résultat |
|---|---|
| PRIMARY_FACT avec primaire authentifié et extrait verbatim | SUPPORTED |
| source secondaire ou absence d’Evidence | UNKNOWN |
| Evidence inventée | REJECTED |
| claims généralisés, domaines différents sans justification | UNKNOWN |
| copies nombreuses d’une même source | UNKNOWN |
| indépendance confirmée explicitement par Policy | SUPPORTED possible |
| support et réfutation | UNKNOWN + CONTRADICTION_UNRESOLVED |
| nouvelle Evidence après Decision | nouvelle Decision qui supersede l’ancienne |
| source inaccessible après capture | snapshot conservé |
| application business | lecture seule, pas de score noyau |

## Limites

Cet audit porte sur le noyau isolé. Le pipeline legacy, les collecteurs
existants, API et dashboard ne sont pas encore migrés et ne constituent pas
une validation end-to-end de l’application historique.

## Verdict

Le chemin noyau est traçable sur les scénarios tests actuels. Toute transition
non représentable doit rester UNKNOWN avec Diagnostic ; aucune intégration
legacy ne peut être déclarée conforme avant adaptation explicite.

