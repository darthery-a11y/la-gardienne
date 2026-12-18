# Points de retour de la gardienne (outil : `restaurer.py`)

Un point de retour permet de tout remettre comme avant une opération risquée qui touche plusieurs sections (régularisation des anciennes règles, nouvel outil partagé, réorganisation des dossiers). Il réunit :
- un marqueur git posé sur `modele/` (le dépôt des sources de la gardienne) ;
- une copie des fichiers hors git que l'opération peut toucher (règles générales `~/.claude/CLAUDE.md`, fichier à la demande, skill clearprob, `<RACINE>/CLAUDE.md`, `CLAUDE.md` et `CLAUDE.local.md` des sections concernées, dossiers d'outils…), dont la liste est écrite dans un fichier texte.

Les points sont rangés dans `<GARDIENNE>/sauvegardes/<nom>/`, hors du dépôt `modele/`. Les commandes ci-dessous se lancent depuis `<GARDIENNE>`.

## Créer un point
1. Enregistrer `modele/` (aucun fichier non enregistré : `git -C modele status`). `creer` pose le marqueur git sur la version enregistrée s'il n'existe pas (il le garde s'il existe ; refus clair si le dépôt est introuvable).
2. Écrire la liste des fichiers et dossiers hors git à couvrir, un chemin absolu par ligne (lignes en `#` ignorées), par exemple `sauvegardes/sources-<nom>.txt`.
3. Voir ce qui serait copié, sans rien écrire : `python modele/sauvegardes/restaurer.py creer <nom> --sources sauvegardes/sources-<nom>.txt --tag <marqueur> --essai`
4. Puis la même commande sans `--essai`.

Noter dans ce fichier, pour chaque point en place : son nom, sa date, ce qu'il couvre et ce qu'il ne couvre pas.

Ne sont jamais couverts : les approbations d'imports externes dans `~/.claude.json` (jamais modifié à la main), les sessions et la barre latérale de l'application, les appels déjà faits à des services en ligne (irréversibles). `observations.md` et `estimations.md`, que d'autres sessions remplissent, ne sont jamais remis en arrière.

## Revenir en arrière
1. Voir ce qui a changé, sans rien toucher : `python modele/sauvegardes/restaurer.py verifier <nom>` (signale aussi les chemins trop longs pour Windows, plus de 259 caractères)
2. Tout remettre : `python modele/sauvegardes/restaurer.py appliquer <nom> --oui`
   - tout ou rien : un chemin trop long, ou un marqueur git illisible, arrête avant le premier changement, avec le chemin en cause ;
   - fichiers modifiés ou disparus : remis ;
   - fichiers ajoutés depuis dans les dossiers couverts : **déplacés** dans `<nom>/mis-de-cote-<date>/`, jamais supprimés, rangés à plat (numéro et nom), avec leur emplacement d'origine dans `liste.tsv` du même dossier ;
   - `modele/` : fichiers remis au marqueur et fichiers ajoutés retirés, enregistré par un commit (l'historique garde tout).
3. Ensuite : `python modele/client/controle.py --toutes`, puis `python modele/generer_registre.py`. Une session déjà ouverte garde les anciennes règles jusqu'à son `/clear`.

## Tests
`python modele/sauvegardes/test_restaurer.py` → « OK » (cas construits : fichier modifié, disparu, ajouté, fichier prévu absent puis créé, dossier `.venv` exclu, fichier ajouté et modifié dans git, journal gardé, essai de création sans écriture, marqueur posé s'il manque, gardé s'il existe, dépôt introuvable refusé).
