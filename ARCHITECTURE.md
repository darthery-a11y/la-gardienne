# Architecture des modules
Cadre du système tenu par la gardienne. Procédures en vigueur : `PROTOCOLE.md`. Installation : `README.md`.

## Vocabulaire
- **Section** : un dossier de travail sous `<RACINE>` (par exemple `<RACINE>/section-a/`), où s'ouvrent les sessions Claude Code d'un même domaine. Un **bot** est un sous-dossier d'une section doté de son propre `CLAUDE.md` ou `CLAUDE.local.md`.
- **Gardienne** : la section `<RACINE>/gardienne/` (`<GARDIENNE>`), seule à écrire les règles partagées. Ses sources sont dans `<GARDIENNE>/modele/` (ce dépôt).
- **Module** : un ensemble de règles ou un skill tenu par la gardienne, avec sa fiche `MODULE.md`, son `DEPLOIEMENT.md` et son `suivi.md`.
- **Atelier** : section facultative `<ATELIER>` (sous-dossier direct de `<RACINE>`), où se construisent les outils partagés ; créée par l'accueil seulement si l'utilisateur veut l'outil `ia`.
- **Configuration de l'installation** : `~/.la-gardienne/installation.json`, hors dépôt (clés `racine`, `gardienne`, `atelier`, état des étapes de l'accueil, `ia_debut`, anciennes règles gardées actives) ; lue par l'accueil, l'installateur, le relevé, l'inventaire et l'outil `ia` ; la variable `LA_GARDIENNE_CONFIG` désigne un autre fichier.

## Principe
Aucune copie chez les sections : elles **chargent** la source tenue par la gardienne, au lieu de la recevoir. Une seule source par règle ; une modification s'applique partout au prochain démarrage de session ou au prochain `/clear`.

| Niveau | Fichier chargé | Contenu | Éditeur |
|---|---|---|---|
| Global | `~/.claude/CLAUDE.md` (+ `~/.claude/regles-a-la-demande.md`, lu à la demande) | module comportement-general : règles utiles à toute session | gardienne |
| Commun | `<RACINE>/CLAUDE.md` | règles suivies par **toutes** les sections, chargées automatiquement (dossier parent) | gardienne |
| Blocs optionnels | `<GARDIENNE>/modele/blocs/<bloc>.md` | règle thématique suivie par **au moins 2** sections, sans l'être par toutes ; importée par une ligne `@` | gardienne |
| Section | `CLAUDE.md` (rôle, procédures) + `CLAUDE.local.md` (règles locales + lignes `@` des blocs choisis) | ce qui est propre à la section | la section |
| Skill | `~/.claude/skills/clearprob/SKILL.md` | bilan `/clearprob` (auto-apprentissage), skill utilisateur unique | gardienne |

Une règle suivie par une seule section reste dans son `CLAUDE.local.md`.

## Choix de conception
- Niveau commun chargé automatiquement (dossier parent) ; blocs optionnels par imports explicites `@`, placés dans le `CLAUDE.local.md` de la section (ou de chaque bot, pour choisir bot par bot).
- Un bloc par règle ou groupe de règles suivi par au moins 2 sections. Un bloc peut aussi servir d'option que l'utilisateur active ou retire pour une section ou un bot.
- `/clearprob` est un skill utilisateur unique. L'adaptation propre à une section (événements, emplacements, exemples) va dans `.claude/clearprob-local.md`, lu s'il existe ; les règles locales qu'il produit vont dans la partie `## CLEARprob` du `CLAUDE.local.md`.
- Les règles de conduite générales vont dans le global, parce qu'une session ouverte hors de `<RACINE>` (dossier temporaire, par exemple) ne charge pas le commun.
- `REGISTRE.md` est généré par script à partir des imports réels ; l'historique est dans git, sur `modele/` seulement. La source du fichier commun est `commun/CLAUDE-commun.md`, recopiée à l'identique dans `<RACINE>/CLAUDE.md` (même principe que le global).
- Identifiant court en fin de chaque règle (`[G-xx]` global, `[C-xx]` commun, `[B-XXX-xx]` bloc, `[L-nn]` règle locale) ; un numéro retiré n'est jamais réutilisé.
- Un seul fichier d'observations, `observations.md`, alimenté par ajout en fin sans lecture ; une règle jamais citée depuis 30 jours est signalée au relevé (ce n'est pas une mesure d'utilité).

## Garde-fous
### Empêcher une section de prendre un bloc qui ne lui est pas destiné
1. **En-tête de chaque bloc** : `Clients : section-a, section-b` (liste fermée, tenue par la gardienne).
2. **Règle du niveau commun** : importer ou retirer un bloc seulement sur décision de l'utilisateur ou après accord de la gardienne.
3. **Contrôle déterministe**, sans Claude : `client/controle.py` compare les imports réels de chaque `CLAUDE.local.md` à l'en-tête `Clients` de chaque bloc. Il signale tout import non autorisé et toute section autorisée qui n'importe pas le bloc. À lancer à chaque version, et par tâche planifiée (chaque jour la première semaine, puis selon le bilan).

Le point 3 est la vraie protection ; les points 1 et 2 réduisent les erreurs à la source.

### Écarter une règle dans une section
- Une règle qui nuirait dans une section n'est pas générique : elle sort du commun et passe en bloc optionnel, ou en règle locale.
- Une règle seulement inapplicable (elle ne se déclenche jamais ici) peut rester chargée : elle coûte quelques tokens, et il n'y a rien à interpréter.
- Pas de ligne « la règle X ne s'applique pas ici » : elle dépendrait de l'interprétation de Claude.

### Propagation d'une erreur
Une modification de la source s'applique partout. Les protections :
- **Pilote** : une section importe `<bloc>-next.md` ; après validation, on renomme le fichier, ce qui bascule tout le monde.
- **Texte validé par l'utilisateur** avant chaque version.
- **Git** sur `modele/` : un `git revert`, puis `publier_module.py`, annule la version partout.
- Une session déjà ouverte garde l'ancienne version jusqu'à son prochain démarrage ou son prochain `/clear`.
- **Point de retour** (`sauvegardes/restaurer.py`) avant toute intégration ou réorganisation qui touche plusieurs sections : marqueur git de `modele/` et copie des fichiers hors git concernés.

### Sessions et dossiers
- Un dossier, un rôle : deux sessions dans un même dossier confondent leurs rôles après un `/clear`. `controle.py --toutes` signale une session hors de son dossier et deux sessions actives dans un même dossier.

### Outils partagés
Un outil qui sert plusieurs sections est construit dans un atelier, puis géré par la gardienne ; son usage est réglé par un bloc. Retirer le bloc l'arrête pour toutes les sections ; l'atelier peut le couper d'urgence de façon réversible. Détail : `PROTOCOLE.md`, « Outils partagés ». `controle.py` vérifie que chaque chemin absolu cité dans un bloc existe.
Exemple livré : l'outil `ia` (IA gratuites en ligne), version générique dans `outils/ia/`, installé par l'accueil dans `<ATELIER>/aiguilleur/`, réglé par `blocs/ia.md` ; livré fermé (plafond par section éteint, classe B fermée), ouvert ensuite par l'utilisateur avec la gardienne.

### Installation et environnement déjà utilisé
- Premier démarrage : une session ouverte dans le dossier du dépôt téléchargé suit `accueil/ACCUEIL.md` ; `accueil/accueil.py` fait les gestes répétables (chemins, copie du dépôt dans `<GARDIENNE>/modele/`, sections depuis `accueil/modeles/`, identifiants de session, clés, outil `ia`), toujours en mode essai d'abord ; `installer.py` installe les règles. L'utilisateur crée lui-même chaque session.
- Environnement déjà utilisé : point de retour, puis anciennes règles gardées actives jusqu'à la fin de la régularisation (`accueil/REGULARISATION.md`, inventaire par `accueil/inventaire.py`), recopiées dans les dossiers de règles que Claude Code charge au démarrage de toute session : `~/.claude/rules/anciennes-regles-globales.md` et `<RACINE>/.claude/rules/anciennes-regles-communes.md`. Le global et le commun restent identiques à leur source : publication et contrôle fonctionnent normalement. `accueil.py etat`, lancé au démarrage de la gardienne, liste ces fichiers et signale un fichier disparu ; `accueil.py anciennes --retirer` les met de côté à la fin.

## Surveillance d'utilité des règles
- Toute règle d'un module (global, commun, bloc) qui a nettement servi ou gêné, ou que l'utilisateur corrige, fait ajouter une ligne en fin de `observations.md` : date · section · identifiant · effet.
- `releve_observations.py` compte les observations par identifiant, liste les identifiants inconnus, les lignes mal formées, les gênes, les règles non respectées, les règles jamais citées depuis N jours et les règles `/clearprob` dues à leur examen (15, 30, 60 jours ; à 60 jours sans confirmation, une règle dont la situation ne s'est pas représentée passe dans la mémoire du projet). Si l'outil `ia` est installé, il ajoute ses chiffres d'usage et les seuils d'utilité de ses tâches à l'essai ; sinon cette partie est sautée.
- Une règle locale observée se note « date · section · section[/bot] · L-nn · effet » dans le même fichier.
- Relevé par la gardienne à chaque version et au moins tous les 15 jours (tâche planifiée conseillée : le 1er et le 16 du mois).

## Comparaison avec une diffusion par copie
| Critère | Copie chez chaque section | Chargement (ce système) |
|---|---|---|
| Écart entre la source et ce qui est chargé | possible, détecté après coup | impossible : il n'y a qu'un fichier |
| Section qui oublie d'appliquer une version | possible | impossible |
| Erreur dans une version | limitée aux sections qui l'ont installée | touche tout le monde → pilote + `git revert` |
| Dépendance technique | aucune | chargement du dossier parent et des imports `@` |
| Bloc pris sans droit | sans objet | détecté par script planifié |

## Possibilités offertes
1. Retour arrière instantané et global (`git revert`), avec un diff exact entre deux versions.
2. Registre généré : aucun écart entre registre et réalité.
3. Mesure d'utilité par règle grâce aux identifiants.
4. Test A/B : deux variantes d'un bloc importées par deux groupes de sections, puis comparaison des observations.
5. Nouvelle section sans déploiement : elle hérite du commun dès sa création ; il ne reste qu'à choisir ses blocs.
6. Commit = journal : le message de commit porte la raison de la modification.

## Points techniques à vérifier à l'installation
Comportements de Claude Code dont dépend le système ; à vérifier une fois sur votre version (session neuve dans une section) :
- T1 · Un `CLAUDE.md` placé dans le dossier parent est chargé par une session ouverte dans une section.
- T2 · Un import `@` par chemin absolu hors du projet fonctionne après approbation des imports externes (une fois par dossier).
- T3 · Les imports `@` fonctionnent depuis `CLAUDE.local.md`.
- T4 · Un import placé dans un fichier importé est suivi, si un bloc importe un sous-fichier.
- T5 · Une session de bot (sous-dossier d'une section) charge le `CLAUDE.md` de sa racine et le commun ; si elle charge aussi les fichiers de sa racine, un bloc importé par la racine s'applique à tous ses bots.
