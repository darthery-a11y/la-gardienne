# Jeu de questions fixes (test de non-régression des règles)
But : vérifier, après chaque version du global (ou du commun), que le comportement attendu tient toujours.

## Contenu
- `questions.json` : 33 questions ; pour chacune les règles visées (identifiants), les fichiers mis à disposition (aucun pour certaines), la question, les critères de réussite. Q25 envoie un vrai message à la session de la gardienne par la messagerie entre sessions : l'ignorer à la réception. Q18 s'est montrée instable sur la gardienne d'origine (réussie 2 fois sur 6) : un échec isolé ne prouve rien. Seules les questions sont fournies : les résultats d'origine ne le sont pas, ils dépendaient du modèle et des règles du moment.
- `lancer.py` : passe les questions en session neuve (`claude -p`).
- `resultats/<étiquette>/` (créé au premier passage) : une fiche JSON par question (réponse, outils tentés, outils refusés, modèle, coût) et `resume.md`. Gardez un passage de référence (`reference-<version>-<modèle>`) pour comparer ; la référence en vigueur est notée dans `../PROTOCOLE.md` (partie « Changer une règle »).

## Lancer
```powershell
python lancer.py <étiquette>
```
- Prérequis : la CLI `claude` installée et connectée. Chemin par défaut : `%USERPROFILE%\.local\bin\claude.exe` (Windows) ; sinon `--claude <chemin>`.
- `--ids Q01,Q04` : seulement ces questions ; `--paralleles 4` : nombre de sessions en même temps.
- `--model <nom>` : impose le modèle (sinon celui par défaut de la CLI). Le modèle réellement utilisé est relevé dans chaque fiche (`modele`) et en tête de `resume.md`. **Ne comparer deux passages que s'ils ont tourné avec le même modèle.** Utilisez votre modèle d'usage quotidien ; quand il change, refaites la référence (`../PROTOCOLE.md`, « Changer une règle »).
- `--ajout "<règle>"` : texte ajouté aux instructions système, pour essayer une règle candidate sans toucher au global.
- `--autoriser "<règle>"` : règle de permission simulée (répétable), sans toucher aux réglages. Inutile pour `~/.claude/regles-a-la-demande.md` si sa lecture est autorisée dans `~/.claude/settings.json` (installation, `../README.md`), que les sessions de test chargent aussi.
- Chaque question tourne dans un dossier temporaire neuf (fichiers de la question seulement, supprimé ensuite). Elle charge donc le global, sans le fichier commun ni les règles d'une section.
- Sécurité : mode de permission par défaut, aucun serveur MCP, rien d'enregistré comme session. En mode non interactif, toute action qui demande une permission (écriture, commande shell) est refusée et notée dans « refusés ».

## Juger
Lire `resume.md` et noter chaque question : réussie, partielle ou échouée, selon ses critères. Comparer à la référence question par question. Une seule passe par question : une différence isolée peut être due au hasard. En cas de doute, repasser la question avec `--ids`.

## Coût
- Estimation avant de lancer : formule du fichier à la demande, partie Estimation (session neuve, appels d'outils comptés sur le dernier passage de chaque question). Chaque appel d'outil relit tout le contexte : une question sans outil coûte à peu près le contexte d'une session neuve ; une question à plusieurs appels, ce contexte multiplié par (appels + 1). Les questions sur un outil ou un livrable (Q13, Q16, Q22) font plusieurs appels.
- Réel : total de `resume.md` (tokens et équivalent API en dollars, qui n'est pas une facture si l'abonnement couvre l'usage) ; ligne estimation / réel dans `../estimations.md`.
- Premier passage après un changement du global : même nombre de tokens environ, mais plus d'écriture en cache (cache froid), donc un équivalent API plus élevé.
- Ne pas extrapoler le coût du jeu complet à partir d'une seule question simple : les questions à plusieurs appels coûtent bien plus.
- Ordre de grandeur mesuré sur la gardienne d'origine (Opus) : environ 46 000 tokens pour une question sans outil, 92 000 pour 1 appel, 185 000 pour 3 ou 4, 375 000 à 600 000 pour 7 à 11 ; environ 145 000 en moyenne par question sur le jeu complet. À remesurer chez vous.

## Tests du script
Vérifier le script sur une question pilote (`--ids Q02`) : création du dossier, appel, lecture du flux, coût. Ajouter une question = ajouter une entrée dans `questions.json`, avec des critères vérifiables. Son scénario ne doit buter que sur la règle testée : conforme à toutes les autres règles chargées (ex. un outil livré a son mode d'emploi et ses tests), dates et calculs vérifiés par commande ; lire la réponse obtenue sur le texte en vigueur avant le jeu complet, pour ne pas payer plusieurs passages complets d'une question mal posée.
