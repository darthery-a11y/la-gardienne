# La gardienne

> **In English.** La gardienne ("the keeper") is a rule system for [Claude Code](https://claude.com/claude-code) when you work across many folders. One dedicated session maintains the shared rules; every other session loads them from a single git-versioned source, so your CLAUDE.md files stop drifting apart. Sessions note which rules help or get in the way, and the keeper uses those notes to improve the rules over time. Includes two skills (`/clearprob`, `/skiller`), a check script and a guided Windows installer (`python installer.py --essai` for a dry run). **The rules and the rest of this README are in French**; Claude understands them whatever language you use with it. MIT licence.

Un système de règles pour [Claude Code](https://claude.com/claude-code), tenu par une session dédiée : **la gardienne**.

Quand on travaille avec Claude Code dans plusieurs dossiers (des « sections » : un projet, un domaine, un client), les règles de comportement se dupliquent, divergent et s'oublient. Ici, une seule session, la gardienne, écrit les règles partagées ; toutes les autres sessions les **chargent** depuis une source unique, versionnée par git. Le système observe aussi ses propres règles : celles qui servent, celles qui gênent, celles qu'il faut reformuler.

## Ce que contient le dépôt
| Élément | Rôle |
|---|---|
| `comportement-general/` | règles **globales**, chargées par toute session (`~/.claude/CLAUDE.md`) + règles lues à la demande (`~/.claude/regles-a-la-demande.md`) |
| `commun/` | règles **communes** à toutes les sections (`<RACINE>/CLAUDE.md`) |
| `blocs/` | règles **optionnelles**, importées par les seules sections qui en ont besoin (ligne `@`) |
| `clearprob/` | skill `/clearprob` : bilan de fin de tâche qui transforme les erreurs et corrections en règles réutilisables, après accord ; `clearprob-local.exemple.md` : adaptation facultative à une section |
| `skiller/` | skill `/skiller` : bilan de fin de projet qui repère les procédures répétées méritant un skill, et le crée après accord |
| `installer.py` | installation guidée sous Windows (chemins, règles, skills, réglage, dépendances), avec mode `--essai` |
| `client/controle.py` | contrôle sans Claude : copies identiques à leur source, imports de blocs autorisés, sessions joignables |
| `publier_module.py` | publication d'une version : recopie, contrôle, registre, commit |
| `generer_registre.py` | état des sections (`REGISTRE.md`, généré) |
| `recalcul_k.py` | recalcul du coefficient k des estimations à partir d'`estimations.md` (affiche, n'écrit rien) |
| `releve_observations.py` | relevé des observations sur les règles (utiles, gênantes, non respectées, jamais citées) |
| `tests-comportement/` | jeu de questions fixes pour tester le global en session neuve |
| `ARCHITECTURE.md`, `PROTOCOLE.md` | cadre et procédures de la gardienne |
| `ORIGINE.md` | ce que veut dire l'estampille « d'origine » des règles livrées |

Les règles sont rédigées en français et à la première personne de l'utilisateur (« je » = l'utilisateur, « tu » = Claude).

## Prérequis
| Dépendance | Obligatoire | À quoi elle sert | Vérifiée par `installer.py` |
|---|---|---|---|
| Windows | pour l'installateur | `installer.py`, tâches planifiées et `winget` sont prévus pour Windows ; macOS et Linux ne sont pas pris en charge (installation à la main ci-dessous, sans tâches planifiées) | — |
| Python 3.10 ou plus récent | oui | tous les scripts (bibliothèque standard seulement, rien à installer avec pip) | arrêt si trop ancien (`winget install --id Python.Python.3.13 -e --source winget`) |
| git | oui | historique des règles, publication par `publier_module.py` | installation proposée : `winget install --id Git.Git -e --source winget --accept-source-agreements --accept-package-agreements` (conditions de winget acceptées après votre accord, sinon winget attendrait une réponse invisible) |
| Claude Code, commande `claude` | oui | approbation des imports externes, ajout de Context7, tests en session neuve | avertissement et explication : `irm https://claude.ai/install.ps1 \| iex` dans PowerShell (ou `winget install --id Anthropic.ClaudeCode -e --source winget`) |

`--source winget` dans chaque commande `winget` : sur une machine neuve, la source `msstore` peut échouer (erreur de certificat `0x8a15005e`).
| Claude Code, application de bureau | conseillée | sessions qui s'écrivent entre elles (`client/sessions.txt`), contrôle des sessions | information seulement |
| Context7 | non (exemple facultatif) | documentation à jour des bibliothèques ; gratuit, sans clé (une clé gratuite relève seulement la limite d'usage) | ajout proposé : `claude mcp add --scope user --transport http context7 https://mcp.context7.com/mcp` |
| `skill-creator` | non | outil appelé par `/skiller` pour écrire un skill | — (fourni avec les skills d'Anthropic ; sinon, `/skiller` propose le skill et vous l'écrivez) |

## Vocabulaire des chemins
Les fichiers utilisent trois noms génériques, à remplacer par vos chemins réels :
- `<RACINE>` : le dossier qui contient toutes vos sections (par exemple `D:/Travail/Claude`).
- `<GARDIENNE>` : le dossier de la gardienne, `<RACINE>/gardienne`.
- `~/.claude/` : le dossier de réglages de Claude Code dans votre dossier personnel.

## Installation guidée (Windows)
1. Créez le dossier de vos sections, par exemple `D:/Travail/Claude`, puis clonez ce dépôt dans `<RACINE>/gardienne/modele/` (ailleurs, l'installateur propose de l'y copier).
2. Dans un terminal, depuis `modele/`, regardez d'abord ce qui serait fait, sans rien écrire ni installer :
   ```
   python installer.py --essai
   ```
3. Puis lancez l'installation : `python installer.py`. Il demande la racine et le dossier de la gardienne, puis, avec une confirmation avant chaque action :
   - vérifie Python, git, la commande `claude` et l'application de bureau ; propose d'installer git par `winget` ; explique comment ajouter `claude` s'il manque ;
   - remplace `<RACINE>` et `<GARDIENNE>` dans les règles et met la date d'installation dans les fiches `MODULE.md` ;
   - copie le global, les règles à la demande, les skills `clearprob` et `skiller` (dans `~/.claude/skills/`) et le fichier commun (`<RACINE>/CLAUDE.md`), après sauvegarde de tout fichier existant dans `<GARDIENNE>/sauvegardes/<date-heure>/` ;
   - crée le `CLAUDE.md` (rôle, renvoi à `modele/PROTOCOLE.md`) et le `CLAUDE.local.md` (règles locales, import du bloc B-REG si la gardienne est sur sa ligne `Clients :`) de la gardienne, sans jamais remplacer un fichier existant ;
   - autorise la lecture de `~/.claude/regles-a-la-demande.md` dans `~/.claude/settings.json` (sauvegardé avant) ;
   - propose d'ajouter Context7 (sans clé) ;
   - propose trois tâches planifiées : relevé des observations le 1er et le 16 du mois à 9 h (deux tâches, « releve 1 » et « releve 16 », car `schtasks` n'accepte qu'un jour par tâche mensuelle ; sortie dans `<GARDIENNE>/releve.txt`), contrôle de toutes les sections le lundi à 9 h (sortie dans `<GARDIENNE>/controle.txt`) ; les scripts lancés sont dans `<GARDIENNE>/taches/` ; les sorties sont en UTF-8 avec BOM, lisibles par `Get-Content` de Windows PowerShell 5.1 comme par PowerShell 7 ; fréquence modifiable dans le Planificateur de tâches (`ARCHITECTURE.md` conseille un contrôle quotidien la première semaine) ;
   - propose d'enregistrer les chemins remplacés dans l'historique git de la gardienne.
   Une réponse autre que « o » laisse l'action de côté (et l'ajoute à la liste « À faire à la main » de la fin) ; refuser le remplacement des chemins ou la copie des règles arrête l'installation.
4. Faites ensuite les étapes de la liste finale : première session dans le dossier de la gardienne, `client/sessions.txt`, approbation des imports externes, contrôle.

Relancer `installer.py` ne refait que ce qui manque. Il ne touche jamais aux autres fichiers de `~/.claude`.

## Installation à la main
1. **Dossiers.** Créez `<RACINE>/gardienne/` et clonez ce dépôt dedans sous le nom `modele` : `<RACINE>/gardienne/modele/`. Les scripts calculent leurs chemins depuis cet emplacement (la racine est le parent du dossier de la gardienne) : gardez cette forme.
2. **Chemins dans les règles.** Dans les fichiers `.md` de `modele/` (sauf `README.md` et `ARCHITECTURE.md`, qui expliquent les noms), remplacez `<RACINE>` et `<GARDIENNE>` par vos chemins réels. Liste des fichiers concernés : `grep -rl "<RACINE>\|<GARDIENNE>" --include=*.md .` dans `modele/`.
3. **Sauvegarde.** Si vous avez déjà un `~/.claude/CLAUDE.md` ou un `<RACINE>/CLAUDE.md`, copiez-les à part : ils vont être remplacés. Reprenez ensuite ce qui vous est propre dans les règles locales (`CLAUDE.local.md`) ou dans les sources de la gardienne.
4. **Lecture des règles à la demande.** Dans `~/.claude/settings.json`, ajoutez à `permissions.allow` : `"Read(~/.claude/regles-a-la-demande.md)"`. Sans cela, les renvois « À la demande » du global sont refusés hors de `~/.claude`.
5. **Dépôt git de la gardienne.** Dans `modele/`, gardez l'historique cloné ou repartez de zéro (`git init`, premier commit) ; `publier_module.py` commite à chaque publication.
6. **Fiches.** Dans `comportement-general/MODULE.md` et `clearprob/MODULE.md`, remplacez `JJ/MM/AAAA` (ligne « Version ») par la date d'installation.
7. **Première publication**, depuis `<RACINE>/gardienne/` (essayez d'abord avec `--dry-run`) :
   ```
   python modele/publier_module.py global -m "Installation" --sans-controle
   python modele/publier_module.py commun -m "Installation" --sans-controle
   python modele/publier_module.py clearprob -m "Installation" --sans-controle
   ```
   Elle recopie : `comportement-general/CLAUDE-global.md` → `~/.claude/CLAUDE.md` ; `comportement-general/regles-a-la-demande.md` → `~/.claude/regles-a-la-demande.md` ; `commun/CLAUDE-commun.md` → `<RACINE>/CLAUDE.md` ; `clearprob/SKILL.md` → `~/.claude/skills/clearprob/SKILL.md`. (Copie à la main possible : mêmes fichiers, mêmes destinations, à l'identique.) Copiez aussi `skiller/SKILL.md` dans `~/.claude/skills/skiller/SKILL.md` : ce skill n'est pas un module publié par la gardienne.
8. **La session gardienne.** Dans `<RACINE>/gardienne/`, créez un `CLAUDE.md`, par exemple :
   ```
   # La gardienne
   ## Rôle
   - Tenir les règles partagées de toutes les sections : sources dans modele/, procédures dans modele/PROTOCOLE.md.
   - Seule session à modifier ~/.claude/CLAUDE.md, ~/.claude/regles-a-la-demande.md, ~/.claude/skills/clearprob/ et <RACINE>/CLAUDE.md, toujours par modele/publier_module.py, après mon accord sur le texte.
   ```
   et un `CLAUDE.local.md` (ses règles locales, et l'import du bloc B-REG si vous le gardez). Ouvrez une session Claude Code dans ce dossier : c'est la gardienne. Donnez-lui les droits d'écriture voulus (dans `<RACINE>/gardienne/.claude/settings.local.json`), en restant maître de chaque autorisation.
9. **Sessions joignables.** Remplissez `client/sessions.txt` (id de chaque session de section, pour que les sessions s'écrivent entre elles).
10. **Vérification.** Ouvrez une session neuve dans une section et vérifiez les points techniques T1 à T5 (`ARCHITECTURE.md`, fin). Puis `python modele/client/controle.py --toutes` et `python modele/generer_registre.py`.

## Ajouter une section
1. Dossier `<RACINE>/<section>/` avec un `CLAUDE.md` (rôle, procédures) et un `CLAUDE.local.md` (titre, règles locales).
2. Elle hérite automatiquement du global et du commun. Pour un bloc optionnel : ajoutez la section à la ligne `Clients :` du bloc (`blocs/<bloc>.md`), puis une ligne d'import dans son `CLAUDE.local.md` : arobase suivie du chemin absolu du bloc, chaque espace précédé de `\`.
3. Approuvez une fois les imports externes : lancez `claude` dans le dossier, répondez « Yes, allow external imports », puis `/exit`.
4. `python modele/client/controle.py "<RACINE>/<section>"` doit finir à 0 écart.

Les lignes `Clients` des blocs livrés nomment des sections fictives (`gardienne`, `section-a`…) : remplacez-les par vos dossiers, ou videz-les.

## Utilisation au quotidien
- Changer une règle : le demander à la gardienne, qui suit `PROTOCOLE.md` (« Changer une règle ») : texte soumis à l'utilisateur, publication, test.
- Proposer une règle depuis une section : message à la gardienne (son id est dans `client/sessions.txt`).
- Tous les 15 jours : `python modele/releve_observations.py` (ou le fichier `releve.txt` de la tâche planifiée), lu par la gardienne ; au même moment, `python modele/recalcul_k.py` propose le coefficient k des estimations recalculé d'après `estimations.md` (rien n'est écrit : la gardienne le soumet à l'utilisateur).

## Les commandes `/clearprob` et `/skiller`
Deux skills lancés seulement par vous, en tapant la commande dans une session Claude Code. Ils ne changent rien sans votre accord.
- **`/clearprob`**, à la fin d'une tâche qui a demandé des détours, des erreurs ou des corrections (de préférence avant de vider la discussion) : il relève ce qui s'est passé, en tire des règles réutilisables, propose pour chacune un emplacement (règles locales de la section, mémoire, message à la gardienne, observation sur une règle existante), puis les écrit après accord. Une section peut l'adapter avec `.claude/clearprob-local.md` (modèle : `clearprob/clearprob-local.exemple.md`).
- **`/skiller`**, à la fin d'un projet ou après une tâche faite plusieurs fois : il repère les procédures qui méritent un skill (répétées, stables, longues à réexpliquer), vérifie les skills et mémoires existants, propose nom, déclencheur et contenu, puis crée le skill après accord, avec `skill-creator` s'il est disponible. `/clearprob` le propose quand il trouve une procédure répétée.

## Tests
Depuis `modele/` :
```
python test_publier.py
python test_releve.py
python client/test_controle.py
python test_installer.py
python test_recalcul_k.py
```
Sous Windows, si un test s'arrête sur une erreur d'affichage (`UnicodeEncodeError`), passez la console en UTF-8 (`$env:PYTHONUTF8=1` dans PowerShell) puis relancez. `test_installer.py` travaille dans un dossier temporaire, avec un dossier personnel et des commandes simulés : il n'installe rien et ne touche pas à votre `~/.claude`.
Jeu de questions sur le comportement (coûteux en tokens, voir son coût avant de lancer) : `tests-comportement/LISEZMOI.md`.

## Origine et licence
Les règles livrées sont des règles « d'origine » : un point de départ issu d'un usage réel, à contrôler chez vous (`ORIGINE.md`). Les parties marquées « exemple facultatif » visent des outils précis : gardez-les, adaptez-les ou retirez-les.

Licence MIT (`LICENSE`).
