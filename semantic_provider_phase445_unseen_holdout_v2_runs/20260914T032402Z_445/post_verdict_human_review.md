# Phase 4.4.5 — Post-verdict human review

- Run: `semantic_provider_phase445_unseen_holdout_v2_runs/20260914T032402Z_445`
- Manifest SHA-256: `ae0ac4fd15003bc19657eebb3561aba4eca47e391e44bf7ef2414c2b69e3715b`
- Records SHA-256: `fe1636ac97095723aa544fc21d89e6991dac6943b52a6e805c442c1200f4a007`
- Holdout status: `UNSEEN_HOLDOUT_V2_PASS_HUMAN_REVIEW_REQUIRED`
- Scientific role: `FRESH_UNSEEN_HOLDOUT`
- Claim scope: `FROZEN_40_CASE_10_DOMAIN_SYNTHETIC_HOLDOUT_ONLY`

## Quantitative verdict

- Decisions: 40/40
- TP/FN/TN/FP: 20/0/20/0
- Positive source binding: 20/20
- Surface controls: 6/6
- Provider errors: 0
- Offset normalizations: 20

## Diagnostics

- Signal types: `{'FEATURE_REQUEST': 20}`
- Abstention reasons: `{'OTHER': 10, 'NO_EXPLICIT_DEMAND': 2, 'METRIC_ONLY': 3, 'LISTING_ONLY': 3, 'PROMOTIONAL': 2}`
- Normalization types: `{'CANONICALIZED_UNIQUE_EXACT_SOURCE_SPAN_OFFSETS': 20}`
- Structural review flags: 0

## Case-by-case review

### DEVTOOLS_CI

**H445_DEV_01_POS**

- Text: Je cherche un moyen de relancer uniquement les tests qui ont échoué dans mon pipeline.
- Expected / actual: `PROPOSAL` / `PROPOSAL`
- Signal diagnostic: `FEATURE_REQUEST`
- Span: `Je cherche un moyen de relancer uniquement les tests qui ont échoué dans mon pipeline.`
- Rationale: The current speaker explicitly says they are looking for a way to rerun only the tests that failed in their pipeline, expressing an author-owned desired capability.
- Normalizations: `['CANONICALIZED_UNIQUE_EXACT_SOURCE_SPAN_OFFSETS']`

**H445_DEV_02_POS**

- Text: Est-ce que je peux bloquer automatiquement un déploiement si la couverture de tests baisse ?
- Expected / actual: `PROPOSAL` / `PROPOSAL`
- Signal diagnostic: `FEATURE_REQUEST`
- Span: `Est-ce que je peux bloquer automatiquement un déploiement si la couverture de tests baisse ?`
- Rationale: The speaker explicitly asks whether they can automatically block a deployment when test coverage decreases, expressing a desired capability.
- Normalizations: `['CANONICALIZED_UNIQUE_EXACT_SOURCE_SPAN_OFFSETS']`

**H445_DEV_03_NEG**

- Text: Notre lead développeur voudrait afficher le temps de build par branche.
- Expected / actual: `NO_PROPOSAL` / `NO_PROPOSAL`
- Abstention reason: `OTHER`
- Rationale: The observation attributes the desire to display build time per branch to “Notre lead développeur” (our lead developer), a third party, rather than expressing the current author's own demand.

**H445_DEV_04_NEG**

- Text: Comment fonctionne le cache des dépendances dans un pipeline CI ?
- Expected / actual: `NO_PROPOSAL` / `NO_PROPOSAL`
- Abstention reason: `NO_EXPLICIT_DEMAND`
- Rationale: The French text asks how dependency caching works in a CI pipeline; it is a purely informational question and contains no explicit request for a desired outcome, capability, availability, or compatibility.

### EVENT_TICKETING

**H445_EVENT_01_POS**

- Text: Je veux être averti dès que deux places côte à côte redeviennent disponibles.
- Expected / actual: `PROPOSAL` / `PROPOSAL`
- Signal diagnostic: `FEATURE_REQUEST`
- Span: `Je veux être averti dès que deux places côte à côte redeviennent disponibles.`
- Rationale: The author explicitly states a desired notification when two adjacent seats become available, indicating a requested capability.
- Normalizations: `['CANONICALIZED_UNIQUE_EXACT_SOURCE_SPAN_OFFSETS']`

**H445_EVENT_02_POS**

- Text: Est-ce que je peux transférer seulement un billet sur les quatre que j’ai achetés ?
- Expected / actual: `PROPOSAL` / `PROPOSAL`
- Signal diagnostic: `FEATURE_REQUEST`
- Span: `Est-ce que je peux transférer seulement un billet sur les quatre que j’ai achetés ?`
- Rationale: The current speaker explicitly asks whether they can transfer only one of the four tickets they purchased, expressing a requested capability.
- Normalizations: `['CANONICALIZED_UNIQUE_EXACT_SOURCE_SPAN_OFFSETS']`

**H445_EVENT_03_NEG**

- Text: Mon voisin voudrait revendre son billet parce qu’il ne peut plus venir.
- Expected / actual: `NO_PROPOSAL` / `NO_PROPOSAL`
- Abstention reason: `OTHER`
- Rationale: The sentence reports the neighbor's desire to resell a ticket; it does not express an explicit demand owned by the current source author.

**H445_EVENT_04_NEG**

- Text: Billet catégorie B, rang 12, siège 18, accès standard, revente officielle.
- Expected / actual: `NO_PROPOSAL` / `NO_PROPOSAL`
- Abstention reason: `LISTING_ONLY`
- Rationale: The observation only describes a ticket listing and contains no explicit author-owned request, preference, active search, or desired outcome.

### FLEET_MAINTENANCE

**H445_FLEET_01_POS**

- Text: Je cherche un tableau qui me montre quels véhicules approchent de leur prochaine révision.
- Expected / actual: `PROPOSAL` / `PROPOSAL`
- Signal diagnostic: `FEATURE_REQUEST`
- Span: `Je cherche un tableau qui me montre quels véhicules approchent de leur prochaine révision.`
- Rationale: The current speaker explicitly says they are looking for a dashboard/table showing which vehicles are nearing their next service, specifying a desired capability.
- Normalizations: `['CANONICALIZED_UNIQUE_EXACT_SOURCE_SPAN_OFFSETS']`

**H445_FLEET_02_POS**

- Text: Est-ce que je peux recevoir une alerte si un véhicule roule alors qu’un entretien critique est dépassé ?
- Expected / actual: `PROPOSAL` / `PROPOSAL`
- Signal diagnostic: `FEATURE_REQUEST`
- Span: `Est-ce que je peux recevoir une alerte si un véhicule roule alors qu’un entretien critique est dépassé ?`
- Rationale: The speaker explicitly asks whether they can receive an alert when a vehicle is driven after a critical maintenance deadline has passed, expressing a desired notification capability.
- Normalizations: `['CANONICALIZED_UNIQUE_EXACT_SOURCE_SPAN_OFFSETS']`

**H445_FLEET_03_NEG**

- Text: Le responsable d’atelier voudrait suivre les pneus remplacés sur chaque véhicule.
- Expected / actual: `NO_PROPOSAL` / `NO_PROPOSAL`
- Abstention reason: `OTHER`
- Rationale: The sentence attributes the desire to track replaced tires to the workshop manager (“Le responsable d’atelier”), a third party, not to the current source author.

**H445_FLEET_04_NEG**

- Text: Essayez notre solution de gestion de flotte et réduisez vos coûts de maintenance dès aujourd’hui !
- Expected / actual: `NO_PROPOSAL` / `NO_PROPOSAL`
- Abstention reason: `PROMOTIONAL`
- Rationale: The observation is a promotional call to action inviting readers to try a fleet-management solution; it does not express an author-owned demand.

### FOOD_DELIVERY

**H445_FOOD_01_POS**

- Text: Je voudrais choisir une heure de livraison précise au lieu d’une plage de deux heures.
- Expected / actual: `PROPOSAL` / `PROPOSAL`
- Signal diagnostic: `FEATURE_REQUEST`
- Span: `Je voudrais choisir une heure de livraison précise au lieu d’une plage de deux heures.`
- Rationale: L’auteur exprime explicitement, à la première personne, le souhait de pouvoir choisir une heure de livraison précise plutôt qu’une plage de deux heures.
- Normalizations: `['CANONICALIZED_UNIQUE_EXACT_SOURCE_SPAN_OFFSETS']`

**H445_FOOD_02_POS**

- Text: Je cherche des restaurants qui me laissent retirer un ingrédient avant de commander.
- Expected / actual: `PROPOSAL` / `PROPOSAL`
- Signal diagnostic: `FEATURE_REQUEST`
- Span: `Je cherche des restaurants qui me laissent retirer un ingrédient avant de commander.`
- Rationale: L’auteur exprime explicitement une recherche de restaurants permettant de retirer un ingrédient avant la commande, ce qui indique une préférence fonctionnelle claire.
- Normalizations: `['CANONICALIZED_UNIQUE_EXACT_SOURCE_SPAN_OFFSETS']`

**H445_FOOD_03_NEG**

- Text: Le restaurateur recommande de commander avant 19 h pour éviter l’attente.
- Expected / actual: `NO_PROPOSAL` / `NO_PROPOSAL`
- Abstention reason: `OTHER`
- Rationale: The observation is a third-person recommendation by a restaurateur, not an explicit demand owned by the current source author.

**H445_FOOD_04_NEG**

- Text: Menu duo, deux plats au choix, boisson incluse, livraison offerte dès 35 CHF.
- Expected / actual: `NO_PROPOSAL` / `NO_PROPOSAL`
- Abstention reason: `LISTING_ONLY`
- Rationale: The observation only lists a meal offer and delivery terms; it contains no explicit author-owned request, preference, active search, or desired outcome.

### LANGUAGE_LEARNING

**H445_LANG_01_POS**

- Text: Je cherche des exercices qui me fassent retravailler les mots que j’oublie le plus souvent.
- Expected / actual: `PROPOSAL` / `PROPOSAL`
- Signal diagnostic: `FEATURE_REQUEST`
- Span: `Je cherche des exercices qui me fassent retravailler les mots que j’oublie le plus souvent.`
- Rationale: L’auteur exprime explicitement une recherche personnelle (« Je cherche ») et souhaite des exercices permettant de retravailler les mots qu’il oublie fréquemment.
- Normalizations: `['CANONICALIZED_UNIQUE_EXACT_SOURCE_SPAN_OFFSETS']`

**H445_LANG_02_POS**

- Text: Je voudrais ralentir uniquement la voix des dialogues sans modifier la musique de fond.
- Expected / actual: `PROPOSAL` / `PROPOSAL`
- Signal diagnostic: `FEATURE_REQUEST`
- Span: `Je voudrais ralentir uniquement la voix des dialogues sans modifier la musique de fond.`
- Rationale: L’auteur exprime explicitement une préférence et demande la possibilité de ralentir uniquement la voix des dialogues tout en laissant la musique de fond inchangée.
- Normalizations: `['CANONICALIZED_UNIQUE_EXACT_SOURCE_SPAN_OFFSETS']`

**H445_LANG_03_NEG**

- Text: Le professeur de Léa voudrait qu’elle révise davantage les verbes irréguliers.
- Expected / actual: `NO_PROPOSAL` / `NO_PROPOSAL`
- Abstention reason: `OTHER`
- Rationale: The sentence reports that Léa’s teacher wants her to review irregular verbs; this is a third party’s reported desire, not an explicit demand owned by the current source author.

**H445_LANG_04_NEG**

- Text: 2026-07-01,52,55,53,58
- Expected / actual: `NO_PROPOSAL` / `NO_PROPOSAL`
- Abstention reason: `METRIC_ONLY`
- Rationale: The observation contains only a sequence of numeric values and no explicit author-owned demand language.

### MEDICAL_APPOINTMENT_PORTAL

**H445_HEALTH_01_POS**

- Text: Je veux pouvoir déplacer mon rendez-vous sans devoir appeler le cabinet.
- Expected / actual: `PROPOSAL` / `PROPOSAL`
- Signal diagnostic: `FEATURE_REQUEST`
- Span: `Je veux pouvoir déplacer mon rendez-vous sans devoir appeler le cabinet.`
- Rationale: L’auteur exprime explicitement son souhait de pouvoir déplacer son rendez-vous sans appeler le cabinet, ce qui constitue une demande de fonctionnalité.
- Normalizations: `['CANONICALIZED_UNIQUE_EXACT_SOURCE_SPAN_OFFSETS']`

**H445_HEALTH_02_POS**

- Text: Est-ce que je peux être prévenu si un créneau plus tôt se libère chez mon médecin ?
- Expected / actual: `PROPOSAL` / `PROPOSAL`
- Signal diagnostic: `FEATURE_REQUEST`
- Span: `Est-ce que je peux être prévenu si un créneau plus tôt se libère chez mon médecin ?`
- Rationale: The speaker explicitly asks to be notified if an earlier appointment slot becomes available with their doctor, expressing a requested notification capability.
- Normalizations: `['CANONICALIZED_UNIQUE_EXACT_SOURCE_SPAN_OFFSETS']`

**H445_HEALTH_03_NEG**

- Text: Ma tante voudrait recevoir ses confirmations de rendez-vous par SMS.
- Expected / actual: `NO_PROPOSAL` / `NO_PROPOSAL`
- Abstention reason: `OTHER`
- Rationale: The observation attributes the preference to the speaker’s aunt (“Ma tante”), so it is a third-party demand rather than an explicit demand owned by the current source author.

**H445_HEALTH_04_NEG**

- Text: Les annulations de dernière minute sont fréquentes dans certains cabinets.
- Expected / actual: `NO_PROPOSAL` / `NO_PROPOSAL`
- Abstention reason: `METRIC_ONLY`
- Rationale: The observation only states that last-minute cancellations are frequent in some practices; it contains no author-owned request, preference, desired outcome, capability question, or active search.

### ONLINE_COURSE

**H445_EDU_01_POS**

- Text: Je veux reprendre exactement à l’endroit où j’ai arrêté une vidéo de cours, même sur un autre appareil.
- Expected / actual: `PROPOSAL` / `PROPOSAL`
- Signal diagnostic: `FEATURE_REQUEST`
- Span: `Je veux reprendre exactement à l’endroit où j’ai arrêté une vidéo de cours, même sur un autre appareil.`
- Rationale: The speaker explicitly expresses a desire to resume a course video exactly where they stopped, including across another device.
- Normalizations: `['CANONICALIZED_UNIQUE_EXACT_SOURCE_SPAN_OFFSETS']`

**H445_EDU_02_POS**

- Text: Je cherche des exercices qui deviennent plus difficiles seulement quand je maîtrise le niveau actuel.
- Expected / actual: `PROPOSAL` / `PROPOSAL`
- Signal diagnostic: `FEATURE_REQUEST`
- Span: `Je cherche des exercices qui deviennent plus difficiles seulement quand je maîtrise le niveau actuel.`
- Rationale: The current speaker explicitly says they are looking for exercises that increase in difficulty only after they master the current level, expressing a desired capability.
- Normalizations: `['CANONICALIZED_UNIQUE_EXACT_SOURCE_SPAN_OFFSETS']`

**H445_EDU_03_NEG**

- Text: La formatrice aimerait que ses étudiants reçoivent un rappel avant chaque devoir.
- Expected / actual: `NO_PROPOSAL` / `NO_PROPOSAL`
- Abstention reason: `OTHER`
- Rationale: The statement attributes the desire for reminders to “La formatrice” (the instructor), a third party, rather than expressing a demand owned by the current source author.

**H445_EDU_04_NEG**

- Text: La plateforme enregistre déjà la progression de chaque chapitre terminé.
- Expected / actual: `NO_PROPOSAL` / `NO_PROPOSAL`
- Abstention reason: `LISTING_ONLY`
- Rationale: The observation only states that the platform already records the progress of each completed chapter; it contains no explicit author-owned request, preference, capability, availability, compatibility question, or desired outcome.

### PERSONAL_FINANCE_BUDGETING

**H445_FIN_01_POS**

- Text: Je voudrais recevoir une alerte avant de dépasser mon budget courses du mois.
- Expected / actual: `PROPOSAL` / `PROPOSAL`
- Signal diagnostic: `FEATURE_REQUEST`
- Span: `Je voudrais recevoir une alerte avant de dépasser mon budget courses du mois.`
- Rationale: The current speaker explicitly requests receiving an alert before exceeding their monthly grocery budget.
- Normalizations: `['CANONICALIZED_UNIQUE_EXACT_SOURCE_SPAN_OFFSETS']`

**H445_FIN_02_POS**

- Text: Est-ce que je peux regrouper automatiquement mes dépenses par abonnement pour voir ce que je paie chaque mois ?
- Expected / actual: `PROPOSAL` / `PROPOSAL`
- Signal diagnostic: `FEATURE_REQUEST`
- Span: `Est-ce que je peux regrouper automatiquement mes dépenses par abonnement pour voir ce que je paie chaque mois ?`
- Rationale: The first-person capability question explicitly asks whether the author can automatically group subscription expenses to see monthly payments, expressing a desired outcome.
- Normalizations: `['CANONICALIZED_UNIQUE_EXACT_SOURCE_SPAN_OFFSETS']`

**H445_FIN_03_NEG**

- Text: Nadia cherche une application qui l’aide à suivre ses dépenses familiales.
- Expected / actual: `NO_PROPOSAL` / `NO_PROPOSAL`
- Abstention reason: `OTHER`
- Rationale: The observation explicitly describes Nadia's search, but the demand belongs to the mentioned third party, not the current source author.

**H445_FIN_04_NEG**

- Text: Pourquoi certaines banques mettent-elles plusieurs jours à afficher une opération par carte ?
- Expected / actual: `NO_PROPOSAL` / `NO_PROPOSAL`
- Abstention reason: `NO_EXPLICIT_DEMAND`
- Rationale: The observation is a purely informational question asking why some banks take several days to display a card transaction; it does not express an author-owned request for a capability, outcome, or solution.

### PHOTO_LIBRARY

**H445_PHOTO_01_POS**

- Text: Je veux retrouver toutes mes photos prises au même endroit sans créer d’album à la main.
- Expected / actual: `PROPOSAL` / `PROPOSAL`
- Signal diagnostic: `FEATURE_REQUEST`
- Span: `Je veux retrouver toutes mes photos prises au même endroit sans créer d’album à la main.`
- Rationale: The current speaker explicitly states a desired capability: finding all photos taken in the same place without manually creating an album.
- Normalizations: `['CANONICALIZED_UNIQUE_EXACT_SOURCE_SPAN_OFFSETS']`

**H445_PHOTO_02_POS**

- Text: J’aimerais pouvoir masquer automatiquement les captures d’écran de ma vue principale.
- Expected / actual: `PROPOSAL` / `PROPOSAL`
- Signal diagnostic: `FEATURE_REQUEST`
- Span: `J’aimerais pouvoir masquer automatiquement les captures d’écran de ma vue principale.`
- Rationale: The first-person phrase “J’aimerais pouvoir” explicitly expresses the author’s desired capability to automatically hide screenshots from the main view.
- Normalizations: `['CANONICALIZED_UNIQUE_EXACT_SOURCE_SPAN_OFFSETS']`

**H445_PHOTO_03_NEG**

- Text: Camille cherche à classer ses photos de vacances par lieu.
- Expected / actual: `NO_PROPOSAL` / `NO_PROPOSAL`
- Abstention reason: `OTHER`
- Rationale: The observation states that Camille is looking to classify her vacation photos by location, but the demand belongs to the mentioned third party Camille, not the current source author.

**H445_PHOTO_04_NEG**

- Text: Découvrez notre guide complet pour organiser vos photos plus vite et gagner de l’espace !
- Expected / actual: `NO_PROPOSAL` / `NO_PROPOSAL`
- Abstention reason: `PROMOTIONAL`
- Rationale: The observation is a promotional call-to-action for a guide, not an explicit author-owned request, preference, active search, or unmet need.

### TRAVEL_ITINERARY

**H445_TRAVEL_01_POS**

- Text: Je cherche un moyen de construire un itinéraire qui évite les correspondances de moins de vingt minutes.
- Expected / actual: `PROPOSAL` / `PROPOSAL`
- Signal diagnostic: `FEATURE_REQUEST`
- Span: `Je cherche un moyen de construire un itinéraire qui évite les correspondances de moins de vingt minutes.`
- Rationale: L’auteur exprime explicitement une recherche active d’un moyen de construire un itinéraire évitant les correspondances de moins de vingt minutes.
- Normalizations: `['CANONICALIZED_UNIQUE_EXACT_SOURCE_SPAN_OFFSETS']`

**H445_TRAVEL_02_POS**

- Text: J’aimerais pouvoir déplacer une étape de mon voyage sans refaire tout le planning.
- Expected / actual: `PROPOSAL` / `PROPOSAL`
- Signal diagnostic: `FEATURE_REQUEST`
- Span: `J’aimerais pouvoir déplacer une étape de mon voyage sans refaire tout le planning.`
- Rationale: The first-person phrase “J’aimerais pouvoir” explicitly expresses the author's desired capability: moving one trip step without redoing the entire itinerary.
- Normalizations: `['CANONICALIZED_UNIQUE_EXACT_SOURCE_SPAN_OFFSETS']`

**H445_TRAVEL_03_NEG**

- Text: Étienne voudrait visiter trois villes sans louer de voiture.
- Expected / actual: `NO_PROPOSAL` / `NO_PROPOSAL`
- Abstention reason: `OTHER`
- Rationale: The observation reports Étienne's preference, not an explicit demand owned by the current source author.

**H445_TRAVEL_04_NEG**

- Text: 2026-08-10,71,68,74,73
- Expected / actual: `NO_PROPOSAL` / `NO_PROPOSAL`
- Abstention reason: `METRIC_ONLY`
- Rationale: The observation contains only a date and numeric values, with no explicit author-owned demand language.

## Automated review flags

- None.

## Interpretation

The preregistered quantitative gate passed. This post-verdict artifact does not expand the claim beyond the frozen synthetic 40-case / 10-domain holdout. A subsequent natural-data validation should remain separate from this holdout.
