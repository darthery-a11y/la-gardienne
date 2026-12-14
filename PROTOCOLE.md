# Protocole de la gardienne
Cadre et choix de conception : `ARCHITECTURE.md`. État des sections : `REGISTRE.md` (généré par `generer_registre.py`, ne pas modifier à la main). Points ouverts et rendez-vous datés : seulement `ETAT.md` ; un plan, un rapport ou une mémoire n'en tient pas sa propre liste, il y renvoie ; point réglé → retiré d'`ETAT.md`, trace dans le `suivi.md` du module ou dans le rapport d'origine. Archives éventuelles : `historique/`, exclu des recherches par `.ignore`.

## Sources tenues ici (seule la gardienne les modifie, toujours à l'identique de la source, après accord de l'utilisateur sur le texte)
| Niveau | Source | Copie chargée |
|---|---|---|
| Global | `comportement-general/CLAUDE-global.md` (+ `regles-a-la-demande.md`) | `~/.claude/CLAUDE.md` (+ `regles-a-la-demande.md`) |
| Commun | `commun/CLAUDE-commun.md` | `<RACINE>/CLAUDE.md` (sans import) |
| Blocs | `blocs/<bloc>.md` (en-tête `Clients :`) | aucune : importés par le `CLAUDE.local.md` des clients |
| Skill | `clearprob/SKILL.md` | `~/.claude/skills/clearprob/SKILL.md` |

## Changer une règle
- Généricité : global = utile à toute session, même hors de `<RACINE>` ; commun = toutes les sections ; bloc = au moins 2 sections sans toutes ; sinon règle locale de la section (son `CLAUDE.local.md`, écrit par elle). Contrôler le budget de lignes chargées (bloc B-REG).
- Identifiant en fin de ligne (`[G-xx]`, `[C-xx]`, `[B-XXX-xx]`) ; un numéro retiré n'est jamais réutilisé.
- Texte complet soumis à l'utilisateur avant écriture.
- Changement mineur (reformulation, précision, aucun comportement nouveau) : écriture directe, commit, puis test : global → jeu de questions (`tests-comportement/`, il ne charge que le global) ; commun ou bloc → test en session neuve dans le dossier de 1 ou 2 sections (voir « Sections et blocs ») ; problème → `git revert`. Changement majeur (règle nouvelle, comportement changé, retrait) : bloc → pilote par `<bloc>-next.md` importé par une section, puis renommage (bascule) ; global → jeu de questions complet, comparé à la référence ; commun → test en session neuve dans plusieurs sections ; avant de conclure.
- Jeu de questions : toujours avec le modèle d'usage de l'utilisateur (`--model <modèle>`), jamais avec le modèle par défaut du moment. Tenir une référence : passage complet sur le texte en vigueur (étiquette `reference-<version>-<modèle>`), à refaire quand le modèle d'usage change ou que des questions sont ajoutées ; ensuite seulement modifier, repasser et comparer. Coût : formule du fichier à la demande, partie Estimation (session neuve), appels d'outils comptés sur le dernier passage de chaque question ; à la fin du passage, ligne dans `estimations.md` (réel : total de `resume.md`). Annoncer le coût en tokens ; un montant en dollars (équivalent API) peut être pris pour une facture alors que l'abonnement le couvre. Plan et accord avant de lancer.
- Retrait d'une règle d'un module : origine écrite → seulement si un test reproduit ses conditions ; origine « d'origine » ou inconnue → demander à l'utilisateur quel risque elle couvre avant tout retrait, sans jamais conclure sur un test synthétique seul (`ORIGINE.md`) ; règle née de sa demande → son accord. Toute règle nouvelle ou modifiée : son origine en une ligne dans le `suivi.md` du module (`commun/suivi.md` pour le commun et les blocs).
- Écrire la source, puis `python modele/publier_module.py <global|commun|clearprob> -m "<raison>" [--version vX.Y]` (`--dry-run` pour voir) : recopie, identité, version dans `MODULE.md`, `controle.py --toutes`, registre, commit. Bloc : commit et contrôle à la main (pas de copie). Retour arrière : `git revert`, puis le script sans `--version`. Plusieurs modules modifiés : publier chacun juste après sa source, parce que `controle.py --toutes` bloque sur toute copie différente de sa source.
- Ensuite, facultatif : message court (rubrique, module, nouvel état) à un bot de suivi des modules, s'il existe (id : `client/sessions.txt`).
- Aucune diffusion par message : les sections chargent la source ; une session déjà ouverte garde l'ancienne version jusqu'à son `/clear`.

## Sections et blocs
- Nouvelle section : dossier `<RACINE>/<section>`, `CLAUDE.md` (rôle, procédures), `CLAUDE.local.md` (titre, règles locales, imports des blocs choisis). Import : une ligne `@` suivie du chemin absolu du bloc, chaque espace précédé de `\`, arobase ASCII (pas le caractère pleine chasse).
- Import externe (cible hors du dossier de travail) : approbation par l'utilisateur, une fois par dossier (section et chaque bot) : lancer la CLI `claude` dans le dossier, répondre « Yes, allow external imports », puis `/exit` ; vérifier `hasClaudeMdExternalIncludesApproved: true` pour ce dossier dans `~/.claude.json`. Ne jamais modifier ce fichier à la main.
- Ajouter ou retirer un client d'un bloc : décision de l'utilisateur ; mettre à jour la ligne `Clients`, puis la section ajoute ou retire l'import.
- Nouveau bloc ou nouveau module : partir de `MODULE-TYPE.md`.
- Bloc d'une seule règle pour 2 clients : voulu (il accueillera les règles liées quand l'usage grandira) ; ne pas le dissoudre en règles locales.
- Ids de session : seulement dans `client/sessions.txt` (sections et bots joignables) ; les règles y renvoient. `controle.py --toutes` signale une session supprimée, archivée ou hors de son dossier.
- Vérifier sur les fichiers (`controle.py`), pas sur le message d'une section ; écart → le lui renvoyer.
- Test d'une section en session neuve (chargement des règles) : le lancer soi-même par `claude -p "<test>"` dans son dossier (sous Git Bash, `MSYS_NO_PATHCONV=1` pour une commande commençant par /), au lieu de demander à l'utilisateur d'ouvrir une session.

## Messages
- Syntaxe sensible (import `@`, chemin) dans un message → bloc de code, et demander de vérifier les caractères à l'installation ; jamais un fichier par le texte du message.
- Proposition reçue d'une section → décision dans `suivi.md` du module, réponse à la section.
- Observations : `observations.md` ; relevé par `python modele/releve_observations.py` (tâche planifiée conseillée le 1er et le 16) ; décisions dans `suivi.md`, puis archivage des lignes traitées. « Lignes non comprises » au relevé → corriger leur format dans le fichier. Le nombre de règles « jamais citées » n'est pas une mesure d'utilité (une règle suivie sans incident ne laisse pas de trace) : il ne justifie aucun retrait.
- Script de `modele/` modifié : relancer son test (`test_releve.py`, `test_publier.py`, `client/test_controle.py`, `test_recalcul_k.py`, `test_installer.py`, sans argument) avant le commit ; `tests-comportement/lancer.py` : une question pilote (`--ids Q02`).
- Relevé : recalculer k à partir des nouvelles lignes d'`estimations.md` par `python modele/recalcul_k.py` (affiche le k proposé, n'écrit rien ; méthode en tête du fichier ; « non comprise » → corriger la ligne, ou la marquer « exclue » avec sa raison), le proposer à l'utilisateur, puis l'écrire dans la partie Estimation du fichier à la demande (changement mineur, publié). Un écart net entre types de tâches ou entre modèles → proposer un k par type.
- Relevé : règles `/clearprob` dues à l'examen ou à compléter → les signaler à l'utilisateur, par section (il lance `/clearprob` là-bas).
- Premier message après un `/clear` ou un redémarrage : vérifier par `ListAgents` que cette session est listée.
