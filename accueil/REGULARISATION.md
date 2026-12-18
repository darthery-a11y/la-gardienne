# Régularisation d'un environnement déjà utilisé (procédure lue par la gardienne)

Situation : La gardienne vient d'être installée chez un utilisateur qui avait déjà des projets, des sessions et des règles. Il faut tout recenser, puis faire entrer chaque règle dans le système (global, commun, bloc, local) **sans rien casser**.

Partage des rôles :
- `inventaire.py` (même dossier) fait le recensement, en lecture seule ;
- Claude (la session de la gardienne) lit, classe et propose ;
- l'utilisateur décide. Le niveau suggéré par le script n'est qu'une suggestion.

Notations : `<RACINE>` désigne le dossier des projets, `<GARDIENNE>` le dossier de la section de la gardienne (le dépôt est dans `<GARDIENNE>/modele/`) et `~` le dossier personnel. Les chemins réels sont dans `~/.la-gardienne/installation.json`.

Point de départ attendu, posé par l'accueil (`ACCUEIL.md`) : l'ancien global (`~/.claude/CLAUDE.md`) et l'ancien commun (`<RACINE>/CLAUDE.md`) ont été sauvegardés. Leur contenu reste actif, recopié dans les dossiers de règles que Claude Code charge au démarrage de toute session : `~/.claude/rules/anciennes-regles-globales.md` et `<RACINE>/.claude/rules/anciennes-regles-communes.md` (imports relatifs réécrits en chemins absolus). Ces deux fichiers sont temporaires : retirés seulement à l'étape 7. Le global et le commun restent identiques à leur source : le contrôle n'a aucun écart à attendre, et les publications se font normalement pendant toute la régularisation.

## Règles de conduite (valent pour toutes les étapes)
- Rien n'est supprimé, déplacé ni remplacé sans l'accord écrit de l'utilisateur, donné dans cette session pour une liste précise.
- Ce qui est retiré est gardé : dans le point de retour, et dans la sauvegarde de l'accueil.
- Ni permissions, ni hooks, ni réglages ne sont modifiés. Les modifier relève toujours de l'utilisateur.
- On ne touche jamais `~/.claude.json` à la main.
- Chaque étape laisse une preuve : chemin, sortie de commande ou citation. Les preuves sont notées dans le rapport de régularisation (`<GARDIENNE>/regularisation/<JJ-MM-AAAA>/rapport.md`).
- Une étape qui échoue arrête la régularisation du projet concerné. On le dit à l'utilisateur, et on ne corrige rien en dehors du plan accepté.
- Avec l'utilisateur : phrases simples, sans jargon. Une règle se désigne par ce qu'elle dit, jamais par son identifiant.

## 1. Point de retour d'abord
1. Produire la liste des fichiers à protéger (aucune écriture hors du dossier de sortie) :
   `python <GARDIENNE>/modele/accueil/inventaire.py --sortie <GARDIENNE>/regularisation/<JJ-MM-AAAA> --oui`
   Les racines et le dossier de la gardienne sont lus dans la configuration. Sinon : `--racine DIR` (répétable) et `--gardienne DIR`.
2. Relire `point-de-retour.txt`. On y trouve les fichiers de règles, les fichiers importés, les skills, les commandes, les agents et les dossiers de mémoire. Les réglages (`settings*.json`) n'y sont pas : ils peuvent contenir des secrets, et cette procédure ne les modifie pas. Ajouter à la main tout fichier que le plan touchera et qui manquerait.
3. Créer le point de retour, dans cet ordre, depuis `<GARDIENNE>` (mode d'emploi : `modele/sauvegardes/LISEZMOI.md`). `restaurer.py` ne pose pas lui-même le marqueur git : il note seulement son nom. Sans marqueur, `verifier` et `appliquer` s'arrêtent sur une erreur de git.
   1. `git -C modele status --short` : la sortie doit être vide. Sinon, montrer les fichiers à l'utilisateur et, avec son accord, les enregistrer (`git -C modele add -A`, puis `git -C modele -c user.name="La gardienne" -c user.email=gardienne@local commit -m "Avant régularisation"` ; l'identité donnée évite l'échec sur un poste où git n'a pas de nom configuré).
   2. Poser le marqueur : `git -C modele tag avant-regularisation-<JJ-MM-AAAA>`. Contrôle : `git -C modele tag --list avant-regularisation-<JJ-MM-AAAA>` affiche ce nom.
   3. Voir ce qui sera copié, sans rien écrire : `python modele/sauvegardes/restaurer.py creer avant-regularisation-<JJ-MM-AAAA> --sources regularisation/<JJ-MM-AAAA>/point-de-retour.txt --tag avant-regularisation-<JJ-MM-AAAA> --essai`
   4. La même commande sans `--essai`.
4. **Vérifier** : `python modele/sauvegardes/restaurer.py verifier avant-regularisation-<JJ-MM-AAAA>` ne doit signaler aucun écart (ni dans les fichiers, ni dans `modele/`). Comparer le nombre de fichiers copiés au nombre de lignes de la liste. Sans cette vérification, on ne va pas plus loin. Erreur de git à cette étape : le marqueur manque (revenir au point 3.2), le point de retour déjà créé reste bon.

## 2. Inventaire
Lire `inventaire.md` en entier. Si un fichier a changé depuis le point de retour, relancer le script.
- **Points à regarder** : chemins à régler (étape 4).
- **Projets** : un tableau par projet (état, sessions, règles, imports, réglages, skills, mémoire).
- **Doublons** : règles qui disent la même chose à plusieurs endroits.
- **Fichiers de secrets laissés de côté** : le script ne les a pas ouverts. Ne pas les ouvrir non plus. Les signaler seulement s'ils sont mal placés (par exemple, un `.env` dans un dossier publié).

`regles-existantes.tsv` donne une ligne par règle : identifiant provisoire (R001…), fichier, projet, ligne, texte, groupe de doublons, niveau suggéré, règle proche de la gardienne. Les valeurs qui ressemblent à une clé y sont remplacées par `[MASQUÉ]`.

Limites du script, à corriger par la lecture :
- il prend chaque puce ou paragraphe pour une règle, y compris les lignes de rôle et de procédure ;
- il rapproche les règles par leurs mots, pas par leur sens : deux règles contraires peuvent être rapprochées, et deux règles de même sens mais formulées autrement peuvent ne pas l'être (seuil réglable : `--seuil`, 0.6 par défaut). Deux lignes courtes de même forme qui ne diffèrent que par quelques mots échangés (« Mot de contrôle … : ANANAS » et « … : BANANE ») ne sont pas rapprochées ; un même texte écrit à deux endroits l'est toujours ;
- il ne lit que les premières lignes des historiques de sessions, jamais les conversations.

## 3. Lecture et classement de chaque règle
Relire chaque règle **dans son fichier** (pas seulement dans le TSV), avec ses voisines, puis décider de sa nature :
- **rôle ou procédure du projet** : elle reste dans le `CLAUDE.md` du projet, sans changement ;
- **règle de comportement** : il faut lui choisir une destination.

| Destination | Quand | Indice du script |
|---|---|---|
| Global (`~/.claude/CLAUDE.md`, source dans `comportement-general/`) | utile à toute session, même ouverte hors de `<RACINE>` | `global?` |
| Commun (`<RACINE>/CLAUDE.md`, source dans `commun/`) | organisation de tous les projets | `commun?` (présente dans tous) |
| Bloc (`modele/blocs/`, importé par ses clients) | suivie par au moins 2 projets, sans l'être par tous | `bloc?` |
| Local (`CLAUDE.local.md` du projet) | propre à un seul projet, ou exception décidée par l'utilisateur pour ce projet | `local` |
| Retrait | doublon, règle périmée, trace historique | `doublon-gardienne?`, groupe Dxx |

Cas à traiter :
- **Doublon d'une règle de la gardienne** (`doublon-gardienne?`, colonne `proche_gardienne`) : comparer les deux textes. Même sens → retrait proposé. Détail propre au projet → réduire la règle locale à ce détail.
- **Conflit avec une règle de la gardienne** : le script ne distingue pas un conflit d'un doublon, c'est la lecture qui tranche. La règle la plus stricte ne l'emporte que si l'utilisateur la retient. Elle est alors gardée en local, avec sa date de décision, et n'est jamais fusionnée dans le global ni dans le commun.
- **Doublons entre projets** (même groupe Dxx) : une seule règle à la bonne destination ; les copies sont retirées après vérification de la destination.
- **Doublon entre un projet et son sous-projet** : le sous-dossier charge déjà les fichiers de règles de son parent. On garde la règle au parent et on retire la copie du sous-projet, après un test en session neuve dans le sous-dossier.
- **Règle périmée** (outil disparu, chemin absent, situation close) : retrait proposé, avec la preuve qu'elle est périmée.
- **Origine inconnue** : demander à l'utilisateur d'où elle vient **avant** tout retrait. Un test synthétique seul ne suffit jamais pour conclure.
- **Mémoires** : une mémoire qui redit une règle est réduite à son détail propre, ou retirée. Une mémoire qui porte un fait reste en place.
- **Règle nouvelle pour le global, le commun ou un bloc** : elle suit `PROTOCOLE.md`, partie « Changer une règle » (texte complet soumis, identifiant, test).

Le classement est écrit dans le TSV, dans deux colonnes ajoutées à la main : `destination` et `raison`.

## 4. Chemins
Ces points se règlent **avant** de toucher aux règles du projet concerné :
- **Session hors de son dossier** (dossier temporaire, hors racine) : elle ne charge ni le commun ni les blocs. Lui demander de s'installer dans le dossier de son projet (outil de changement de dossier de l'application, s'il existe), ou proposer d'ouvrir une nouvelle session dans le bon dossier. Puis `/clear` et vérification.
- **Mémoire sous un chemin temporaire** (« mémoire en dossier temporaire ») : condition bloquante. La recopier dans le dossier mémoire du chemin durable du projet (`~/.claude/projects/<chemin encodé>/memory/`), ajouter ses lignes à `MEMORY.md`, puis comparer les contenus. L'ancienne copie n'est supprimée qu'avec l'accord de l'utilisateur. Rien d'autre n'est fait pour ce projet avant cette vérification.
- **Mémoire sans projet connu** : demander à l'utilisateur à quel projet elle appartient, puis procéder comme ci-dessus.
- **Projet hors racine** : **ne jamais déplacer un dossier**, car la mémoire et l'historique sont liés au chemin. Proposer de le laisser où il est (il garde le global, pas le commun), ou d'ouvrir une nouvelle section dans `<RACINE>` qui reprend son rôle, l'ancien dossier restant intact.
- **Deux rôles dans un même dossier** (« plusieurs sessions actives » : vérifier d'abord, car il peut s'agir de vieilles conversations du même rôle) : proposer un sous-dossier ou une nouvelle section pour le second rôle, créé par l'utilisateur.
- **Session dont le dossier n'existe plus**, **projet sans session** : demander à l'utilisateur si le projet vit encore. On ne crée ni ne supprime rien de soi-même.
- **Import introuvable** : retrouver la cible (renommée, déplacée), ou proposer de retirer la ligne.

## 5. Plan présenté en une fois
Un seul message, par projet, en langage simple :
- ce qui change : règle, destination, raison ;
- ce qui ne change pas : rôle, procédures, mémoire, réglages ;
- les chemins à régler (étape 4) ;
- les questions ouvertes : origine inconnue, conflits, choix entre deux formulations ;
- ce qui sera retiré, et où l'ancien texte reste gardé.

Ajouter le coût estimé et l'ordre proposé : projet pilote, puis les autres. Attendre l'accord écrit de l'utilisateur. Il vaut pour ce plan seulement ; un plan modifié se présente de nouveau.

## 6. Pilote, puis les autres
1. Choisir comme pilote un projet simple et actif, avec l'utilisateur.
2. Appliquer le plan à ce seul projet : `CLAUDE.md` (rôle et procédures), `CLAUDE.local.md` (règles locales, puis imports des blocs choisis, chemins absolus, chaque espace précédé de `\`), mémoire. Faire ensuite approuver les imports externes (`PROTOCOLE.md`, partie « Sections et blocs »).
3. Tester en **session neuve** dans le dossier du projet : elle cite sans outil une règle du global, une du commun, chaque bloc importé et une règle locale. Une session déjà ouverte garde l'ancien contexte : elle ne prouve rien.
4. Laisser un ou deux jours d'usage normal. Ensuite seulement, passer aux autres projets, un à la fois, avec le même test pour chacun.

## 7. Contrôle et fin
Pour chaque projet régularisé, puis à la fin :
- `python <GARDIENNE>/modele/client/controle.py --toutes` : aucun écart ;
- `python <GARDIENNE>/modele/restes.py` : aucun renvoi cassé, aucun identifiant retiré, rien de non enregistré ;
- le registre est régénéré (`python <GARDIENNE>/modele/generer_registre.py`), et les lignes `Clients` des blocs sont à jour ;
- les identifiants des sessions sont dans `<GARDIENNE>/modele/client/sessions.txt`.

Retrait des fichiers d'anciennes règles (ancien global, ancien commun) : seulement quand **toutes** leurs règles ont une destination écrite et vérifiée (grep chez la destination), et après l'accord de l'utilisateur : `python <GARDIENNE>/modele/accueil/accueil.py anciennes --retirer --essai`, puis `--oui` (déplacés dans `<GARDIENNE>/sauvegardes/<date-heure>/anciennes-regles/`, rien supprimé ; étape marquée faite). Puis relancer le contrôle et faire un test en session neuve : les anciennes règles ne sont plus citées.

## 8. Rien n'est supprimé sans accord
- Les anciens fichiers restent dans la sauvegarde de l'accueil et dans le point de retour.
- Retour arrière complet : `restaurer.py verifier <nom>` (ne change rien), puis `restaurer.py appliquer <nom> --oui`. Les fichiers ajoutés depuis sont mis de côté, pas supprimés. Les sessions ouvertes font ensuite un `/clear`.
- Le rapport de régularisation garde, pour chaque règle retirée, son texte, son ancien fichier et sa destination (ou la raison du retrait).
