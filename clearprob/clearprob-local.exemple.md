# Adaptation de /clearprob à la section (exemple)

Fichier facultatif, lu par le skill `clearprob` au début de chaque bilan. À copier dans une section sous le nom `.claude/clearprob-local.md`, puis à adapter. Absent : le skill suit ses étapes génériques. Ne change jamais les étapes C-L-É-A-R ni les critères d'évaluation : il ne fait que les préciser pour la section.

## Événements propres à la section (étape C)
- Export refusé par le site du fournisseur (format ou taille).
- Écart entre le total calculé et le total de la source.

## Emplacements réels (étape A)
- Procédures de la section : `CLAUDE.md` de la section.
- Mémoire du projet : dossier mémoire de Claude Code pour ce dossier.
- Skill de la section : `.claude/skills/<nom>/SKILL.md`.

## Exemples de règles
- Quand un total calculé diffère de celui de la source, chercher d'abord les lignes en double (au lieu de corriger le calcul).
- Quand un export échoue, réduire la période avant de changer de format (au lieu de tout reprendre).
