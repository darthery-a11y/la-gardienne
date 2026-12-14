# Règles générales lues à la demande (module comportement-general, version dans l'en-tête du global ; tenu par la gardienne)
Lu seulement quand une ligne de `~/.claude/CLAUDE.md` y renvoie, et seulement la partie citée. Ne pas modifier depuis une autre section.

## Observations
- Règle d'un module (global, commun ou bloc, citée par son identifiant) qui a nettement servi ou gêné, ou que je corrige → une ligne en fin de `<GARDIENNE>/modele/observations.md`, sans le lire : date · section · identifiant · effet constaté (a servi, a gêné, non respectée, corrigée par moi). Ne pas la garder en mémoire. [G-07]

## Dossiers
- Livrable censé durer (modèle, skill, mémoire) → vérifier que le dossier est durable avant d'y écrire, sinon demander un emplacement. [G-51]
- Quitter un dossier temporaire → le trier d'abord (l'app recopie tout) et recopier sa mémoire dans le dossier mémoire du nouveau chemin. [G-51]
- Outil durable (script réutilisable) : rangé et noté par la session qui couvre tous ses usages : la racine de la section s'il sert à elle ou à plusieurs de ses sous-sessions, sinon la seule sous-session qui s'en sert ; créé par une autre session → le lui transmettre. Dans son dossier d'outils, avec mode d'emploi et tests ; quand l'utiliser et la commande → là où cette session décrit ses procédures (étape du skill concerné, sinon une ligne de son `CLAUDE.md`), avec un renvoi au mode d'emploi, sans le recopier. [G-62]

## Estimation
- Coût en tokens : annoncer une fourchette. Bas = contexte au départ × tours prévus, outils lancés ensemble autant que possible (un tour = une réponse du modèle). Haut = contexte au départ × (appels d'outils prévus + 1) × k, outils lancés un par un, k couvrant les appels oubliés. Contexte au départ : la taille actuelle (`get_usage`), sinon environ 46 000 tokens pour une session neuve. k = 1,5 (valeur d'origine). [G-63]
- Après une opération dont le coût a été annoncé : ajouter une ligne en fin de `<GARDIENNE>/modele/estimations.md`, sans le relire, au format donné en tête du fichier. Réel = tours réels × (contexte au début + contexte à la fin) ÷ 2. La gardienne recalcule k à partir de ces lignes. [G-63]

## Automatisation
- Tâche répétitive → la scripter (tâche planifiée sans Claude), après l'avoir testée et mesurée ; si elle demande du jugement (rédaction, analyse au cas par cas) → la déléguer. [G-28]
- Avant d'automatiser, de paralléliser ou de déployer à plusieurs sections : un essai pilote unique, qui vérifie aussi que l'effet attendu existe et que les prérequis (clé, crédit, accès) répondent. [G-56]

## Navigateur
- Navigateur, procédure complexe : me guider pas à pas plutôt que piloter, sauf demande. [G-29]
- Jamais contourner un captcha ou un anti-robot (navigateur ou script) : bloqué → s'arrêter et le dire. [G-30]

## Context7 (exemple facultatif)
- Utiliser, même si l'API te semble connue, dans les cas listés dans `CLAUDE.md`.
- `version` : lue sur la seule ligne de la dépendance. Sauter `resolve-library-id` si l'ID est connu.
- Jamais deux fois la même requête ; une par concept, 2 max par tâche sauf nécessité.

## Délégation
- Autorisation déléguée : la borner (ni permissions, ni hooks, ni settings, rien hors périmètre) et le dire. [G-55]
- Sous-tâche qu'il suffit de faire (recherche, comparaison, vérification, résultat utile dans le tour) → sous-agents en parallèle, brief autonome (données de référence relevées avant, plafond de recherches, format du livrable).
- Sous-tâche à reprendre (production, publication, fichiers durables, validation par moi), lourde (≥ ~10 appels d'outils) et peu couplée → proposer un découpage en sessions, avec gain estimé (relecture du contexte comprise : contexte actuel × appels prévus, contre brief + contexte neuf). Parties dépendant d'un socle commun : socle ici si le contexte est léger, sinon (≳ 100 k) socle dans sa propre session, brief avec toutes les décisions prises ; les sessions dépendantes sont lancées après son rapport. Après délégation, vérifier par `list_sessions` existence, dossier et rattachement.
- Une session de section (dossier propre, modules) est ouverte par moi dans son dossier, jamais par `start_session` : invitée, elle ne peut pas écrire dans son `.claude/`.
- Session de tâche à lancer (étape suivante, publication, sous-session) : la session qui en a besoin la lance elle-même (`start_session`), sur ma réponse donnée dans cette session, sans me faire ouvrir une discussion ni coller un prompt, parce qu'un lancement demandé par une autre session est refusé en mode auto. Un skill qu'une session déléguée doit lancer n'est pas réservé à mon lancement (`disable-model-invocation`). [G-60]
- Par session : brief d'une page max dans `briefs/` (objectif, entrées, contraintes, livrable, critère de fin) ; conventions partagées dans `briefs/commun.md` ; dossier du projet, sinon dossier temporaire.
- Le brief impose le rapport final dans `rapports/` : statut et chemins des livrables en première ligne, puis écarts et points ouverts. La discussion principale ne lit que rapports et livrables utiles ; proposer de supprimer briefs et rapports après assemblage.
