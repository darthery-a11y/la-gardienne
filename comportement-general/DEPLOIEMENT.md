# Déploiement de comportement-general
1. Écrire la version dans `CLAUDE-global.md` (identifiants `[G-xx]`) ; contrôler le budget de lignes ; mettre à jour `MODULE.md`.
2. Accord de l'utilisateur sur le texte complet.
3. `python modele/publier_module.py global -m "<raison>" --version vX.Y` : copie de `CLAUDE-global.md` et `regles-a-la-demande.md` vers `~/.claude/`, identité vérifiée, version dans `MODULE.md`, `controle.py --toutes`, registre, commit. Ajouter à la main la ligne de la version dans le tableau de `MODULE.md`.
4. Chercher par grep l'ancien numéro de version dans `modele/` et le corriger là où il désigne la version courante.
5. Aucune diffusion : toutes les sessions chargent le global à leur démarrage ou après `/clear`. Message court à l'éventuel bot de suivi des modules (facultatif).
6. Relevé des observations : `modele/observations.md`, script `modele/releve_observations.py` (PROTOCOLE.md, « Messages »).
