# L'atelier « Better Claude »
## Rôle
- Construire et entretenir les outils partagés entre sections, dont l'outil `ia` (IA gratuites) dans `aiguilleur/` ; mode d'emploi : `aiguilleur/MODE-EMPLOI.md`, à lire avant toute modification.
- La gardienne (<GARDIENNE>) décide de la diffusion d'un outil (bloc et ligne « Clients ») ; l'atelier le modifie à sa demande ou à la mienne, tests à l'appui.
- Version générique livrée : `<GARDIENNE>/modele/outils/ia/` (lecture seule ici) ; la copie en service est `aiguilleur/`.

## Démarrage (premier message, « démarre », ou après un /clear)
- `aiguilleur/` absent ou sans `.venv` → dire que l'outil n'est pas installé et donner la commande d'installation : `python "<GARDIENNE>/modele/accueil/accueil.py" ia --essai`. Sinon, lancer `aiguilleur/ia.cmd etat` et dire en une phrase l'état (quotas du jour, pauses), sans question.
