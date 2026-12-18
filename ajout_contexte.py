"""Ajout automatique de règles à l'envoi d'un message (réglage « UserPromptSubmit » de Claude Code).

Facultatif : branché par installer.py (étape « ajout »), avec confirmation. Tenu par la gardienne, sous
surveillance de verifier_ajout.py (tâche planifiée « La gardienne - controle ajout », chaque jour à 9 h).

Ce que fait le programme : Claude Code lui passe le message de l'utilisateur. Si le message contient un mot clé
d'une partie du fichier de règles lu au besoin (~/.claude/regles-a-la-demande.md), le programme affiche le texte
de cette partie, que Claude Code ajoute au message. Sinon il n'affiche rien.

Ce qu'il ne fait jamais : écrire un fichier, lire un autre fichier que ~/.claude/regles-a-la-demande.md, utiliser
le réseau, lancer un programme, recopier le message dans ce qu'il affiche, bloquer le message (il termine
toujours par le code 0, même en cas d'erreur ; l'erreur est signalée sans aucun détail).

Réglage (~/.claude/settings.json, écrit par installer.py avec le chemin réel du dépôt) :
  {"hooks": {"UserPromptSubmit": [{"hooks": [{"type": "command",
     "command": "python \"<GARDIENNE>/modele/ajout_contexte.py\""}]}]}}
Arrêt : retirer la clé "hooks" de ~/.claude/settings.json.
Tests : python test_ajout_contexte.py ; contrôle : python verifier_ajout.py
"""
import json
import re
import sys
import unicodedata
from pathlib import Path

FICHIER = Path.home() / ".claude" / "regles-a-la-demande.md"
# Partie -> expressions recherchées (minuscules, sans tenir compte des accents ni de la casse)
MOTS = {
    "Installation": [r"\binstall", r"\bpip\b", r"\bwinget\b", r"\bconda\b", r"\bpytorch\b", r"\bcuda\b",
                     r"\bquelle version\b", r"\bmettre a jour\b", r"\bmise a jour\b"],
    "Navigateur": [r"\bnavigateur", r"\bchrome\b", r"\bfirefox\b", r"\bedge\b", r"\btableau de bord\b",
                   r"\bguide[- ]moi\b", r"\breglage", r"\bparametre", r"\becran\b", r"\bva sur\b",
                   r"\bsur le site\b", r"\bclique"],
}


def sans_accents(t):
    return "".join(c for c in unicodedata.normalize("NFD", t.lower()) if unicodedata.category(c) != "Mn")


def parties_visees(message):
    t = sans_accents(message)
    return [p for p, exprs in MOTS.items() if any(re.search(e, t) for e in exprs)]


def extraire(texte, partie):
    """Texte de la partie « ## <partie> » jusqu'au titre suivant ; titre suivi ou non d'une précision entre
    parenthèses (« ## Installation (exemple facultatif) »)."""
    m = re.search(rf"^## {re.escape(partie)}(?: \([^)\n]*\))?\s*$(.*?)(?=^## |\Z)", texte, re.M | re.S)
    return m.group(1).strip() if m else ""


def construire(message, texte_regles):
    """Texte à ajouter : seulement des parties du fichier de règles, jamais le message lui-même."""
    morceaux = []
    for p in parties_visees(message):
        contenu = extraire(texte_regles, p)
        if contenu:
            morceaux.append(f"Règles à appliquer, fichier à la demande, partie {p} (ajoutées automatiquement) :\n{contenu}")
    return "\n\n".join(morceaux)


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        donnees = json.load(sys.stdin.buffer)
        message = donnees.get("prompt", "") if isinstance(donnees, dict) else ""
        if not isinstance(message, str) or not parties_visees(message):
            return 0
        with open(FICHIER, encoding="utf-8") as f:
            sortie = construire(message, f.read())
        if sortie:
            print(sortie)
    except Exception:  # ne jamais bloquer le message ; erreur signalée sans son détail (qui pourrait citer le message)
        print("ajout_contexte : erreur, rien ajouté", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
