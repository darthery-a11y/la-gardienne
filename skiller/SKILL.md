---
name: skiller
description: Bilan de fin de projet ou de tâche répétitive — repère les processus qui méritent un skill et lance skill-creator après accord.
disable-model-invocation: true
---

# Skiller

Lancé uniquement par l'utilisateur (`/skiller`). Ne rien créer sans son accord explicite.

## 1. Repérer les candidats
Parcourir la conversation (et les rapports dans `rapports/` s'il y en a). Un processus mérite un skill si **tous** ces critères sont remplis :
- **Répétition** : déjà fait ≥ 2 fois, ou prévu pour revenir régulièrement.
- **Stabilité** : étapes et règles peu susceptibles de changer d'une fois à l'autre.
- **Coût de réexplication** : il faudrait > ~5 lignes d'instructions ou des pièges connus pour le refaire correctement.
- **Spécificité** : une tâche précise, pas une règle générale.

Écarter :
- Règle valable pour toutes les tâches → CLAUDE.md.
- Fait ou décision ponctuels → mémoire.
- Tâche unique ou exploratoire → rien.

## 2. Vérifier l'existant
- Skills existants : `~/.claude/skills/*/SKILL.md` et `.claude/skills/*/SKILL.md` du projet. Préférer **mettre à jour** un skill proche plutôt qu'en créer un nouveau.
- Mémoires qui couvrent déjà le processus : proposer de les migrer dans le skill puis de les alléger.

## 3. Proposer
Pour chaque candidat, une ligne : nom, déclencheur, contenu, emplacement (global ou projet), mode (auto ou `/nom` seul), coût estimé. Si aucun candidat : le dire en une ligne et s'arrêter.

Choix du mode :
- `disable-model-invocation: true` (0 token permanent, lancé par `/nom`) si le skill est coûteux ou rare.
- Sinon déclenchable par Claude, avec une description précise (quoi + quand), sous ~200 caractères.

Attendre l'accord.

## 4. Créer
Lancer le skill `skill-creator` (selon l'installation : `skill-creator` ou `anthropic-skills:skill-creator`) pour chaque candidat validé, **sans evals ni benchmarks** sauf si l'utilisateur le demande. Corps du SKILL.md court, impératif, avec les pièges connus. Mettre les fichiers volumineux en annexe dans le dossier du skill.

Avant d'alléger une mémoire transcrite : comparer point par point la mémoire et le skill, et ajouter ce qui manque.

Finir par : chemins créés ou modifiés, mémoires à alléger.
