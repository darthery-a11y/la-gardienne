---
name: clearprob
description: Bilan CLEARprob — extrait de la discussion les compétences de résolution de problème réutilisables et les range après accord. Lancé par l'utilisateur (/clearprob), ou par Claude seulement lors du contrôle de fin de projet (« fini ? ») ; les règles retenues restent le choix de l'utilisateur.
---

# CLEARprob

Skill utilisateur v1.0, tenu par la gardienne (source : `<GARDIENNE>/modele/clearprob/SKILL.md`, recopiée à l'identique ici). Lancé par `/clearprob`, ou par Claude seulement lors du contrôle de fin de projet (règle générale sur la fin de projet). Rien n'est écrit sans accord explicite. Coût visé : < 3k tokens.

## 0. Adaptation à la section
- Lire `.claude/clearprob-local.md` du dossier de travail ; absent → celui du premier dossier parent qui en a un, sans remonter au-dessus du dossier de la section (`<RACINE>/<section>/`) : événements propres à la section (C), emplacements réels (A), 2 ou 3 exemples de règles. Aucun → étapes génériques seules. Chaque fichier se lit directement par son chemin (Read), sans lister ni chercher dans le dossier : hors du dossier de travail, seule cette lecture est autorisée.
- Ajustement utile à la section (événement, emplacement, exemple) → le proposer en une ligne ; après accord, l'écrire dans le fichier lu (aucun → `.claude/clearprob-local.md` du dossier de travail, le créer) ; fichier d'un dossier parent et session lancée par une autre → le transmettre à la session mère, comme pour les règles (partie A).
- Ajustement utile à toutes les sections → message à la gardienne, au lieu de le garder ici.
- Ne jamais toucher aux étapes C-L-É-A-R ni aux critères d'évaluation.

## C — Collecter
Relire la discussion (et `rapports/` s'il y en a). Ne retenir que les **événements** :
- échec, impasse, détour coûteux (> ~3 appels ou une relance) ;
- correction ou recadrage de l'utilisateur ;
- approche validée par l'utilisateur (« garde ça », « parfait ») ou succès non évident ;
- hypothèse contredite par un test ou une mesure ;
- demande d'une autre session touchant `CLAUDE.md`, un format verrouillé ou un fichier partagé ;
- événements de `.claude/clearprob-local.md`.
- **Correction de l'utilisateur** : chercher la règle chargée qui couvrait le cas (global, commun, blocs importés, partie `## CLEARprob`). Elle existe → observation « non respectée » selon la partie Observations du fichier à la demande (`~/.claude/regles-a-la-demande.md`) (règle locale citée `section · L-nn`, ou `section/bot · L-nn` pour un bot), et la leçon devient sa reformulation. Elle n'existe pas → circuit normal.
Aucun événement → le dire en une ligne et s'arrêter.

## L — Leçon
Pour chaque événement : cause racine (pas le symptôme), puis une règle **actionnable** :
`Quand <situation reconnaissable>, <action> (au lieu de <erreur>).`

## É — Évaluer (tous les critères, sinon écarter)
- **Réutilisable** : servira à d'autres problèmes, pas seulement à celui-ci.
- **Non évidente** : un Claude par défaut ne le ferait pas spontanément.
- **Vérifiée** : issue d'un fait observé, pas d'une supposition.
- **Nouvelle** : absente des règles déjà chargées (global, commun, blocs importés) et de celles lues en A.
- Événement écarté seulement parce qu'il ne servira pas ailleurs, mais qui est un essai échoué vérifié → l'inscrire, après accord, dans `impasses.md` de la section, au lieu de le perdre.
- `impasses.md` : à la racine de la section (`<RACINE>/<section>/impasses.md`), créé à la première entrée, ajout en fin de fichier ; une ligne : `- JJ/MM/AAAA · sujet · essayé : X · échec : Y`.

## A — Arbitrer (emplacement et doublons)
Lire d'abord : `CLAUDE.local.md` (partie `## CLEARprob`), `MEMORY.md` du projet, skills concernés.
- **Examens** des règles de `## CLEARprob` (âge = date de sa preuve ; dernier examen = `ex. N j`). Palier atteint et pas encore fait → une ligne par règle, désignée par son contenu (l'identifiant reste dans le fichier) : 15 j, appliquée et comprise ? 30 j, confirmée par un cas revenu ou une observation (`grep "section · L-nn"` dans `<GARDIENNE>/modele/observations.md`) ? 60 j sans confirmation : la situation s'est-elle représentée ? Non → proposer de déplacer la règle dans la mémoire du projet, au lieu de la retirer. Après réponse, ajouter `; ex. N j` dans la preuve. Règle sans date ou sans `[L-nn]` → les ajouter (date inconnue : date du jour).
| Portée | Emplacement |
|---|---|
| Vaut pour tout problème de la section | `CLAUDE.local.md`, partie `## CLEARprob` (la créer à la première règle ; 12 lignes max) |
| Vaut pour une tâche ou un sous-domaine | mémoire du projet (type feedback) ou skill concerné |
| Section orchestratrice : vaut pour toutes ses sous-discussions | `CLAUDE.md` partagé, après accord de l'utilisateur |
| Section orchestratrice : vaut pour une seule sous-discussion | transmettre à cette discussion, jamais écrire dans ses fichiers |
| Procédure répétée à plusieurs étapes | proposer `/skiller` |
| Session lancée par une autre (sous-session, session de tâche) : la règle touche la procédure, le skill ou les briefs de la session mère | message à la session mère (identifiant : `list_sessions` avec `linked`, champ `startedBy`) : règle, preuve, emplacement proposé ; elle décide et écrit, jamais la sous-session |
| Vaut pour plusieurs sections | message à la gardienne ; si elle refuse (règle non générique) → `CLAUDE.local.md` ou abandon |
| Règle d'un module (global, commun, bloc) qui a servi ou gêné | observation selon la partie Observations du fichier à la demande (`~/.claude/regles-a-la-demande.md`), avec son identifiant |
| Fait ou décision ponctuels | mémoire projet, pas une compétence |
- Règle proche existante → **fusionner ou préciser**, jamais ajouter à côté.
- Partie `## CLEARprob` pleine → fusionner deux règles ou retirer la moins utile (le proposer).
- `impasses.md` au-delà de 40 lignes → proposer : fusionner celles d'un même sujet ; transformer en règle une impasse rencontrée deux fois ; retirer celles dont la cause a disparu (outil ou version changés). Jamais plus de 40 lignes.

## R — Ranger (après accord)
1. Proposer, une ligne par compétence : règle · emplacement · action (ajout / fusion / transmission / retrait / observation).
2. Attendre l'accord.
3. Écrire la règle seule à l'emplacement choisi, suivie de sa preuve courte entre parenthèses (JJ/MM/AAAA, incident en quelques mots) ; dans `## CLEARprob`, puis de son identifiant `[L-nn]` (numéro suivant de la section, jamais réutilisé).
4. Finir par : fichiers modifiés, transmissions faites, session mère comprise si la session a été lancée par une autre.
