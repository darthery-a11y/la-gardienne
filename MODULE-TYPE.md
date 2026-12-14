# Création d'un bloc ou d'un module — modèle
Avant tout : `PROTOCOLE.md`, « Changer une règle » (généricité, identifiants, texte validé par l'utilisateur, test). Rien n'est copié chez les sections, aucun fichier d'état n'y est créé, et `REGISTRE.md` est généré : ne rien y écrire.

## Bloc optionnel (règle suivie par au moins 2 sections, sans l'être par toutes)
Un seul fichier, `blocs/<bloc>.md` :
```
# Bloc B-XXX — <objet> (tenu par la gardienne)
Clients : <section>, <section>
- <règle>. [B-XXX-01]
```
Ensuite : chaque client ajoute l'import dans son `CLAUDE.local.md` (PROTOCOLE, « Sections et blocs » : syntaxe, approbation des imports externes) ; commit ; `python client/controle.py --toutes` ; `python generer_registre.py`.

## Module à part entière (source recopiée hors de `modele/`, comme le global ou le skill /clearprob)
Dossier `modele/<module>/` : la source, `MODULE.md` (ci-dessous), `DEPLOIEMENT.md` (sur le modèle de `clearprob/DEPLOIEMENT.md`), `suivi.md` (propositions reçues, origine de chaque règle).
À brancher dans les scripts, avec un cas de test chacun : `MODULES` (source → copie chargée) et, si l'en-tête porte la version, `EN_TETES` dans `publier_module.py` ; une ligne `identique(...)` dans `client/controle.py` ; la ligne du module dans `generer_registre.py`.
Puis pilote dans une seule section avant de conclure. Hook ou settings : toujours soumis à l'utilisateur.

```
# Module <module> — fiche
- But :
- Type : skill utilisateur / règles chargées en permanence / règles lues à la demande / autre
- Version : v1.0 (JJ/MM/AAAA)
- Applicable à la gardienne : oui / non
- Clients cibles :
- Source et copie chargée :
- Lignes chargées en permanence :
- Dépendances :
- Installation et mise à jour : `DEPLOIEMENT.md`. Propositions reçues et origine des règles : `suivi.md`.

## Versions (format : version · date · changements · pilote)
```
