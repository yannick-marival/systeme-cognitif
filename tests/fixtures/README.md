# Fixtures de test

Les fixtures de ce dossier sont **synthétiques**, à une exception près,
`github_real_items.json`. Les fixtures synthétiques ont été construites à
partir des schémas, sans aucune donnée réelle. Voir
`docs/incident-2026-11-21.md` et les README des sous-dossiers.

## `github_real_items.json` : corpus réel GitHub (Phase 42)

201 issues **réelles** passées par `agents/collectors/adapters/github_adapter.py`
(commit `3dd28c3`), au format normalisé de `schemas/item.py`
(`Item.to_dict()`).

- **Collecte :** 2026-11-21, API GitHub publique, avec token en lecture seule.
- **Échantillons :**

  | Requête | Items |
  |---|---|
  | `repo:ollama/ollama is:issue reactions:>=10` | 100 |
  | `repo:immich-app/immich is:issue reactions:>=10` | 100 |
  | `is:issue author:app/renovate "Dependency Dashboard" in:title` | 1 (`AntelopeJS/interface-mongodb#51`) |

- **Filtre `reactions:>=10`, et non un tri par 👍 :** le collecteur gelé impose
  `sort=created`, et l'API ignore un tri écrit dans la requête. On obtient donc
  les issues ayant au moins 10 réactions **de tout type**, classées par date de
  création. 29 des 200 issues ont moins de 10 réactions `+1`.
- **Répartition de `author_role` :**

  | Dépôt | user | team | bot |
  |---|---|---|---|
  | ollama | 99 | 1 | 0 |
  | immich | 81 | 19 | 0 |
  | Renovate | 0 | 0 | 1 |

  `CONTRIBUTOR` est classé `user`.
- **Ce qui n'est PAS versionné :** les réponses brutes de l'API (logins, objets
  `user`, `author_association`). Seuls les champs normalisés sont gardés.
  `author_hash` est salé avec le sel secret local (`AUTHOR_HASH_SALT`, absent du
  dépôt). Les textes sont ceux, publics, des issues ; 7 d'entre eux citent des
  comptes GitHub sous forme de `@mention`.
- **Usage :** test de non-régression du schéma (`tests/test_github_real_items.py`),
  corpus réel pour la Phase 43 (langues) et vérité de référence pour la Phase 45.
- **Instantané :** `lang` et `lang_confidence` reflètent le détecteur au
  2026-11-21. `created_at` n'a que la précision du jour (`T00:00:00Z` est une
  valeur de remplissage). Ne pas régénérer ce fichier sans le dire dans le
  commit.
