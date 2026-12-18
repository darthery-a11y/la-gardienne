# Module comportement-general — fiche
- But : règles de comportement communes à toutes les sessions (sobriété, efficacité, accord avant opération coûteuse), dans `~/.claude/CLAUDE.md`, chargé par toutes les sessions sans copie chez les sections.
- Type : règles chargées en permanence (fichier global) + règles lues à la demande. Sources uniques : `modele/comportement-general/CLAUDE-global.md` → `~/.claude/CLAUDE.md` et `modele/comportement-general/regles-a-la-demande.md` → `~/.claude/regles-a-la-demande.md`, recopiées à l'identique par la gardienne seule.
- Version : v1.0 (déployée le JJ/MM/AAAA)
- Applicable à la gardienne : oui (elle est aussi cliente).
- Clients cibles : toutes les sections, et toute session ouverte hors de `<RACINE>`.
- Fichiers chez le client : aucun fichier du module ; `CLAUDE.local.md` (règles de comportement propres à la section, chargé nativement par Claude Code).
- Application chez les clients : aucune (rien à installer ni à confirmer) ; chaque session charge le global à son démarrage ou après `/clear`. Texte de chaque version validé par l'utilisateur avant publication. Retrait ou fusion d'une règle locale, même doublon du global : soumis à l'utilisateur dans la section (fichier commun).
- Droits de la gardienne : seule à modifier `~/.claude/CLAUDE.md` et `~/.claude/regles-a-la-demande.md`, et seulement en y recopiant une version validée par l'utilisateur (`publier_module.py`) ; autorisation d'écriture à prévoir dans le `.claude/settings.local.json` de la gardienne.
- Lignes chargées en permanence : à mesurer à l'installation, puis à chaque version (budget conseillé ≲ 45 lignes de règles). Toute version garde ce budget : fusionner avant d'ajouter. Plafond en mots du global vérifié par `publier_module.py` (`BUDGETS`) : la publication est refusée au-delà, sauf `--depasser-budget` ; sans lui, le global grossit sans fin.
- Dépendances et conflits : le skill `/clearprob` renvoie à la partie Observations du fichier à la demande (la garder à ce nom) ; la lecture de ce fichier doit rester autorisée dans `~/.claude/settings.json` (vérifiée par `controle.py`). Le global ne contient rien de propre à une section.
- Écartées : un client ne peut pas écarter une règle générale (elle est chargée partout) ; il peut la rendre plus stricte en local ou proposer un changement.
- Installation : `DEPLOIEMENT.md`. Propositions reçues et origine des règles : `suivi.md` (règles livrées : « d'origine », voir `../ORIGINE.md`). Preuves : `journal.md`.

## Versions (format : version · date · changements · pilote)
- v1.0 · d'origine · règles de déploiement d'une gardienne vierge · —
