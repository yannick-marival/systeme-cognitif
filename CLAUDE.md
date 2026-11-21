# Règles pour Claude Code

## Fichiers et données : aucune suppression non validée

- Ne jamais supprimer, déplacer, renommer ou écraser un fichier ou un dossier sans mon accord explicite dans la conversation en cours. Un accord donné dans une session précédente ne vaut pas pour la suivante.
- Tout nettoyage passe par `git rm` dans un commit dédié, avec un message qui explique ce qui est retiré et pourquoi. Jamais de `rm`, `git clean`, `git restore .`, `git checkout -- .` ni `git add -A` sans accord explicite.
- Ne jamais toucher aux données ignorées par git : elles n'existent nulle part ailleurs. Notamment `opportunity_imports/`, `first_real_discovery_runs/`, `candidate_investigation_runs/`, `semantic_shadow_runs/`, `second_market_pilot/*/opportunity_imports/`, `second_market_pilot/*/runs/`, `benchmark/_*harvest*.json`, `semantic_provider_*_runs/` (voir `.gitignore`).
- Les tests n'écrivent jamais dans `memory/`, `opportunity_data/` ni dans aucun dossier de données réel : ils utilisent `tmp_path`. `tests/conftest.py` redirige les chemins `memory/` vers un dossier temporaire et fait échouer la session si `memory/` ou `opportunity_data/` sont modifiés : ne pas désactiver cette garde.

## Rapports

- Un résultat de tests se rapporte tel quel : nombre de tests passés et échoués, et la liste des échecs. Ne jamais attribuer un échec à une cause (par exemple « fichiers supprimés intentionnellement ») sans l'avoir vérifiée.
