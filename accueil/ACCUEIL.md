# Accueil au premier démarrage — procédure lue par Claude

But : mener quelqu'un qui vient de télécharger ce dépôt jusqu'à une gardienne en service, depuis **une seule** session Claude Code ouverte dans le dossier du dépôt. Les gestes sûrs et répétables sont faits par `accueil/accueil.py` (et `installer.py`) ; les choix et le guidage sont faits ici, avec l'utilisateur.

## Règles de conduite pendant l'accueil
- Avant chaque étape, `python accueil/accueil.py etat` : il dit l'étape suivante et la commande. Il sert aussi de reprise dans une autre session (même endroit, même état).
- Toute commande qui écrit : d'abord avec `--essai`, montrer à l'utilisateur ce qu'elle fera, en phrases simples ; puis, après son accord écrit, la même commande avec `--oui`. Sans `--oui`, une commande lancée par Claude refuse d'elle-même (pas de terminal pour répondre).
- Une seule question à la fois, sauf choix liés. Ne poser une question que devant un vrai choix ; sinon, proposer le choix par défaut et le faire après accord.
- Parler de ce que font les choses (« le dossier qui contient toutes vos sections »), pas de leur nom technique. Termes à expliquer au premier usage : section (un dossier de travail avec son rôle), session (une discussion Claude Code ouverte dans ce dossier), gardienne (la session qui tient les règles).
- Refus de l'utilisateur : le respecter, puis `accueil.py marquer <étape> refuse --note "<raison>"`. Rien n'est supprimé, rien n'est écrasé : les scripts sauvegardent avant de remplacer.
- Chemins des commandes : ceux que donne `etat` (avant la partie 3, le dépôt téléchargé ; après, la copie dans `<GARDIENNE>/modele/`).
- Clés et mots de passe : jamais dans la discussion. L'utilisateur les saisit lui-même dans une fenêtre PowerShell (partie 10).
- Essai de l'accueil dans un dossier personnel de test (`--home`, `LA_GARDIENNE_CONFIG` ou `LA_GARDIENNE_COFFRE=faux`) : `comptes`, `cle` et `tester` utilisent un faux coffre, jamais le vrai coffre d'identifiants ; avec `--home`, l'état des sections et les commandes de contrôle données lisent les fichiers de ce dossier, jamais ceux du vrai poste (essai complet : README, paragraphe « Essais » de la partie « Vocabulaire des chemins »).

Noms utilisés ici : `<RACINE>` = le dossier qui contient toutes les sections ; `<GARDIENNE>` = le dossier de la gardienne, dans la racine ; `<ATELIER>` = le dossier de l'atelier « Better Claude », dans la racine (seulement si l'outil `ia` est voulu).

## 1. Présenter et détecter
1. Dire en trois phrases ce qui va se passer : choisir les dossiers, installer les règles, créer la gardienne (et, si l'utilisateur le veut, l'atelier de l'outil `ia`), créer leurs sessions, puis, s'il le veut, l'outil `ia` et les comptes d'IA gratuites. Durée et coût : quelques dizaines de minutes ; rien n'est payant.
2. `python accueil/accueil.py detecter` (lecture seule).
   - **Neuf** : continuer.
   - **Déjà utilisé** (règles globales, skills, historiques de sessions, dossiers avec des règles) : expliquer que rien ne sera perdu : les anciennes règles sont sauvegardées et restent actives (recopiées dans les dossiers de règles que Claude Code charge au démarrage de toute session), puis, après l'accueil, la gardienne fait l'inventaire et propose un plan de régularisation (partie 12). L'accueil continue normalement.

## 2. Chemins
1. Demander si l'utilisateur a déjà un dossier où il range ses projets Claude Code.
2. Montrer la liste des chemins nécessaires et le format automatique :
   - racine : `<dossier personnel>/Claude Code/` (ou son dossier de projets s'il en a un) ;
   - gardienne : `<racine>\gardienne\` (obligatoire) ;
   - atelier : sous-dossier de la racine, nommé par défaut comme l'atelier « Better Claude », **seulement si l'outil `ia` est voulu**. Le proposer avec ce qu'il apporte : des IA gratuites (Google Gemini, Groq, Cloudflare) appelées par une commande, pour résumer, transcrire, lire une page ou une vidéo, créer une image, sans dépenser le quota de Claude ; données classées A (publiques), B (personnelles, masquées sur le PC avant envoi ; installation plus lourde) ou C (jamais envoyées). Il demande trois comptes gratuits (partie 10).
3. Choix automatique : `accueil.py chemins --auto [--avec-atelier] --essai`, puis `--oui`. Choix manuel : `accueil.py chemins --racine "<dossier>" [--gardienne <nom>] [--atelier <nom>] --essai`, puis `--oui`. La gardienne et l'atelier sont toujours des sous-dossiers directs de la racine.
4. Prévenir : un dossier de section ne se renomme ni ne se déplace ensuite (la mémoire de Claude Code et les sessions sont liées au chemin).

## 3. Placer le dépôt
`accueil.py placer --essai`, puis `--oui` : copie du dépôt, historique git compris, dans `<GARDIENNE>\modele\`. Dépôt téléchargé en ZIP (sans historique) : la copie reçoit un historique neuf (`git init`, premier commit « Dépôt téléchargé ») ; l'essai montre les deux actions (copie, historique), parce que la publication des règles, le point de retour et la restauration en ont besoin ; git absent : le script propose de l'installer (`winget`), puis demande de rouvrir le terminal (ou l'application) et de relancer `placer`. Ensuite, toutes les commandes se lancent depuis cette copie (`etat` donne les chemins). Le dossier téléchargé ne sert plus ; ne rien y supprimer sans l'accord de l'utilisateur.

## 4. Règles
0. Environnement déjà utilisé seulement : point de retour d'abord. `accueil.py point-de-retour --essai`, puis `--oui` : marqueur git `avant-accueil` sur `<GARDIENNE>\modele\`, puis copie des fichiers de règles hors git (`~\.claude\CLAUDE.md`, règles à la demande, réglages, skills, `<RACINE>\CLAUDE.md` ; les fichiers des anciennes règles de l'étape 2, pas encore créés, y sont notés absents, pour être mis de côté en cas de retour) par `modele\sauvegardes\restaurer.py`. Retour en arrière possible ensuite, depuis `<GARDIENNE>` : `python modele\sauvegardes\restaurer.py appliquer avant-accueil --oui` (mode d'emploi : `modele\sauvegardes\LISEZMOI.md`).
1. `python "<GARDIENNE>\modele\installer.py" --essai --sans taches --sans mesure` : montrer la liste des actions (copie du global, des règles à la demande, des skills `/clearprob` et `/skiller`, du fichier commun ; autorisations dans `~\.claude\settings.json` : lecture des règles à la demande et de l'adaptation de `/clearprob` de chaque section, lecture et lancement d'`estimer.py` depuis toutes les sections (outil d'estimation des coûts ; README, « Estimation des coûts ») ; Context7 facultatif ; commit). Les tâches planifiées viennent à la partie 8.
2. Environnement déjà utilisé : expliquer avant l'accord que l'ancien `~\.claude\CLAUDE.md` et l'ancien `<RACINE>\CLAUDE.md` sont sauvegardés, puis recopiés, pour rester actifs, dans les dossiers de règles que Claude Code charge au démarrage de toute session : `~\.claude\rules\anciennes-regles-globales.md` et `<RACINE>\.claude\rules\anciennes-regles-communes.md` (en-tête « temporaire, retiré par la gardienne à la fin de la régularisation » ; imports relatifs réécrits en chemins absolus). Les nouveaux fichiers restent identiques à leur source : le contrôle et la publication des règles n'ont aucun écart à attendre. Refus de l'utilisateur → `--sans ancien` (les anciens fichiers restent seulement dans les sauvegardes).
3. Après accord : la même commande avec `--oui` (et les `--sans` des actions refusées, par exemple `--sans context7`). L'étape est marquée faite par l'installateur.
4. Commande `claude` absente, git absent : suivre ce qu'affiche l'installateur (il explique et propose).

## 5. Sections
`accueil.py sections --essai`, puis `--oui` : crée le `CLAUDE.md` (rôle, démarrage), le `CLAUDE.local.md` (règles propres, imports de blocs) et `.claude\clearprob-local.md` de la gardienne, et de l'atelier s'il est prévu, depuis `accueil\modeles\`. Un fichier existant n'est jamais remplacé. Un bloc n'est importé que si le dossier figure sur la ligne « Clients : » du bloc ; sinon le script le signale : c'est une décision de l'utilisateur, à prendre plus tard avec la gardienne.

## 6. Sessions
Pour chaque section créée (la gardienne d'abord, puis l'atelier) :
1. L'utilisateur crée lui-même la session. Application de bureau : nouvelle session, choisir le dossier de la section. Terminal : `cd "<dossier>"` puis `claude`. Lui demander de confirmer quand c'est fait, et d'y écrire « démarre » : la section dit ce qu'elle fait.
2. Identifiant : s'il existe un outil de liste des sessions de l'application, y trouver la session dont le dossier est celui de la section ; sinon le demander à l'utilisateur. Terminal seul (pas d'application de bureau) : les sessions ne s'écrivent pas entre elles ; `accueil.py marquer sessions refuse --note "terminal seul"`.
3. `accueil.py session "<dossier>" <id> [--nom "<nom affiché>"] --essai` (dossier : son nom sous la racine, ou son chemin complet), puis `--oui` (écrit dans `<GARDIENNE>\modele\client\sessions.txt`, seul fichier des identifiants, régénère `REGISTRE.md` et enregistre les deux dans l'historique git de la gardienne).
4. Dire à l'utilisateur que la suite se fait **dans la session de la gardienne** (son `CLAUDE.md` la renvoie ici tant que l'accueil n'est pas fini). Cette session-ci peut s'arrêter.

## 7. Approbation des imports externes
Une section qui importe un bloc (fichier hors de son dossier) ne le charge qu'après une approbation, une fois par dossier, et pour chaque sous-dossier de bot. Pour chaque dossier concerné, l'utilisateur ouvre un terminal et tape :
```
cd "<dossier de la section>"
claude
```
puis répond « Yes, allow external imports » et tape `/exit`. La question n'apparaît qu'ainsi. Ne jamais modifier `~/.claude.json` à la main. Vérifier : `python "<GARDIENNE>\modele\client\controle.py" --toutes` (aucun écart attendu, en environnement déjà utilisé aussi). Puis `accueil.py marquer imports fait --note "<résultat du contrôle>"`.

## 8. Évaluation des règles
Expliquer : le système observe ses propres règles. Chaque session note les règles qui ont servi ou gêné ; le 1er et le 16 du mois, un relevé réunit ces notes ; la gardienne le lit et propose, règle par règle, de la garder, la changer ou la retirer ; l'utilisateur décide, rien n'est retiré sans son accord. Un contrôle le lundi vérifie que chaque section charge bien ses règles.
`python "<GARDIENNE>\modele\installer.py" --seulement taches --essai`, puis `--oui` : trois tâches planifiées de Windows (relevé le 1er, relevé le 16, contrôle le lundi, à 9 h ; sorties dans `<GARDIENNE>\releve.txt` et `controle.txt`). Refus → `accueil.py marquer evaluation refuse` et dire de lancer le relevé à la main tous les 15 jours (`python modele\releve_observations.py`, depuis la gardienne).

Puis le contrôle de l'outil de mesure (étape « mesure », recommandée). Expliquer : `estimer.py` donne la fourchette de coût d'une opération, et `mesurer.py` mesure son coût réel. Pour cela, `mesurer.py` lit les historiques de sessions de Claude Code (`~\.claude\projects`), mais seulement leurs compteurs de tokens, jamais le texte des messages ; il n'écrit rien et n'ouvre aucune connexion. `verifier_mesurer.py` le vérifie : aucune modification non enregistrée, code sans écriture, réseau ni lancement de programme, essai sur un faux historique, tests. `estimer.py` lance ce contrôle avant chaque mesure et refuse de mesurer s'il échoue. La tâche quotidienne le lance aussi chaque jour à 9 h, sans attendre une mesure : résultat dans `<GARDIENNE>\modele\verification-mesurer.md`, fenêtre d'alerte en cas d'échec (sauf sur les éditions Famille de Windows, sans `msg.exe` : le résultat reste dans le fichier). Sans elle, `estimer.py` avertit à chaque mesure que le contrôle quotidien n'a pas tourné.
`python "<GARDIENNE>\modele\installer.py" --seulement mesure --essai`, puis `--oui` : tâche « La gardienne - controle mesurer » (script `<GARDIENNE>\taches\controle-mesurer.cmd`, sortie dans `<GARDIENNE>\controle-mesurer.txt`). Refus → `accueil.py marquer mesure refuse` et dire de lancer le contrôle à la main chaque jour où l'on mesure (`python modele\verifier_mesurer.py --quotidien`, depuis la gardienne). Retrait : README, « Désinstaller ».

## 9. Outil `ia` (seulement avec l'atelier)
`accueil.py ia --essai` : copie dans `<ATELIER>\aiguilleur\`, environnement Python séparé, paquets ; tailles annoncées. Classe B (données personnelles masquées) : `--classe-b`, installation plus lourde (PyTorch 2.7.1 en version processeur, puis les paquets de la classe B) et modèle de détection téléchargé au premier usage ; ne la proposer que si l'utilisateur veut envoyer des textes personnels. Après accord : `--oui`. L'essai final `ia etat` doit répondre. Mode d'emploi : `<ATELIER>\aiguilleur\MODE-EMPLOI.md`. L'outil vient avant les comptes : son environnement apporte `keyring`, le module du coffre d'identifiants, absent du Python du système. Le bloc `ia` est importé par l'atelier (son dossier figure sur la ligne « Clients » du bloc) ; sa diffusion aux autres sections est décidée ensuite avec la gardienne.
Outil refusé (`accueil.py marquer ia refuse`) ou installation en échec : sans l'outil, l'atelier laisse des renvois vers un outil absent (le contrôle et la recherche des restes les signaleraient toujours). Proposer de retirer l'atelier : `accueil.py retirer-atelier --essai`, puis `--oui` après accord : clé `atelier` retirée de la configuration, atelier retiré de la ligne « Clients » du bloc `ia` et de l'import de son `CLAUDE.local.md` (après sauvegarde), chemins de l'atelier remis en `<ATELIER>` dans le dépôt, commit ; le dossier de l'atelier est gardé, rien n'est supprimé. Les comptes (partie 10) deviennent sans objet.

## 10. Comptes des IA gratuites (seulement avec l'atelier)
1. `accueil.py comptes`, lancé avec le Python de l'outil `ia` (commande donnée par `etat`) : clés présentes ou absentes, à quoi sert chaque service, coût, adresse (`accueil\comptes.toml`). Le coût « sans carte bancaire » est une hypothèse : le vérifier avec l'utilisateur sur la page d'inscription.
2. Demander quels comptes il a déjà. Pour chaque compte manquant qu'il veut créer : guider **une étape à la fois** (`etapes` du service), et après chaque étape demander ce qu'il voit, ou une capture d'écran, parce que Claude ne voit pas son écran et que ces pages changent. Si ce qu'il voit diffère de l'étape, s'adapter à ce qu'il décrit plutôt qu'insister.
3. Saisie d'une clé : Claude ne lance jamais `cle` lui-même (la saisie attendrait une réponse que personne ne peut donner) ; il donne la ligne exacte, que l'utilisateur colle dans une fenêtre PowerShell (pas dans la discussion) : `& "<ATELIER>\aiguilleur\.venv\Scripts\python.exe" "<GARDIENNE>\modele\accueil\accueil.py" cle gemini` (ou `groq`, `cloudflare`), telle que l'affichent `comptes` et `cle`. La saisie est masquée : rien ne s'affiche, c'est normal.
4. Vérifier chaque clé : `accueil.py tester <service>`, avec le même Python (appel sans dépense : liste des modèles, ou recherche dans le catalogue pour Cloudflare). Échec → lire la raison affichée avec l'utilisateur (clé recopiée en partie, droits du jeton, identifiant de compte).
5. `accueil.py marquer comptes fait --note "<services prêts>"` (ou `refuse`). Un service sans compte n'empêche pas les autres de servir.

## 11. Fin
`accueil.py fin --essai` : récapitulatif (fait, refusé, sans objet, à faire). Le montrer à l'utilisateur, régler ou marquer chaque « à faire », puis `accueil.py fin --oui`. Rappeler en une phrase : demander « fini ? » à Claude quand un travail semble terminé ; parler à la gardienne pour changer une règle.

## 12. Régularisation (environnement déjà utilisé)
Après la fin de l'accueil, dans la session de la gardienne : suivre `accueil\REGULARISATION.md` (inventaire par `accueil\inventaire.py`, plan proposé, accord, pilote, puis le reste). À la fin, quand chaque ancienne règle a reçu sa destination : `accueil.py anciennes --retirer --essai`, puis `--oui` (les fichiers des anciennes règles sont déplacés dans `<GARDIENNE>\sauvegardes\`, plus chargés, rien supprimé). D'ici là, les publications du global et du commun se font normalement : elles ne touchent pas ces fichiers. `etat` les liste, et signale un fichier disparu.

## Pièges à connaître (les dire au moment utile, pas tous d'un coup)
- **Imports externes** : approuvés dossier par dossier, sous-dossiers de bots compris, seulement en lançant `claude` dans ce dossier (partie 7) ; vérifier par `client\controle.py`, jamais en modifiant `~/.claude.json`.
- **Syntaxe d'import** : une ligne `@` suivie du chemin absolu, chaque espace précédé de `\`, arobase ordinaire (pas le caractère pleine chasse) ; la recopier depuis un bloc de code, jamais la retaper.
- **Le fichier commun** (`<RACINE>\CLAUDE.md`) n'est chargé que par les sessions ouvertes sous la racine. Une session ouverte ailleurs (dossier temporaire) ne le voit pas : ce qui doit valoir partout va dans le global.
- **Recharger** : une session déjà ouverte garde l'ancienne version des règles jusqu'à son `/clear`.
- **Un dossier, un rôle** : une session par dossier, ouverte dans son propre dossier. Deux sessions dans le même dossier confondent leurs rôles après un `/clear` ; une session hors de son dossier ne charge pas ses règles. `controle.py --toutes` le détecte.
- **Ne pas renommer ni déplacer un dossier de section** : la mémoire et les sessions sont liées au chemin ; une session existante ne se rattache pas à un autre dossier.
- **Identifiants de session** : dans un seul fichier, `<GARDIENNE>\modele\client\sessions.txt` ; les règles y renvoient.
- **Lecture de fichiers** : dans les réglages, seules les règles `Read(...)` autorisent la lecture (une règle `Glob` est sans effet) ; un script hors du dossier de travail demande une autorisation à chaque lancement, sauf règle dans `settings.json`.
- **Accents sous PowerShell** : si les accents s'affichent mal (« Ã© »), passer la console en UTF-8 : `$env:PYTHONUTF8=1` (et, pour la sortie d'un programme dans un tube, `[Console]::OutputEncoding = [Text.Encoding]::UTF8`).
