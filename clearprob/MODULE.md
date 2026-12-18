# Module clearprob — fiche
- But : bilan d'auto-apprentissage `/clearprob` ; extrait de la discussion les compétences de résolution de problème et les range après accord.
- Type : skill utilisateur unique, sans copie chez les sections.
- Version : v1.0 (déployée le JJ/MM/AAAA)
- Applicable à la gardienne : oui.
- Clients cibles : toutes les sections.
- Lancement : par l'utilisateur (`/clearprob`), ou par Claude seulement lors du contrôle de fin de projet (règle générale sur la fin de projet) ; les règles retenues restent toujours le choix de l'utilisateur.
- Fichiers chez le client : aucun obligatoire ; adaptation facultative dans `.claude/clearprob-local.md` du dossier de travail, sinon du premier dossier parent qui en a un, sans remonter au-dessus du dossier de la section (lu directement par son chemin ; lecture à autoriser dans `~/.claude/settings.json`, règle `Read` sur `<RACINE>/*/.claude/clearprob-local.md`) ; règles produites dans `CLAUDE.local.md`, partie `## CLEARprob`, chacune avec sa preuve datée et son identifiant `[L-nn]`. Session lancée par une autre : règle ou ajustement d'un fichier parent transmis à la session mère. Essais échoués vérifiés, sans règle réutilisable : `impasses.md` à la racine de la section (créé à la première entrée, 40 lignes au plus, entretenu à l'étape Arbitrer), consulté avant un nouvel essai par la règle commune C-05.
- Examens des règles de `## CLEARprob` (faits pendant le bilan, signalés par le relevé de la gardienne) : à 15 jours, appliquée et comprise ? à 30 jours, confirmée par un cas revenu ou une observation ? à 60 jours sans confirmation : la situation s'est-elle représentée ? non → la règle est déplacée dans la mémoire du projet, au lieu d'être retirée. Chaque examen fait est noté `; ex. N j` dans la preuve.
- Copie chargée : `~/.claude/skills/clearprob/SKILL.md`, recopiée par `publier_module.py clearprob`.
- Lignes chargées en permanence : aucune pour le skill ; 12 au plus par section (partie `## CLEARprob`).
- Dépendances : global (partie Observations du fichier à la demande).
- Installation et mise à jour : `DEPLOIEMENT.md`. Propositions reçues et origine des règles : `suivi.md` (skill livré : « d'origine », voir `../ORIGINE.md`).

## Versions (format : version · date · changements · pilote)
- v1.0 · d'origine · skill de déploiement d'une gardienne vierge · —
