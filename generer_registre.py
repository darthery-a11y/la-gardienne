"""Génère modele/REGISTRE.md à partir de l'état réel des sections.

Usage : python generer_registre.py [--sortie FICHIER] [--racine DIR] [--claude-json FICHIER]
Lit : les dossiers de section sous la racine (défaut : dossier parent de celui de la gardienne), leurs imports @ de blocs
(CLAUDE.local.md), les en-têtes « Clients : » de modele/blocs/, les drapeaux d'approbation de ~/.claude.json,
les versions de modele/*/MODULE.md et les ids de modele/client/sessions.txt.
Écrit seulement le fichier de sortie. L'historique est dans git.
"""
import argparse
import json
import pathlib
import re
import sys
from datetime import datetime

MODELE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(MODELE / "client"))
from controle import imports, clients, cle, externe  # noqa: E402


def version(module):
    t = (MODELE / module / "MODULE.md")
    if not t.exists():
        return "?"
    m = re.search(r"^- Version : (v[\d.]+)", t.read_text(encoding="utf-8"), re.M)
    return m.group(1) if m else "?"


def sessions():
    f = MODELE / "client" / "sessions.txt"
    out = {}
    if f.exists():
        for ligne in f.read_text(encoding="utf-8").splitlines():
            if ligne.startswith("#") or "·" not in ligne:
                continue
            parties = [p.strip() for p in ligne.split("·")]
            out[parties[0]] = " · ".join(parties[1:])
    return out


def generer(racine, projets):
    blocs = {b.name: clients(b.read_text(encoding="utf-8")) for b in sorted((MODELE / "blocs").glob("*.md"))}
    ids = sessions()
    lignes = [
        "# Registre des sections (généré par `modele/generer_registre.py` — ne pas modifier à la main)",
        f"Généré le {datetime.now().strftime('%d/%m/%Y %H:%M')}. Historique : `git log` dans `modele/`. Ids de session : `modele/client/sessions.txt`.",
        "",
        "## Modules",
        f"- comportement-general {version('comportement-general')} (global `~/.claude/CLAUDE.md`, toutes les sessions)",
        f"- commun (`{racine / 'CLAUDE.md'}`, toutes les sessions sous ce dossier)",
        f"- clearprob {version('clearprob')} (skill utilisateur `~/.claude/skills/clearprob/`)",
    ]
    for b, cl in blocs.items():
        lignes.append(f"- bloc `{b}` · Clients : {', '.join(sorted(cl)) or 'aucun'}")
    lignes += ["", "## Sections", "Format : section · id de la session à joindre · nom de cette session · état · blocs importés · approbation des imports externes (section ; bots)."]
    for d in sorted(p for p in racine.iterdir() if p.is_dir() and not p.name.startswith(".")):
        if (d / "CLAUDE.local.md").exists():
            etat = "en place"
        else:
            etat = "sans dispositif"
        importes = sorted({pathlib.Path(c).name for _, c, _ in imports((d / "CLAUDE.local.md").read_text(encoding="utf-8"))
                           if "/blocs/" in c.replace("\\", "/")}) if (d / "CLAUDE.local.md").exists() else []
        manquants = sorted(b for b, cl in blocs.items() if d.name in cl and b not in importes)
        base = cle(d)
        a_ext = (d / "CLAUDE.local.md").exists() and any(
            externe(pathlib.Path(c) if pathlib.Path(c).is_absolute() else d / c, d)
            for _, c, _ in imports((d / "CLAUDE.local.md").read_text(encoding="utf-8")))
        appro = ("oui" if projets.get(base, {}).get("hasClaudeMdExternalIncludesApproved") else "non") if a_ext else "sans objet"
        bots = [f"{k[len(base) + 1:]} {'oui' if v.get('hasClaudeMdExternalIncludesApproved') else 'non'}"
                for k, v in sorted(projets.items()) if k.startswith(base + "/") and pathlib.Path(k).is_dir()]
        blocs_txt = ", ".join(importes) or "aucun"
        if manquants and etat == "en place":
            blocs_txt += f" (MANQUANT : {', '.join(manquants)})"
        lignes.append(f"- {d.name} · {ids.get(d.name, 'id inconnu')} · {etat} · {blocs_txt} · {appro}"
                      + (f" ; bots : {', '.join(bots)}" if bots else ""))
    return "\n".join(lignes) + "\n"


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser()
    p.add_argument("--sortie", default=str(MODELE / "REGISTRE.md"))
    p.add_argument("--racine", default=str(MODELE.parent.parent))
    p.add_argument("--claude-json", default=str(pathlib.Path.home() / ".claude.json"))
    a = p.parse_args()
    cj = pathlib.Path(a.claude_json)
    projets = json.loads(cj.read_text(encoding="utf-8")).get("projects", {}) if cj.exists() else {}
    texte = generer(pathlib.Path(a.racine), projets)
    pathlib.Path(a.sortie).write_text(texte, encoding="utf-8")
    print(f"Écrit : {a.sortie} ({len(texte.splitlines())} lignes)")


if __name__ == "__main__":
    main()
