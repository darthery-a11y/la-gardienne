# Déploiement de clearprob
1. Modifier `SKILL.md` (skill utilisateur unique) ; mettre à jour `MODULE.md`.
2. Accord de l'utilisateur sur le texte complet.
3. `python modele/publier_module.py clearprob -m "<raison>" --version vX.Y` : version dans l'en-tête de `SKILL.md` (« Skill utilisateur vX.Y »), copie vers `~/.claude/skills/clearprob/SKILL.md`, identité vérifiée, version dans `MODULE.md`, contrôle, registre, commit. Ajouter à la main la ligne de la version dans le tableau de `MODULE.md`.
4. Nouvelle section : rien à installer. Adaptation locale facultative dans `.claude/clearprob-local.md` (écrite par la section) ; règles locales dans la partie « ## CLEARprob » de son `CLAUDE.local.md`.
