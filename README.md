# La gardienne

> **In English.** La gardienne ("the keeper") is a rule system for [Claude Code](https://claude.com/claude-code) when you work across many folders. One dedicated session maintains the shared rules; every other session loads them from a single git-versioned source, so your CLAUDE.md files stop drifting apart. Sessions note which rules help or get in the way; twice a month a report gathers those notes and the keeper proposes, rule by rule, to keep, change or remove it, and you decide. **To start**, download the repository, open one Claude Code session in its folder and type "démarre" ("start"): a guided setup chooses the folders, installs the rules, creates the keeper's folder and asks you to create its session. On a machine where Claude Code is already in use, nothing is lost: your old rules are backed up and stay active, then the keeper inventories them and proposes a clean-up plan. Optional: a workshop folder with the `ia` tool, which sends tasks to free AI services (Gemini, Groq, Cloudflare) without spending your Claude quota. Includes two skills (`/clearprob`, `/skiller`), check scripts, a restore point and tests. When a project seems done, or the session says the work is complete, ask Claude "fini ?" ("done?"): it checks the whole project, then may run `/clearprob` before you `/clear`. Windows first. Requires Python 3.10+ and git (the setup offers to install git). **The rules and the rest of this README are in French**; Claude understands them whatever language you use with it. MIT licence.

> Ce dépôt est tenu par La gardienne elle-même : des sessions Claude Code qui suivent ses règles le fabriquent, le contrôlent et le publient, et l'auteur valide chaque envoi. Dites-nous dans les [Discussions](../../discussions) si le dépôt vous est utile et ce qu'il faudrait améliorer. Merci !
>
> *This repository is maintained by La gardienne itself: Claude Code sessions that follow its rules build, check and publish it, and the author approves every release. Tell us in [Discussions](../../discussions) whether it is useful and what should be improved. Thank you!*

Un système de règles pour [Claude Code](https://claude.com/claude-code), tenu par une session dédiée : **la gardienne**.

Quand on travaille avec Claude Code dans plusieurs dossiers (des « sections » : un projet, un domaine, un client), les règles de comportement se dupliquent, divergent et s'oublient. Ici, une seule session, la gardienne, écrit les règles partagées ; toutes les autres sessions les **chargent** depuis une source unique, versionnée par git. Le système observe aussi ses propres règles : celles qui servent, celles qui gênent, celles qu'il faut reformuler.

Quelques mots, au sens où ce dépôt les emploie :
- **section** : un dossier de travail avec son rôle (un projet, un domaine) ;
- **session** : une discussion Claude Code ouverte dans ce dossier ;
- **gardienne** : la section, et sa session, qui tient les règles de toutes les autres.

## Démarrer
Téléchargez le dépôt (bouton « Code », puis « Download ZIP », à décompresser où vous voulez ; ou `git clone`). Ce dossier téléchargé ne sert qu'au démarrage : l'accueil en fait une copie dans le dossier de la gardienne. Téléchargé en ZIP, le dépôt n'a pas d'historique git : l'accueil en crée un dans cette copie (et propose d'installer git s'il manque).

**Étape 0 : Python.** L'accueil est fait de scripts Python. Dans une fenêtre PowerShell, tapez `python --version` : il faut Python 3.10 ou plus récent. Si la commande est introuvable, ou si elle ouvre le Microsoft Store, installez Python : `winget install --id Python.Python.3.13 -e --source winget`, ou depuis python.org en cochant « Add python.exe to PATH » ; puis fermez et rouvrez la fenêtre, et quittez complètement l'application Claude, y compris son icône près de l'horloge, avant de la rouvrir : sinon elle ne voit pas Python. C'est vrai pour tout programme ajouté au chemin de recherche de Windows (git, Node…). Si vous l'oubliez, Claude le voit au premier message et vous guide.

### Premier cas : Claude Code n'a encore jamais servi sur ce poste
1. Ouvrez **une** session Claude Code dans le dossier téléchargé. Application de bureau : nouvelle session, puis, **avant d'écrire le premier message**, choisissez le dossier de la session avec le sélecteur de dossier situé sous la zone de saisie, en bas à gauche (s'il n'apparaît pas, cherchez le choix du dossier près de la zone de saisie), et vérifiez que le nom affiché est celui du dossier téléchargé. Terminal : `cd` vers ce dossier, puis `claude`.
2. Écrivez « démarre ». Le fichier `CLAUDE.md` du dépôt fait lancer `python accueil/accueil.py etat`, qui voit que l'installation n'est pas faite, puis Claude suit la procédure d'accueil (`accueil/ACCUEIL.md`).
3. L'accueil vous mène, une question à la fois : choix des dossiers (création automatique au format par défaut, ou vos propres dossiers), installation des règles, création du dossier de la gardienne (et de l'atelier si vous voulez l'outil `ia`), puis la session de chaque dossier, **que vous créez vous-même** quand il vous le demande. Chaque commande qui écrit est d'abord montrée en mode essai (`--essai`), puis lancée seulement après votre accord.
   - **Choisir le dossier à chaque nouvelle session.** L'application garde le dernier dossier utilisé : une nouvelle session créée sans le changer s'ouvre dans le dossier téléchargé, et recommence l'accueil au lieu de prendre son rôle. Choisissez donc le dossier de la section (sélecteur sous la zone de saisie, en bas à gauche) **avant** le premier message, et vérifiez son nom.
   - **Titre des sessions.** L'application donne à une session le titre de son premier message (« démarre »). L'accueil la renomme (« La gardienne », nom de l'atelier) s'il en a le moyen ; sinon il vous dit de le faire par le menu « … » de la session, si l'option apparaît.
   - **Terminal.** Une section qui importe un fichier hors de son dossier (l'atelier importe un bloc rangé chez la gardienne) demande une approbation, obtenue seulement en lançant `claude` dans un terminal, dans ce dossier. La première fois, `claude` commence par sa propre configuration : choix de l'affichage, puis mode de connexion (« Claude account with subscription » pour un abonnement) et connexion dans le navigateur, puis, si elle apparaît, une question de confiance dans le dossier. La question « Allow external CLAUDE.md file imports? » vient ensuite. La gardienne n'en a pas besoin : ses blocs sont dans son propre dossier.
4. À la fin, la gardienne est en service : c'est à elle que vous parlerez des règles. Le dossier téléchargé ne sert plus (rien n'y est supprimé).

Si vous arrêtez en route, rouvrez une session au même endroit et écrivez « démarre » : `accueil.py etat` dit ce qui est fait et ce qui reste.

### Second cas : Claude Code sert déjà sur ce poste (règles, projets, sessions)
Même départ (une session dans le dossier téléchargé, « démarre »). L'accueil voit que l'environnement est déjà utilisé (`accueil.py detecter`, lecture seule) et adapte la suite :
1. La gardienne reçoit **une nouvelle section**, à côté de vos dossiers existants ; rien n'est déplacé ni renommé.
2. **Point de retour** avant l'installation des règles : un marqueur git sur les règles de la gardienne et une copie de vos fichiers de règles hors git (`~/.claude/CLAUDE.md`, règles à la demande, réglages, vos skills personnels (pas ceux que l'application Claude range elle-même dans le sous-dossier « synced » de vos skills), ancien fichier commun), par `sauvegardes/restaurer.py`. Retour en arrière possible à tout moment (`sauvegardes/LISEZMOI.md`).
3. Vos anciennes règles **restent actives** : l'ancien `~/.claude/CLAUDE.md` et l'ancien fichier commun sont recopiés dans les dossiers de règles que Claude Code charge au démarrage de toute session : `~/.claude/rules/anciennes-regles-globales.md` et `<RACINE>/.claude/rules/anciennes-regles-communes.md` (fichiers temporaires, retirés par la gardienne à la fin de la régularisation ; leurs imports relatifs sont réécrits en chemins absolus). Les nouveaux fichiers de règles restent identiques à leur source.
4. Après l'accueil, la gardienne fait la **régularisation** (`accueil/REGULARISATION.md`) : `accueil/inventaire.py` liste, sans rien modifier, vos sections, sessions, fichiers de règles, imports, doublons et règles proches de celles de la gardienne ; elle vous propose pour chaque ancienne règle un niveau (global, commun, bloc, local) ou son retrait ; vous décidez ; elle l'applique d'abord sur une section pilote, puis sur le reste. À la fin seulement, les deux fichiers d'anciennes règles sont retirés (`accueil.py anciennes --retirer` : déplacés dans les sauvegardes, rien supprimé).

Pendant la régularisation, la gardienne publie le global et le commun normalement : la publication ne touche pas les fichiers d'anciennes règles. `accueil.py etat`, lancé au démarrage de la gardienne, les liste et signale un fichier disparu.

## Ce que contient le dépôt
| Élément | Rôle |
|---|---|
| `CLAUDE.md` | tête du dépôt : fait lancer l'accueil tant que l'installation n'est pas faite |
| `accueil/` | accueil au premier démarrage : `accueil.py` (gestes sûrs et répétables, mode `--essai`), `ACCUEIL.md` (procédure suivie par Claude), modèles des dossiers de la gardienne et de l'atelier (`modeles/`), comptes des IA gratuites (`comptes.toml`) ; pour un environnement déjà utilisé, `inventaire.py` et `REGULARISATION.md` |
| `comportement-general/` | règles **globales**, chargées par toute session (`~/.claude/CLAUDE.md`) + règles lues à la demande (`~/.claude/regles-a-la-demande.md`) |
| `commun/` | règles **communes** à toutes les sections (`<RACINE>/CLAUDE.md`) |
| `blocs/` | règles **optionnelles**, importées par les seules sections qui en ont besoin (ligne `@`) ; `blocs/ia.md` règle l'usage de l'outil `ia` |
| `clearprob/` | skill `/clearprob` : bilan de fin de tâche qui transforme les erreurs et corrections en règles réutilisables, après accord ; `clearprob-local.exemple.md` : adaptation facultative à une section |
| `skiller/` | skill `/skiller` : bilan de fin de projet qui repère les procédures répétées méritant un skill, et le crée après accord |
| `outils/ia/` | outil `ia`, **facultatif** : envoie des tâches à des IA gratuites en ligne (résumer, transcrire, lire une page ou une vidéo, deuxième avis, image) sans dépenser le quota de Claude ; installé par l'accueil dans l'atelier (`<ATELIER>/aiguilleur/`) ; mode d'emploi : `outils/ia/MODE-EMPLOI.md` |
| `installer.py` | installation des règles sous Windows (chemins, règles, skills, réglages, dépendances, tâches planifiées), avec mode `--essai` ; lancé par l'accueil, ou seul |
| `sauvegardes/` | point de retour : `restaurer.py` copie des fichiers hors git et les remet à l'état d'un marqueur (`sauvegardes/LISEZMOI.md`) |
| `client/controle.py` | contrôle sans Claude : copies identiques à leur source, imports de blocs autorisés, chemins cités par les blocs, sessions joignables |
| `publier_module.py` | publication d'une version : recopie, contrôle, registre, commit |
| `generer_registre.py` | état des sections (`REGISTRE.md`, généré) |
| `releve_observations.py` | relevé des observations sur les règles (utiles, gênantes, non respectées, jamais citées) ; partie « Outil ia » si l'outil est installé |
| `restes.py` | repère les renvois cassés et les identifiants de règles retirées qui traînent encore dans les fichiers |
| `estimer.py`, `mesurer.py`, `verifier_mesurer.py`, `recalcul_k.py`, `estimations.md`, `couts-en-cours.md` | **expérimental** : estimation du coût en tokens d'une opération (fourchette notée, puis réel mesuré), contrôle quotidien de l'outil de mesure, recalcul du coefficient k d'après les estimations notées (partie « Estimation des coûts ») |
| `ajout_contexte.py`, `verifier_ajout.py` | **facultatif** : programme d'ajout automatique de règles (ajoute à un message la partie utile des règles lues au besoin) et son contrôle quotidien (partie « Ajout automatique de règles ») |
| `tests-comportement/` | jeu de questions fixes pour tester le global en session neuve |
| `ARCHITECTURE.md`, `PROTOCOLE.md` | cadre et procédures de la gardienne |
| `ETAT.md`, `REPRISE.md` | points ouverts et rendez-vous de la gardienne ; reprise de sa tâche en cours après un `/clear` |
| `ORIGINE.md` | ce que veut dire la mention « d'origine » des règles livrées |

Les règles sont rédigées en français et à la première personne de l'utilisateur (« je » = l'utilisateur, « tu » = Claude).

## Vocabulaire des chemins
Les fichiers utilisent des noms génériques, remplacés par vos chemins réels à l'installation :
- `<RACINE>` : le dossier qui contient toutes vos sections (par défaut `<dossier personnel>/Claude Code/`).
- `<GARDIENNE>` : le dossier de la gardienne, sous-dossier direct de la racine (par défaut `<RACINE>/gardienne/`) ; ses sources sont dans `<GARDIENNE>/modele/` (une copie de ce dépôt).
- `<ATELIER>` : le dossier de l'atelier, sous-dossier direct de la racine, créé **seulement si vous voulez l'outil `ia`** ; l'outil y est installé dans `<ATELIER>/aiguilleur/`.
- `~` : votre dossier personnel ; `~/.claude/` : le dossier de réglages de Claude Code.

Les chemins choisis sont enregistrés sur le poste, hors du dépôt, dans `~/.la-gardienne/installation.json`. Les scripts le lisent ; la variable d'environnement `LA_GARDIENNE_CONFIG` peut désigner un autre fichier (tests). Ses clés :
- `racine`, `gardienne`, `atelier` : les trois dossiers (`atelier` absent si l'outil `ia` n'est pas voulu) ;
- `version` : version du format de ce fichier (1) ;
- `mode` : `neuf` ou `existant`, constaté une fois, au choix des chemins, avant toute écriture ;
- `depot_telecharge` : dossier téléchargé d'où l'accueil a été lancé (affiché seulement ; il ne sert plus ensuite) ;
- `etapes` : état de chaque étape de l'accueil (fait, refusé, avec date et note) ;
- `anciennes_regles` : environnement déjà utilisé, fichiers des anciennes règles gardées actives pendant la régularisation (`fichier`), avec le fichier qu'ils remplaçaient (`remplace`) ;
- `ia_debut` : date de mise en service de l'outil `ia` (JJ/MM/AAAA), lue par le relevé.

Essais : avec `--home` (autre que votre vrai dossier personnel), `LA_GARDIENNE_CONFIG` ou `LA_GARDIENNE_COFFRE=faux`, les commandes `comptes`, `cle`, `tester` et `oublier` de l'accueil n'ouvrent jamais le vrai coffre d'identifiants : elles utilisent un faux coffre (fichier coffre-essai.json, à côté de la configuration) et `tester` n'appelle aucun service. `LA_GARDIENNE_COFFRE=vrai` rend le vrai coffre. Attention : les clés saisies par `cle` dans ce faux coffre y sont écrites **en clair** ; n'y mettez jamais une vraie clé, et supprimez coffre-essai.json après l'essai.
Avec `--home`, l'état des sections (`generer_registre.py`) et les commandes de contrôle données par l'accueil et l'installateur lisent le fichier d'approbations et les fiches de sessions de ce dossier, jamais ceux du vrai poste. Un essai complet, où l'on lance aussi soi-même les scripts de la gardienne (`client/controle.py`, `publier_module.py`, `restes.py`…), simule en plus les variables `USERPROFILE` (dossier personnel) et `LOCALAPPDATA` (données des applications, dont les fiches de sessions de l'application de bureau), par exemple, dans la fenêtre PowerShell de l'essai seulement, avec un dossier d'essai D:\essai\home : $env:USERPROFILE reçoit ce dossier, et $env:LOCALAPPDATA son sous-dossier AppData\Local.

## Prérequis
| Dépendance | Obligatoire | À quoi elle sert | Vérifiée par `installer.py` |
|---|---|---|---|
| Windows | pour l'accueil et l'installateur | tâches planifiées, `winget`, lanceur `ia.cmd` ; macOS et Linux ne sont pas pris en charge (installation à la main ci-dessous, sans tâches planifiées ; outil `ia` par `python -m ia`, non essayé) | — |
| Python 3.10 ou plus récent | oui | tous les scripts (bibliothèque standard seulement, rien à installer avec pip, sauf pour l'outil `ia`, dans son propre environnement) | arrêt si trop ancien (`winget install --id Python.Python.3.13 -e --source winget`) |
| git | oui | historique des règles, publication, point de retour | installation proposée : `winget install --id Git.Git -e --source winget --accept-source-agreements --accept-package-agreements` (conditions de winget acceptées après votre accord, sinon winget attendrait une réponse invisible) |
| Claude Code, commande `claude` | oui | approbation des imports externes, ajout de Context7, tests en session neuve | avertissement et explication : `irm https://claude.ai/install.ps1 \| iex` dans PowerShell (ou `winget install --id Anthropic.ClaudeCode -e --source winget`) |
| Claude Code, application de bureau | conseillée | sessions qui s'écrivent entre elles (`client/sessions.txt`), contrôle des sessions | information seulement |
| Context7 | non (exemple facultatif) | documentation à jour des bibliothèques ; gratuit, sans clé (une clé gratuite relève seulement la limite d'usage) | ajout proposé : `claude mcp add --scope user --transport http context7 https://mcp.context7.com/mcp` |
| `skill-creator` | non | outil appelé par `/skiller` pour écrire un skill | — (fourni avec les skills d'Anthropic ; sinon, `/skiller` propose le skill et vous l'écrivez) |
| Outil `ia` | non | IA gratuites en ligne ; environ 0,4 Go installé (classe A : données publiques) ; avec le masquage des données personnelles (classe B), environ 1,9 Go plus un modèle d'environ 1,2 Go au premier usage | installé par `accueil.py ia`, après accord |

`--source winget` dans chaque commande `winget` : sur une machine neuve, la source `msstore` peut échouer (erreur de certificat `0x8a15005e`).

## Comptes des IA gratuites (facultatif, avec l'atelier)
L'outil `ia` appelle trois services gratuits : Google AI Studio (clé Gemini), Groq et Cloudflare Workers AI. L'accueil (`accueil.py comptes`) dit lesquels sont prêts, à quoi sert chacun et ce qu'il coûte, puis guide la création de chaque compte manquant **une étape à la fois**, en vous demandant ce que vous voyez, parce que ces pages changent. « Sans carte bancaire » est une hypothèse à vérifier sur la page d'inscription.
- Les clés ne passent **jamais** par la discussion : vous les saisissez vous-même dans une fenêtre PowerShell (`accueil.py cle <service>`, saisie masquée), et elles vont dans le coffre d'identifiants de Windows, jamais dans un fichier.
- `accueil.py tester <service>` vérifie chaque clé par un appel qui ne consomme rien.
- `accueil.py oublier <service>` retire une clé du coffre (`gemini`, `groq`, ou `cloudflare` : identifiant de compte et jeton), après un essai et votre accord ; pour en mettre une autre, `accueil.py cle <service>`.
- Un service sans compte n'empêche pas les autres de servir. L'outil est livré « fermé » : plafond par section éteint, classe B fermée tant que les politiques des services n'ont pas été relues ; la gardienne l'ouvre ensuite avec vous (`outils/ia/MODE-EMPLOI.md`).

## Évaluation continue des règles
Le système observe ses propres règles :
- chaque session note, dans `observations.md` de la gardienne, les règles qui ont nettement servi ou gêné, et celles que vous corrigez ;
- le **1er et le 16** de chaque mois, une tâche planifiée lance `releve_observations.py` (sortie dans `<GARDIENNE>/releve.txt`) ; sans tâche planifiée, lancez-le à la main tous les 15 jours. Une tâche planifiée créée par l'installateur ne rattrape pas un passage manqué (ordinateur éteint à 9 h) : pour qu'elle le fasse, cochez dans le Planificateur de tâches de Windows, onglet « Paramètres » de la tâche, « Exécuter la tâche dès que possible si un démarrage planifié est manqué » ; sinon, lancez le relevé à la main ce jour-là ;
- la gardienne fait le **bilan** : pour chaque règle en cause, elle propose de la **garder, la changer ou la retirer**, avec la raison ; **vous décidez**, rien n'est retiré sans votre accord ;
- le **lundi**, un contrôle (`client/controle.py --toutes`, sortie dans `<GARDIENNE>/controle.txt`) vérifie que chaque section charge bien ses règles.

## Estimation des coûts (expérimental)
Avant une opération coûteuse, Claude annonce une fourchette de coût en tokens calculée par `estimer.py` (méthode : partie Estimation de `comportement-general/regles-a-la-demande.md`), la note dans `estimations.md` dès votre accord (`--noter`), puis, en fin de travail, la complète par le coût réel (`--completer`) ; avant chaque `/clear`, la portion écoulée s'ajoute à `couts-en-cours.md` (`--en-cours`). La gardienne recalcule k, le coefficient qui corrige les fourchettes, à partir de ces lignes (`recalcul_k.py`) et vous le propose. Les valeurs livrées (k = 1,5 pour tout modèle) sont des valeurs d'origine (`ORIGINE.md`).

**Ce que lit l'outil de mesure.** Le réel est mesuré par `mesurer.py` :
- il lit les historiques de sessions de Claude Code, dans `~/.claude/projects/` (dossier personnel du système), et **seulement leurs compteurs** : nombre de réponses, d'appels d'outils et de tokens ; **jamais le texte** des messages, qu'il n'affiche, n'écrit ni ne renvoie ;
- par défaut, seulement l'historique de la session qui le lance (identifiant donné par Claude Code dans la variable `CLAUDE_CODE_SESSION_ID`) et de ses sous-agents ; il refuse tout fichier hors de `~/.claude/projects/` ;
- il n'écrit aucun fichier, n'ouvre aucune connexion et ne lance aucun programme. Son en-tête le décrit ; il est court, lisez-le.

**Comment le vérifier.** `verifier_mesurer.py` contrôle l'outil : aucune modification non enregistrée dans git (dernier enregistrement à l'identité de la gardienne, ou venu du dépôt publié) ; code sans écriture, réseau, lancement de programme ni exécution de code ; essai sur un historique fabriqué dans un dossier personnel factice, avec relevé de chaque fichier ouvert ; tests. Lancez-le vous-même quand vous voulez : `python verifier_mesurer.py` (code 0 = bon). `estimer.py` le lance avant chaque mesure et **refuse de mesurer** s'il échoue (secours : calcul à la main, en tête d'`estimations.md`).

**Contrôle quotidien (recommandé).** L'accueil et l'installateur proposent, avec confirmation, une tâche planifiée « La gardienne - controle mesurer » : chaque jour à 9 h, `verifier_mesurer.py --quotidien` écrit son résultat dans `<GARDIENNE>/modele/verification-mesurer.md` et affiche une fenêtre d'alerte en cas d'échec (par `msg.exe`, absent des éditions Famille de Windows : le résultat reste alors dans le fichier). Sans ce contrôle depuis plus de 2 jours, `estimer.py` avertit à chaque mesure. En cas d'échec ou d'avertissement, la gardienne vous le dit et en cherche la cause avant toute nouvelle mesure. Seule : `python installer.py --seulement mesure`. Retrait : « Désinstaller ».

**Autorisation.** Pour que toutes les sections puissent lancer `estimer.py` sans question, l'installateur propose (avec confirmation, comme les autres règles de lecture) d'ajouter à `~/.claude/settings.json` la lecture du script et son lancement par `python "<chemin>"` (Bash et PowerShell).

## Ajout automatique de règles (facultatif)
**Rôle.** Les règles lues au besoin (`~/.claude/regles-a-la-demande.md`) ne servent que si Claude pense à les lire. Le programme `ajout_contexte.py` l'y aide : à chaque message envoyé, Claude Code lui passe le texte (réglage « UserPromptSubmit », clé `hooks` de `~/.claude/settings.json`) ; si le message contient un mot clé (installer, pip, navigateur, réglage, clique…), le programme ajoute au message la partie correspondante de ces règles (Installation, Navigateur). Sinon, il n'ajoute rien.

**Ce qu'il ne fait jamais.** Écrire un fichier, lire un autre fichier que les règles lues au besoin, utiliser le réseau, lancer un programme, recopier le message dans ce qu'il ajoute, bloquer le message (il finit toujours sans erreur).

**Contrôle.** Comme il reçoit chaque message, `verifier_ajout.py` le surveille de près : aucune modification non enregistrée dans git (dernier enregistrement à l'identité de la gardienne, ou venu du dépôt publié) ; code sans écriture, réseau, lancement de programme ni exécution de code ; essai surveillé avec un faux message et un faux secret, dans un dossier personnel factice, avec relevé de chaque fichier ouvert ; tests ; réglage exact (une seule entrée, la sienne, et aucun autre réglage de ce type). Une tâche planifiée « La gardienne - controle ajout » le lance chaque jour à 9 h (`--quotidien` : résultat dans `<GARDIENNE>/modele/verification-ajout.md`, fenêtre d'alerte en cas d'échec) ; le contrôle des sections (`client/controle.py --toutes`) le lance aussi, seulement si le programme est branché. Lancez-le vous-même quand vous voulez : `python verifier_ajout.py` (code 0 = bon).

**Installation.** L'accueil et l'installateur le proposent, avec confirmation, après le contrôle de l'outil de mesure : clé `hooks` ajoutée à `~/.claude/settings.json` (sauvegardé avant), puis la tâche quotidienne. Si ce fichier (ou son voisin settings.local.json) a déjà une clé `hooks`, rien n'est ajouté : le contrôle exige que ce programme soit le seul réglage de ce type. Seul : `python installer.py --seulement ajout`.

**Arrêt.** Retirez la clé `hooks` de `~/.claude/settings.json` (effet à la session suivante, ou après `/clear`). Retrait complet : « Désinstaller ».

## Installation sans l'accueil
L'accueil est le chemin conseillé. Les deux voies suivantes restent possibles.

### Avec `installer.py` seul (Windows)
1. Créez le dossier de vos sections (par exemple D:\Travail\Claude), puis placez ce dépôt dans `<RACINE>/gardienne/modele/` (ailleurs, l'installateur propose de l'y copier).
2. Enregistrez les chemins (configuration lue par les scripts), depuis `modele/` : `python accueil/accueil.py chemins --racine "<RACINE>" --essai`, puis la même commande avec `--oui` à la place de `--essai` (ajoutez `--atelier <nom>` si vous voulez l'outil `ia`).
3. Regardez ce que ferait l'installateur, sans rien écrire ni installer : `python installer.py --essai`.
4. Puis : `python installer.py`. Il lit les chemins dans `~/.la-gardienne/installation.json` (ou `--racine`, `--gardienne`, `--atelier`, sinon il les demande), puis, avec une confirmation avant chaque action :
   - vérifie Python, git, la commande `claude` et l'application de bureau ; propose d'installer git par `winget` ; explique comment ajouter `claude` s'il manque ;
   - remplace `<RACINE>`, `<GARDIENNE>` (et `<ATELIER>` avec `--atelier`) dans les règles et met la date d'installation dans les fiches `MODULE.md` ;
   - copie le global, les règles à la demande, les skills `clearprob` et `skiller` (dans `~/.claude/skills/`) et le fichier commun (`<RACINE>/CLAUDE.md`), après sauvegarde de tout fichier existant dans `<GARDIENNE>/sauvegardes/<date-heure>/` ; avec `--garder-ancien`, l'ancien global et l'ancien commun restent actifs dans les dossiers de règles, comme décrit plus haut ;
   - rappelle, dans sa liste de fin, de créer le `CLAUDE.md` et le `CLAUDE.local.md` de la gardienne depuis `accueil/modeles/` : `python accueil/accueil.py sections --essai`, puis `--oui` (un fichier existant n'est jamais remplacé) ;
   - ajoute des autorisations dans `~/.claude/settings.json` (sauvegardé avant) : lecture des règles à la demande et de l'adaptation de `/clearprob` de chaque section (`<RACINE>/*/.claude/clearprob-local.md`) ; lecture et lancement d'`estimer.py` (`Read(...)`, `Bash(python "<chemin>":*)`, `PowerShell(python "<chemin>":*)`) ;
   - propose d'ajouter Context7 (sans clé) ;
   - propose trois tâches planifiées : relevé le 1er et le 16 du mois à 9 h (deux tâches, car `schtasks` n'accepte qu'un jour par tâche mensuelle), contrôle de toutes les sections le lundi à 9 h ; scripts dans `<GARDIENNE>/taches/` ; sorties en UTF-8 avec BOM, lisibles par Windows PowerShell 5.1 comme par PowerShell 7 ; fréquence modifiable dans le Planificateur de tâches ;
   - propose (recommandé) le contrôle quotidien de l'outil de mesure : tâche « La gardienne - controle mesurer », chaque jour à 9 h (partie « Estimation des coûts ») ;
   - propose (facultatif) le programme d'ajout automatique de règles : clé `hooks` dans `~/.claude/settings.json` (sauvegardé avant ; rien n'est ajouté si la clé existe déjà), puis tâche « La gardienne - controle ajout », chaque jour à 9 h (partie « Ajout automatique de règles ») ;
   - génère l'état des sections (`REGISTRE.md`, par `generer_registre.py`), cité par le fichier commun ;
   - propose d'enregistrer les chemins remplacés et le registre dans l'historique git de la gardienne.
   Une réponse autre que « o » laisse l'action de côté (et l'ajoute à la liste « À faire à la main » de la fin) ; refuser le remplacement des chemins ou la copie des règles arrête l'installation. Options : `--oui` (tout accepter, après lecture de l'essai), `--sans ETAPE` (refuser une action, répétable ; l'essai la montre refusée), `--seulement taches` (les tâches planifiées de l'évaluation seules), `--seulement mesure` (le contrôle quotidien de l'outil de mesure seul), `--seulement ajout` (le programme d'ajout automatique et son contrôle quotidien seuls).
5. Faites ensuite les étapes de la liste finale : création de la gardienne, première session dans son dossier, `client/sessions.txt`, approbation des imports externes, contrôle. Outil `ia` : `python accueil/accueil.py ia --essai`, puis `--oui`.

Relancer `installer.py` ne refait que ce qui manque. Il ne touche jamais aux autres fichiers de `~/.claude`.

### Entièrement à la main
1. **Dossiers.** Créez `<RACINE>/gardienne/` et placez-y ce dépôt sous le nom `modele` : `<RACINE>/gardienne/modele/`.
2. **Configuration.** Créez `~/.la-gardienne/installation.json` : `{"racine": "<RACINE>", "gardienne": "<RACINE>/gardienne"}` (chemins réels ; ajoutez `"atelier"` et `"ia_debut": "JJ/MM/AAAA"` si vous installez l'outil `ia`).
3. **Chemins dans les règles.** Dans les fichiers `.md` et `.txt` de `modele/` (sauf `README.md`, `ARCHITECTURE.md` et le dossier `accueil/`, qui expliquent les noms), remplacez `<RACINE>`, `<GARDIENNE>` et `<ATELIER>` par vos chemins réels. Liste des fichiers concernés : `grep -rl "<RACINE>\|<GARDIENNE>\|<ATELIER>" --include=*.md --include=*.txt .` dans `modele/`.
4. **Sauvegarde.** Si vous avez déjà un `~/.claude/CLAUDE.md` ou un `<RACINE>/CLAUDE.md`, copiez-les à part : ils vont être remplacés. Reprenez ensuite ce qui vous est propre dans les règles locales (`CLAUDE.local.md`) ou dans les sources de la gardienne (méthode : `accueil/REGULARISATION.md`).
5. **Autorisations de lecture.** Dans `~/.claude/settings.json`, ajoutez à `permissions.allow` : `"Read(~/.claude/regles-a-la-demande.md)"`, et la lecture de `<RACINE>/*/.claude/clearprob-local.md` (forme `Read(~/<chemin relatif au dossier personnel>/*/.claude/clearprob-local.md)`). Sans cela, les renvois « À la demande » du global sont refusés hors de `~/.claude`. Pour `estimer.py` depuis toutes les sections : `"Read(<chemin de modele>/estimer.py)"` (même forme), `"Bash(python \"<chemin de modele>\\estimer.py\":*)"` et la même règle avec `PowerShell`.
6. **Dépôt git de la gardienne.** Dans `modele/`, gardez l'historique ou repartez de zéro (`git init`, premier commit) ; `publier_module.py` commite à chaque publication.
7. **Fiches.** Dans `comportement-general/MODULE.md` et `clearprob/MODULE.md`, remplacez `JJ/MM/AAAA` (ligne « Version ») par la date d'installation.
8. **Première publication**, depuis `<RACINE>/gardienne/` (essayez d'abord avec `--dry-run`) :
   ```
   python modele/publier_module.py global -m "Installation" --sans-controle
   python modele/publier_module.py commun -m "Installation" --sans-controle
   python modele/publier_module.py clearprob -m "Installation" --sans-controle
   ```
   Elle recopie : `comportement-general/CLAUDE-global.md` → `~/.claude/CLAUDE.md` ; `comportement-general/regles-a-la-demande.md` → `~/.claude/regles-a-la-demande.md` ; `commun/CLAUDE-commun.md` → `<RACINE>/CLAUDE.md` ; `clearprob/SKILL.md` → `~/.claude/skills/clearprob/SKILL.md`. Copiez aussi `skiller/SKILL.md` dans `~/.claude/skills/skiller/SKILL.md` : ce skill n'est pas un module publié par la gardienne.
9. **La session gardienne.** Copiez `accueil/modeles/gardienne/` dans `<RACINE>/gardienne/` (`CLAUDE.md`, `CLAUDE.local.md`, `.claude/clearprob-local.md`), en remplaçant les noms génériques ; retirez la ligne `<IMPORTS>` du `CLAUDE.local.md` (ou mettez-y l'import d'un bloc). Ouvrez une session Claude Code dans ce dossier : c'est la gardienne. Donnez-lui les droits d'écriture voulus (dans `<RACINE>/gardienne/.claude/settings.local.json`), en restant maître de chaque autorisation.
10. **Sessions joignables.** Remplissez `client/sessions.txt` (id de chaque session de section, pour que les sessions s'écrivent entre elles).
11. **Vérification.** Ouvrez une session neuve dans une section et vérifiez les points techniques T1 à T5 (`ARCHITECTURE.md`, fin). Puis `python modele/client/controle.py --toutes` et `python modele/generer_registre.py`.
12. **Contrôle quotidien de l'outil de mesure** (recommandé) : tâche planifiée qui lance chaque jour `python "<RACINE>/gardienne/modele/verifier_mesurer.py" --quotidien` (Planificateur de tâches de Windows ; ailleurs, cron).
13. **Ajout automatique de règles** (facultatif) : seulement si `~/.claude/settings.json` n'a pas encore de clé `hooks`, ajoutez-y `"hooks": {"UserPromptSubmit": [{"hooks": [{"type": "command", "command": "python \"<RACINE>/gardienne/modele/ajout_contexte.py\""}]}]}` (chemin réel, barres obliques `/`, exactement cette forme : le contrôle la compare), puis une tâche planifiée qui lance chaque jour `python "<RACINE>/gardienne/modele/verifier_ajout.py" --quotidien`.

## Désinstaller
Dans cet ordre (chaque geste se fait à la main ; rien n'est supprimé par un script) :
1. **Tâches planifiées** (si l'installateur les a créées), dans PowerShell :
   ```
   schtasks /delete /tn "La gardienne - releve 1" /f
   schtasks /delete /tn "La gardienne - releve 16" /f
   schtasks /delete /tn "La gardienne - controle" /f
   schtasks /delete /tn "La gardienne - controle mesurer" /f
   schtasks /delete /tn "La gardienne - controle ajout" /f
   ```
   puis, si vous ne gardez rien, le dossier `<GARDIENNE>/taches/` (scripts des tâches) et leurs sorties (`releve.txt`, `controle.txt`, `controle-mesurer.txt`, `controle-ajout.txt`). Sans la tâche « controle mesurer », `estimer.py` avertit à chaque mesure que le contrôle quotidien n'a pas tourné.
2. **Règles chargées par toutes les sessions** : retirez ou remplacez `~/.claude/CLAUDE.md` (le global), `~/.claude/regles-a-la-demande.md` et `<RACINE>/CLAUDE.md` (le fichier commun), ainsi que les skills `~/.claude/skills/clearprob/` et `~/.claude/skills/skiller/`.
3. **Remettre vos anciens fichiers** :
   - environnement déjà utilisé, avec un point de retour : depuis `<GARDIENNE>`, `python modele/sauvegardes/restaurer.py verifier avant-accueil`, puis `python modele/sauvegardes/restaurer.py appliquer avant-accueil --oui` (remet le global, les règles à la demande, les réglages, les skills et l'ancien fichier commun tels qu'avant l'accueil ; `sauvegardes/LISEZMOI.md`) ;
   - sinon : chaque fichier remplacé a été copié avant, dans `<GARDIENNE>/sauvegardes/<date-heure>/` (sous-dossier home pour le dossier personnel, racine pour le fichier commun, accueil pour `client/sessions.txt`) ; recopiez-le à sa place. Pendant une régularisation, retirez aussi `~/.claude/rules/anciennes-regles-globales.md` et `<RACINE>/.claude/rules/anciennes-regles-communes.md` après avoir remis les anciens fichiers (sinon ces règles seraient chargées deux fois) ;
   - poste neuf : il n'y a rien à remettre ; supprimer les fichiers de l'étape 2 suffit.
4. **Autorisations de lecture** : dans `~/.claude/settings.json`, retirez de `permissions.allow` les lignes ajoutées par l'installateur, `"Read(~/.claude/regles-a-la-demande.md)"` et `"Read(<racine>/*/.claude/clearprob-local.md)"` (sous la forme écrite par l'installateur, commençant par ~/ ou //), ainsi que les trois lignes d'`estimer.py` (`Read(...estimer.py)`, `Bash(python "...estimer.py":*)`, `PowerShell(python "...estimer.py":*)`). Si le point de retour a été appliqué, le fichier est déjà revenu à son état d'avant.
5. **Programme d'ajout automatique** (si branché) : retirez la clé `hooks` de `~/.claude/settings.json` (c'est aussi ce qui l'arrête), sauf si le point de retour a déjà remis ce fichier.
6. **Context7** (si vous l'aviez ajouté par l'installateur et n'en voulez plus) : `claude mcp remove context7 --scope user`.
7. **Outil `ia`** (si installé) : sa propre procédure, `<ATELIER>/aiguilleur/MODE-EMPLOI.md`, partie 12 « Retirer l'outil ».
8. **Dossiers** : `~/.la-gardienne/` (configuration de l'accueil), puis, si vous ne gardez rien, les dossiers de la gardienne et de l'atelier. Ne supprimez pas vos autres sections : elles ne dépendent de La gardienne que par les fichiers de l'étape 2.

## Ajouter une section
1. Dossier `<RACINE>/<section>/` avec un `CLAUDE.md` (rôle, procédures) et un `CLAUDE.local.md` (titre, règles locales).
2. Elle hérite automatiquement du global et du commun. Pour un bloc optionnel : ajoutez la section à la ligne `Clients :` du bloc (`blocs/<bloc>.md`), puis une ligne d'import dans son `CLAUDE.local.md` : arobase suivie du chemin absolu du bloc, chaque espace précédé de `\`.
3. Si un import sort du dossier de la section (un bloc rangé chez la gardienne), approuvez-le une fois : lancez `claude` dans le dossier, dans un terminal, répondez « Yes, allow external imports », puis `/exit`.
4. `python modele/client/controle.py "<RACINE>/<section>"` doit finir à 0 écart.

Les lignes `Clients` des blocs livrés nomment des sections fictives (`gardienne`, `section-a`…) et, pour le bloc `ia`, le dossier par défaut de l'atelier « Better Claude » (créé par l'accueil) : remplacez-les par vos dossiers, ou videz-les.

## Utilisation au quotidien
- Changer une règle : le demander à la gardienne, qui suit `PROTOCOLE.md` (« Changer une règle ») : texte soumis à l'utilisateur, publication, test.
- Proposer une règle depuis une section : message à la gardienne (son id est dans `client/sessions.txt`).
- Relevé reçu (le 1er et le 16) : la gardienne le traite (partie « Évaluation continue des règles » ci-dessus).

## Fin de projet : demander « fini ? »
Demandez **« fini ? »** à Claude dans deux cas : quand le projet vous semble terminé, et quand la session vous annonce que le travail est abouti. C'est le signal du contrôle de fin de projet prévu par les règles générales. Claude vérifie alors le projet entier, pas seulement le dernier changement : chaque point demandé est fait, ce qui se teste est testé, rien ne se contredit ni ne renvoie à un fichier disparu, et rien n'est resté non enregistré. Il règle ou propose en une fois ce qu'il trouve, puis annonce « fini » en disant ce qu'il a contrôlé et ce qu'il n'a pas pu contrôler.

Si la tâche a demandé des détours, des erreurs ou des corrections, Claude lance ensuite lui-même `/clearprob`. C'est le seul cas où il le fait : il vous propose les règles à retenir, et c'est vous qui choisissez lesquelles garder. Sinon, il ne le propose pas. Un essai qui a échoué sans donner de règle réutilisable est noté, après accord, dans `impasses.md` à la racine de la section (40 lignes au plus) ; avant un nouvel essai sur le même sujet, la session le consulte, pour ne pas refaire un essai déjà échoué.

Ensuite seulement, videz la discussion avec `/clear` pour repartir d'une discussion vide, moins coûteuse. Si c'est utile, la session pourra vous proposer avant une phrase de relance, à coller après le `/clear` pour reprendre là où vous en étiez. La gardienne, elle, réécrit avant chaque `/clear` son fichier `modele/REPRISE.md` (tâche, fait, reste, points d'attention, coût en cours ; 25 lignes au plus) et le lit d'abord après : rien à coller.

## Les commandes `/clearprob` et `/skiller`
Deux skills lancés par vous, en tapant la commande dans une session Claude Code ; seule exception, `/clearprob` lancé par Claude lors du contrôle de fin de projet (ci-dessus). Ils ne changent rien sans votre accord.
- **`/clearprob`**, à la fin d'une tâche qui a demandé des détours, des erreurs ou des corrections (de préférence avant de vider la discussion) : il relève ce qui s'est passé, en tire des règles réutilisables, propose pour chacune un emplacement (règles locales de la section, mémoire, message à la gardienne, observation sur une règle existante), puis les écrit après accord. Une section peut l'adapter avec `.claude/clearprob-local.md` (modèle : `clearprob/clearprob-local.exemple.md`).
- **`/skiller`**, à la fin d'un projet ou après une tâche faite plusieurs fois : il repère les procédures qui méritent un skill (répétées, stables, longues à réexpliquer), vérifie les skills et mémoires existants, propose nom, déclencheur et contenu, puis crée le skill après accord, avec `skill-creator` s'il est disponible. `/clearprob` le propose quand il trouve une procédure répétée.

## Pièges à connaître
- **Imports externes** : une section qui importe un fichier hors de son dossier (un bloc rangé chez la gardienne) ne le charge qu'après une approbation, une fois par dossier (sous-dossiers de bots compris), obtenue seulement en lançant `claude` dans ce dossier. Un import vers un fichier du dossier lui-même se charge sans question. Vérifier par `client/controle.py` ; ne jamais modifier `~/.claude.json` à la main.
- **Syntaxe d'import** : une ligne `@` suivie du chemin absolu, chaque espace précédé de `\`, arobase ordinaire (pas le caractère pleine chasse) ; la recopier depuis un bloc de code, jamais la retaper.
- **Le fichier commun** (`<RACINE>/CLAUDE.md`) n'est chargé que par les sessions ouvertes sous la racine. Une session ouverte ailleurs (dossier temporaire) ne le voit pas : ce qui doit valoir partout va dans le global.
- **Recharger** : une session déjà ouverte garde l'ancienne version des règles jusqu'à son `/clear`.
- **Un dossier, un rôle** : une session par dossier, ouverte dans son propre dossier. Deux sessions dans le même dossier confondent leurs rôles après un `/clear` ; une session hors de son dossier ne charge pas ses règles. `controle.py --toutes` le détecte.
- **Ne pas renommer ni déplacer un dossier de section** : la mémoire et les sessions sont liées au chemin ; une session existante ne se rattache pas à un autre dossier.
- **Identifiants de session** : dans un seul fichier, `<GARDIENNE>/modele/client/sessions.txt` ; les règles y renvoient.
- **Lecture de fichiers** : dans les réglages, seules les règles `Read(...)` autorisent la lecture (une règle `Glob` est sans effet) ; un script hors du dossier de travail demande une autorisation à chaque lancement, sauf règle dans `~/.claude/settings.json`.
- **Accents sous PowerShell** : si les accents s'affichent mal (« Ã© ») ou si un test s'arrête sur `UnicodeEncodeError`, passez la console en UTF-8 : `$env:PYTHONUTF8=1` (et, pour la sortie d'un programme dans un tube, `[Console]::OutputEncoding = [Text.Encoding]::UTF8`).

## Tests
Tous travaillent dans des dossiers temporaires, avec un dossier personnel et des commandes simulés : ils n'installent rien, n'appellent aucun service en ligne et ne touchent pas à votre `~/.claude` ; les tests de l'outil de mesure n'utilisent que des historiques de sessions fabriqués, jamais les vôtres. Depuis le dossier du dépôt (`modele/`) :
```
python test_publier.py
python test_releve.py
python client/test_controle.py
python test_installer.py
python test_recalcul_k.py
python test_estimer.py
python test_mesurer.py
python test_verifier_mesurer.py
python test_ajout_contexte.py
python test_verifier_ajout.py
python test_restes.py
python sauvegardes/test_restaurer.py
python accueil/test_accueil.py
python accueil/test_inventaire.py
```
Outil `ia` (une fois installé, avec son propre environnement Python), depuis `<ATELIER>/aiguilleur/` :
```
.\.venv\Scripts\python -m pytest -q -p no:cacheprovider
```
(installation légère, sans la classe B : ajoutez `-m "not modele and not reel"` ; les tests qui appellent un vrai service ne sont jamais lancés par défaut).

Jeu de questions sur le comportement (coûteux en tokens, voir son coût avant de lancer) : `tests-comportement/LISEZMOI.md`.

## Origine et licence
Les règles livrées sont des règles « d'origine » : un point de départ issu d'un usage réel, à contrôler chez vous (`ORIGINE.md`). Les parties marquées « exemple facultatif » visent des outils précis : gardez-les, adaptez-les ou retirez-les ; les parties marquées « expérimental » (méthode d'estimation, recalcul de k, commandes `contredire` et `lire-page` de l'outil `ia`) ne sont pas encore stables.

Licence MIT (`LICENSE`).
