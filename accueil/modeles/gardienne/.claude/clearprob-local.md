# Adaptation de /clearprob à la gardienne

Lu par le skill `clearprob` au début de chaque bilan. Ne change ni les étapes ni les critères : il les précise pour cette section.

## Événements propres à la section (étape C)
- Copie chargée différente de sa source (écart de `client/controle.py`).
- Règle publiée puis corrigée ou annulée (`git revert`).
- Section qui n'a pas chargé une règle attendue (import non approuvé, session hors de son dossier).

## Emplacements réels (étape A)
- Règles partagées : sources dans `modele/` (global, commun, blocs), changées selon `modele/PROTOCOLE.md`, partie « Changer une règle ».
- Règles propres à la gardienne : `CLAUDE.local.md` de ce dossier.
- Procédures : `modele/PROTOCOLE.md`.
