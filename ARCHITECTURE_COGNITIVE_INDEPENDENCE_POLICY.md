# Independence Policy du noyau cognitif

## 1. Objectif et portée

Cette Policy définit exclusivement trois statuts de dépendance :

    DEPENDENT
    INDEPENDENT_CONFIRMED
    INDEPENDENCE_UNKNOWN

Elle ne crée ni score d’indépendance, ni quatrième statut, ni présomption
fondée sur une différence technique.

L’indépendance est une relation entre les contributions utilisées pour un Claim
déterminé. Elle ne doit pas être confondue avec pertinence, exactitude,
contradiction, popularité ou qualité documentaire.

    identité technique ≠ indépendance documentaire ≠ indépendance épistémique

- Identité technique : URL, domaine, plateforme, identifiant, publisher ou
  champ origin.
- Indépendance documentaire : les documents ne sont pas une même copie,
  traduction, résumé, citation dérivée ou republication connue.
- Indépendance épistémique : les Evidences reposent sur des observations ou
  sources primaires qui ne dépendent pas de la même information pertinente
  pour le Claim.

## 2. Règle par défaut

Toute relation commence à INDEPENDENCE_UNKNOWN, sauf preuve positive de
dépendance. Toute différence d’URL, de domaine, de plateforme, de langue,
d’auteur, de publisher ou de origin laisse INDEPENDENCE_UNKNOWN.

INDEPENDENT_CONFIRMED exige une justification positive, versionnée et
auditable. L’absence d’indice de dépendance ne constitue pas une telle
justification.

## 3. Statuts

| Statut | Définition | Preuve minimale | Effet sur Sufficiency Policy |
|---|---|---|---|
| DEPENDENT | les Evidences partagent une même contribution informationnelle pertinente ou une relation de dérivation confirmée | identité commune, attribution, copie, syndication, primaire commune ou publisher commun selon Policy | une seule unité de contribution pour ce Claim |
| INDEPENDENT_CONFIRMED | la Policy de domaine établit positivement que les contributions reposent sur des origines informationnelles distinctes | justification vérifiable adaptée au Claim, avec provenance suffisante | peut satisfaire une exigence de diversité |
| INDEPENDENCE_UNKNOWN | ni dépendance ni indépendance ne sont démontrées | informations insuffisantes, ambiguës ou contradictoires | Evidence peut être admise, mais ne compte pas lorsque la Policy exige indépendance confirmée |

DEPENDENT n’indique pas qu’une Evidence est fausse ou inutile. Elle peut
soutenir le contexte ou corroborer matériellement un fait ; elle ne crée pas
une voix épistémique additionnelle.

## 4. Relations normalisées

| Relation | Définition | Proposition | Confirmation | Conséquence |
|---|---|---|---|---|
| DUPLICATE_OF | même document ou contenu matériellement identique | règle, LLM, humain | URL canonique, hash/contenu identique ou revue | DEPENDENT |
| SYNDICATED_FROM | republication attribuée ou reliée à une publication amont | règle, LLM, humain | attribution, lien, métadonnée, accord de syndication | DEPENDENT |
| SAME_PUBLISHER | même entité éditoriale observable | code ou humain | publisher observable ou identité organisationnelle | DEPENDENT par défaut prudent |
| SAME_PRIMARY_SOURCE | deux documents déclarent ou démontrent le même primaire | LLM ou humain | citation, attribution, données/protocole communs | DEPENDENT pour le Claim concerné |
| UNKNOWN_DEPENDENCY | relation pertinente impossible à qualifier | code, LLM ou humain | absence de données suffisantes | INDEPENDENCE_UNKNOWN |
| INDEPENDENT_CONFIRMED | relation positive d’autonomie informationnelle | jamais par simple similarité | INDEPENDENCE_POLICY de domaine ou validation humaine justifiée | utilisable par Sufficiency Policy |

POTENTIAL_CONTRADICTION est séparée : elle concerne les stances envers un
Claim, pas l’indépendance. RELATED_TO et similarité sont également séparées :
elles peuvent demander une investigation, jamais conclure à une dépendance ou
indépendance.

## 5. Éléments techniques et leur rôle exact

| Élément | Ce qu’il établit | Ce qu’il n’établit jamais |
|---|---|---|
| URL | une identité de localisation, parfois une copie exacte | indépendance |
| domaine | une infrastructure ou publisher possible | origine informationnelle distincte |
| plateforme | un canal de diffusion | indépendance documentaire ou épistémique |
| origin | une identité déclarée de source/publisher | indépendance par rapport à une origin différente |
| publisher | une entité éditoriale observable | primaire indépendant face à un autre publisher |
| auteur | un auteur affiché | collecte, sources ou données indépendantes |
| langue | une forme rédactionnelle | traduction indépendante |
| collecte distincte | deux événements de récupération | deux faits distincts |
| provenance complète | le chemin d’acquisition | indépendance sans analyse de source |
| absence de provenance | une limite d’audit | dépendance ou indépendance certaine |

Origin reste utile comme preuve positive de SAME_PUBLISHER ou de même origine
technique, donc de DEPENDENT. Deux origins distinctes restent
INDEPENDENCE_UNKNOWN, y compris si les documents sont très différents.

## 6. Cas documentaires

### 6.1 Republication, résumé, citation et syndication

Une republication explicite, une syndication attribuée, une citation qui porte
le fait central, une traduction fidèle, ou un résumé dérivé sont DEPENDENT du
primaire pour ce Claim. Une reformulation sans attribution ne devient pas
indépendante : elle reste INDEPENDENCE_UNKNOWN, sauf autre preuve.

Une citation ne rend pas automatiquement tout le document dépendant. Elle est
DEPENDENT seulement pour la proposition dont le contenu provient de cette
citation. Le même document peut apporter une Evidence indépendante pour un
autre Claim s’il présente une observation directe propre, explicitement
distinguable.

### 6.2 Source primaire commune

Deux journalistes, sites, domaines, langues ou plateformes peuvent couvrir le
même événement depuis la même dépêche, jeu de données, communiqué ou
témoignage. Lorsqu’elle est établie, la primaire commune impose
SAME_PRIMARY_SOURCE et DEPENDENT pour le Claim correspondant.

Deux mesures distinctes, collectées séparément avec protocole et provenance
auditables, peuvent devenir INDEPENDENT_CONFIRMED seulement si une Policy de
domaine le permet et enregistre sa justification.

### 6.3 Source inaccessible après collecte

Une source devenue inaccessible ne change ni l’Observation conservée, ni la
relation déjà confirmée. Elle peut empêcher de confirmer une relation nouvelle
et laisse alors INDEPENDENCE_UNKNOWN ; elle ne permet pas de présumer
l’indépendance.

## 7. Conditions positives de INDEPENDENT_CONFIRMED

La présente Policy ne définit pas une règle universelle de confirmation. Elle
définit le contrat minimal qu’une future règle de domaine doit satisfaire :

1. identifier le Claim et le type de contribution évalué ;
2. identifier les deux unités comparées ;
3. documenter l’absence de primaire commune pertinente ou documenter des
   primaires distincts ;
4. démontrer que les observations ont été produites ou recueillies
   indépendamment pour ce Claim ;
5. conserver une justification, son auteur ou mécanisme, et sa version ;
6. ne reposer sur aucun score de similarité, nombre de sources ou différence
   technique seule.

Sans les six éléments, le statut est INDEPENDENCE_UNKNOWN. Une validation
humaine peut fournir cette justification ; elle doit être historisée et ne pas
être remplacée par un booléen anonyme.

## 8. Consommation par la Sufficiency Policy

- PRIMARY_FACT peut être SUPPORTÉ par une Evidence primaire authentifiée
  unique, sans exiger indépendance inter-source ; la question est un fait
  borné que ce primaire peut établir.
- GENERALIZED_CLAIM ne peut compter une contribution dans une exigence de
  diversité que si elle est INDEPENDENT_CONFIRMED.
- SPECIALIZED_CLAIM dépend de sa Policy spécialisée ; en absence de règle, il
  reste UNKNOWN.
- DEPENDENT limite le comptage à une seule unité. Les autres Evidences restent
  dans l’audit et peuvent révéler contexte ou contradiction.
- INDEPENDENCE_UNKNOWN bloque toute conclusion qui exige diversité confirmée,
  mais n’oblige pas à rejeter l’Evidence.

## 9. Audit des mécanismes historiques

| Mécanisme historique | Constat | Décision cible |
|---|---|---|
| origin | fusionne correctement même origin dans build_source_families | conserver comme indice positif de dépendance, jamais comme indépendance inverse |
| _domain | independent_families assimile domaine différent à famille indépendante | ne pas réutiliser comme preuve d’indépendance |
| build_source_families | même origin ou SequenceMatcher sur articles | relation de dépendance candidate ; similarité seule non concluante hors duplication vérifiable |
| independent_families | même domaine ou extrait exactement identique | conserver seulement la détection de répétition technique ; pas l’inférence domaine différent |
| Jaccard | proximité lexicale | diagnostic ou proposition de relation seulement |
| SequenceMatcher | similarité de chaîne | proposition de DUPLICATE_OF, confirmée par règle ou humain |
| déduplication | réduit des copies | garder relation explicite et raison |
| source family count | compte des regroupements techniques | diagnostic, jamais preuve de diversité |
| plateformes | diversité de canal | provenance, jamais indépendance |
| provenance Phase 38 | chaîne intention, requête, run et document | conserver nativement, insuffisante seule pour indépendance |
| syndication | partiellement détectée par texte/origin | centraliser dans SYNDICATED_FROM et SAME_PRIMARY_SOURCE |

Le système historique transforme implicitement différence technique en
indépendance dans independent_families : un domaine différent sans texte
exactement identique devient une autre famille. Cette inférence est interdite
dans le noyau cible. Il existe aussi une perte de granularité : Evidence et
consolidation ne conservent pas toujours origin/provenance complète ; le futur
modèle persistant devra la préserver.

## 10. Scénarios de red-team

| # | Observations et provenance | Relation proposée | Statut final | Raison | Conséquence Policy |
|---|---|---|---|---|---|
| R01 | même URL, même contenu | DUPLICATE_OF | DEPENDENT | identité identique | une unité |
| R02 | URLs différentes, contenu identique | DUPLICATE_OF | DEPENDENT | copie vérifiable | une unité |
| R03 | URLs différentes, même domaine | SAME_PUBLISHER | DEPENDENT | publisher commun prudent | une unité |
| R04 | domaines différents, contenu identique | DUPLICATE_OF | DEPENDENT | copie inter-site | une unité |
| R05 | domaines différents, contenu différent, pas d’attribution | UNKNOWN_DEPENDENCY | INDEPENDENCE_UNKNOWN | différence technique seule | ne pas compter diversité |
| R06 | même publisher, auteurs différents | SAME_PUBLISHER | DEPENDENT | organisation commune | une unité |
| R07 | publishers différents, même communiqué attribué | SYNDICATED_FROM | DEPENDENT | primaire commune | une unité |
| R08 | publishers différents, primaire inconnue | UNKNOWN_DEPENDENCY | INDEPENDENCE_UNKNOWN | absence de preuve positive | bloque diversité |
| R09 | republication avec lien canonique | SYNDICATED_FROM | DEPENDENT | attribution explicite | une unité |
| R10 | traduction attribuée | SYNDICATED_FROM | DEPENDENT | dérivée du texte initial | une unité |
| R11 | résumé attribué d’une étude | SAME_PRIMARY_SOURCE | DEPENDENT pour résultat cité | même étude | une unité sur ce Claim |
| R12 | citation secondaire et observation directe distincte | SAME_PRIMARY_SOURCE partiel | dépendant seulement pour fait cité | scopes distincts | scinder Evidences |
| R13 | deux mesures avec protocoles, échantillons et primaires distincts | INDEPENDENT_CONFIRMED | INDEPENDENT_CONFIRMED | justification de domaine positive | diversité possible |
| R14 | auteurs différents sur même jeu de données | SAME_PRIMARY_SOURCE | DEPENDENT | données communes | une unité sur résultat |
| R15 | organisations différentes, méthodes non connues | UNKNOWN_DEPENDENCY | INDEPENDENCE_UNKNOWN | organisation ≠ indépendance | bloque diversité |
| R16 | deux observations même événement, dépêches non attribuées | UNKNOWN_DEPENDENCY | INDEPENDENCE_UNKNOWN | primaire non identifiée | bloque diversité |
| R17 | deux phénomènes distincts, même thème lexical | aucune relation | INDEPENDENCE_UNKNOWN entre sources | pas même Claim sans pertinence | non comptable |
| R18 | provenance intention/requête/run incomplète | UNKNOWN_DEPENDENCY | INDEPENDENCE_UNKNOWN | audit incomplet | peut bloquer Policy |
| R19 | supports et réfutations, même primaire | SAME_PRIMARY_SOURCE + contradiction | DEPENDENT | statut de dépendance distinct de stance | une unité contradictoire |
| R20 | duplication parfaite sous nouveaux domaines | DUPLICATE_OF | DEPENDENT | contenu identique | une unité |
| R21 | reformulation sans attribution | UNKNOWN_DEPENDENCY | INDEPENDENCE_UNKNOWN | similarité ne confirme pas primaire | bloque diversité |
| R22 | source inaccessible, copie conservée | DUPLICATE_OF si preuve locale | DEPENDENT | Observation disponible | une unité |
| R23 | origin absent, même texte | DUPLICATE_OF | DEPENDENT | texte vérifiable | une unité |
| R24 | origins distinctes, communiqué commun établi | SAME_PRIMARY_SOURCE | DEPENDENT | primaire commune | une unité |
| R25 | plusieurs passages d’une même source | SAME_PUBLISHER | DEPENDENT | une même unité source | pas plusieurs voix |
| R26 | plateformes différentes, même vidéo découpée | DUPLICATE_OF ou SYNDICATED_FROM | DEPENDENT | même contenu source | une unité |
| R27 | deux collectes indépendantes du même URL | DUPLICATE_OF | DEPENDENT | collecte ≠ production indépendante | une unité |

## 11. Test de simplicité

Le modèle n’exige que trois statuts, six relations utiles et une règle par
défaut : sans justification positive, INDEPENDENCE_UNKNOWN.

Les concepts supprimés sont score d’indépendance, confiance dérivée de nombre
de domaines, famille assimilée à preuve, et toute règle inverse de origin ou
domain. Similarité reste un capteur de relation candidate, non une décision.

## 12. Points non résolus

- Les critères de confirmation positive doivent être définis par domaine dans
  une future INDEPENDENCE_POLICY spécialisée.
- SAME_PUBLISHER est un défaut prudent ; certains Claims peuvent nécessiter
  une granularité organisationnelle plus précise.
- La distinction entre résumé interprétatif et observation directe demande
  parfois arbitrage humain.
- La conservation de preuves de provenance doit être détaillée dans le modèle
  persistant, sans inventer de provenance manquante.

