"""Restes mécaniques après une modification des règles (partie « cohérent » du contrôle de fin de travail).

Usage : python restes.py [--gardienne DIR]
        DIR = dossier de la gardienne (contient modele/), pas <RACINE> ; --racine : ancien nom, accepté ; par défaut, le parent du dossier du script.
Lecture seule. Une ligne par écart « FICHIER:LIGNE · type · détail », puis « Résultat : N reste(s) » ;
code de sortie 1 s'il y a un reste, 0 sinon. Tests : python test_restes.py

Contrôles :
 1. renvoi cassé : chemin de fichier cité entre accents graves (`…`) dans un fichier vivant, introuvable.
    Absolu (C:\\…, C:/…, ~/…) : tel quel. Relatif : par rapport à modele/, au dossier du fichier, puis à
    « gardienne/ ». Ignorés : commandes, options, expressions avec * ou <…>, adresses web,
    blocs de code, et les chemins absolus des blocs (déjà contrôlés par client/controle.py, point 9).
 2. identifiant retiré : G-nn, C-nn, B-XXX-nn cité dans un fichier vivant mais défini nulle part
    (définition = identifiant entre crochets en fin de ligne dans les SOURCES ci-dessous). L-nn non concerné.
 3. non enregistré : git status --porcelain du dépôt modele/ (fichiers ignorés exclus par git).
Ne refait pas client/controle.py (copies identiques aux sources, imports des blocs, sessions).
"""
import argparse
import fnmatch
import os
import re
import subprocess
import sys
from pathlib import Path

# --- Configuration -------------------------------------------------------------------------------------------
# Fichiers vivants : motifs relatifs à « gardienne/ ».
VIVANTS = [
    "modele/*.md",
    "modele/comportement-general/*.md",
    "modele/commun/*.md",
    "modele/blocs/*.md",
    "modele/clearprob/SKILL.md",
    "modele/clearprob/MODULE.md",
    "modele/clearprob/DEPLOIEMENT.md",
    "CLAUDE.md",
    "CLAUDE.local.md",
]
# Exclus (historique : anciens identifiants et chemins normaux). Motifs sur le chemin relatif ou le nom.
EXCLUS = [
    "modele/historique/*", "modele/resultats/*", "modele/tests-comportement/resultats/*",
    "suivi.md", "journal.md", "observations.md", "estimations.md", "ETAT.md",
    "couts-en-cours.md", "REGISTRE.md", "rapport*.md", "*-rapport*.md",
]
# Sources des définitions d'identifiants (relatives à modele/).
SOURCES = [
    "comportement-general/CLAUDE-global.md",
    "comportement-general/regles-a-la-demande.md",
    "commun/CLAUDE-commun.md",
    "blocs/*.md",
]
# Exceptions aux renvois cassés (expressions fnmatch, barres obliques « / ») : chemins cités qui désignent un
# fichier d'une autre section ou d'un autre projet, relatif à celui-ci, pas un fichier de ce dossier.
EXCEPTIONS_CHEMINS = [
    ".claude/*",      # dossier .claude de chaque section (clearprob-local.md, copies retirées modules/, skills/)
    "briefs/*",       # dossier de délégation propre à chaque projet (règles à la demande, partie Délégation)
    "rapports/*",     # idem
    "journal.log",    # journal de la tâche d'un bot, dans le dossier du bot
    "impasses.md",    # essais échoués de chaque section, créé à la première entrée (C-05, /clearprob)
    "Claude Code/",   # dossier parent de toutes les sections, cité comme lieu, pas comme fichier
    # Squelette : fichiers cités qui n'existent qu'après coup ou ailleurs, pas des renvois cassés.
    "*anciennes-regles-*.md",  # anciennes règles gardées actives (dossiers rules), environnement déjà utilisé seulement
    "releve.txt", "controle.txt",  # sorties des tâches planifiées, écrites à leur premier passage
    "*controle-mesurer.txt", "*verification-mesurer.md",  # contrôle quotidien de l'outil de mesure
    "*controle-ajout.txt", "*verification-ajout.md",  # contrôle quotidien du programme d'ajout automatique
    "~/.claude/projects/",  # historiques de sessions : dossier de Claude Code, créé à sa première session
    "resume.md",      # résumé d'un passage des tests de comportement (tests-comportement/resultats/)
    "MEMORY.md",      # index de la mémoire d'une section, dans le dossier de Claude Code
    "~/.claude.json",  # approbations des imports : fichier de Claude Code, créé à son premier usage
    "historique/",    # archives éventuelles, créées au premier archivage
    ".md", ".txt",    # extensions citées seules (« les fichiers `.md` »)
]
EXTENSIONS = (".md", ".py", ".txt", ".json", ".cmd", ".ps1", ".bat", ".yml", ".yaml", ".csv", ".log", ".html")
# -------------------------------------------------------------------------------------------------------------

ID = re.compile(r"(?<![\w-])(G-\d{2,}|C-\d{2,}|B-[A-Z]+-\d{2,})(?![\w-])")


def correspond(rel, motifs):
    nom = rel.rsplit("/", 1)[-1]
    return any(fnmatch.fnmatch(rel, m) or fnmatch.fnmatch(nom, m) for m in motifs)


def vivants(gd):
    out = []
    for m in VIVANTS:
        for p in sorted(gd.glob(m)):
            rel = p.relative_to(gd).as_posix()
            if p.is_file() and not correspond(rel, EXCLUS) and p not in out:
                out.append(p)
    return out


def lignes_hors_code(texte):
    code = False
    for n, ligne in enumerate(texte.splitlines(), 1):
        if ligne.strip().startswith("```"):
            code = not code
            continue
        if not code:
            yield n, ligne


def candidat(span):
    """Chemin à vérifier dans un texte entre accents graves, ou None."""
    s = span.strip().strip('"').strip("'")
    if s.startswith("@"):
        s = s[1:].replace("\\ ", " ")
    m = re.search(r'"([A-Za-z]:[\\/][^"]*)"', span)  # `& "C:\x\ia.cmd" arg`
    if m:
        s = m.group(1)
    if not s or "://" in s or any(c in s for c in "*<>{}|$=?"):
        return None
    absolu = bool(re.match(r"[A-Za-z]:[\\/]|~[\\/]", s))
    if not absolu:
        if s.startswith(("-", "/", "\\")) or (" " in s and "/" not in s and "\\" not in s):
            return None
        if not (s.lower().endswith(EXTENSIONS) or s.endswith(("/", "\\"))):
            return None
        if s.split(" ")[0] in ("python", "py", "git", "cd", "cat", "ls", "type"):
            return None  # commande (`python client/controle.py`)
    return s


def noms_presents(gd):
    """Noms de fichiers et dossiers présents sous « gardienne/ » (hors .git)."""
    noms = set()
    for d, dossiers, fichiers in os.walk(gd):
        dossiers[:] = [x for x in dossiers if x != ".git"]
        noms.update(dossiers)
        noms.update(fichiers)
    return noms


def exception(c):
    c = c.replace("\\", "/")
    return any(c == e or fnmatch.fnmatch(c, e) or c + "/" == e or c == e.rstrip("/*") + "/"
               for e in EXCEPTIONS_CHEMINS)


def existe(c, fichier, gd, noms):
    if re.match(r"~[\\/]", c):
        return Path(os.path.expanduser(c)).exists()
    p = Path(c)
    if p.is_absolute() or re.match(r"[A-Za-z]:", c):
        return p.exists()
    nu = c.rstrip("/\\")
    if not re.search(r"[\\/]", nu):
        # nom seul (`controle.py`, `suivi.md`) : désigne souvent le fichier d'un module ou d'un dossier voisin ;
        # reste seulement s'il n'existe plus nulle part dans « gardienne/ ».
        return nu in noms
    # ~/.claude en plus des trois bases : « dans `~/.claude`, `skills/clearprob/` ».
    bases = (gd / "modele", fichier.parent, gd, Path.home() / ".claude")
    return any((base / c).exists() for base in bases)


def definis(gd):
    """Identifiants entre crochets dans les sources. Le global en met plusieurs par ligne (un par phrase,
    « … [G-08] Devant moi … [G-58] ») : tout [X-nn] des sources compte, pas seulement celui de fin de ligne ;
    les sources citent les autres règles sans crochets (« (G-24) »)."""
    ids = set()
    for m in SOURCES:
        for p in (gd / "modele").glob(m):
            ids.update(ID.findall(" ".join(re.findall(r"\[([^\]\n]+)\]", p.read_text(encoding="utf-8")))))
    return ids


def git_non_enregistres(modele):
    try:
        r = subprocess.run(["git", "-C", str(modele), "status", "--porcelain", "-z", "-uall"],
                           capture_output=True, text=True, encoding="utf-8")
    except OSError:
        return None
    if r.returncode != 0:
        return None
    out, items = [], r.stdout.split("\0")
    i = 0
    while i < len(items):
        e = items[i]
        i += 1
        if len(e) < 4:
            continue
        etat, chemin = e[:2], e[3:]
        if "R" in etat or "C" in etat:
            i += 1  # ancien nom
        out.append((chemin, etat.strip()))
    return out


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser()
    p.add_argument("--gardienne", "--racine", dest="racine", type=Path, default=Path(__file__).resolve().parent.parent)
    gd = p.parse_args().racine.resolve()
    modele = gd / "modele"
    restes = []

    ids, noms = definis(gd), noms_presents(gd)
    for f in vivants(gd):
        rel = f.relative_to(gd).as_posix()
        bloc = rel.startswith("modele/blocs/")
        for n, ligne in lignes_hors_code(f.read_text(encoding="utf-8")):
            for span in re.findall(r"`([^`\n]+)`", ligne):
                c = candidat(span)
                if not c or exception(c):
                    continue
                if bloc and re.match(r"[A-Za-z]:[\\/]", c):
                    continue  # déjà contrôlé par client/controle.py (point 9)
                if not existe(c, f, gd, noms):
                    restes.append(f"{rel}:{n} · renvoi cassé · {c}")
            for i in sorted(set(ID.findall(ligne))):
                if i not in ids:
                    restes.append(f"{rel}:{n} · identifiant retiré · {i}")

    git = git_non_enregistres(modele)
    if git is None:
        print("(git indisponible ou modele/ hors dépôt : contrôle « non enregistré » non fait)")
    else:
        noms = {"M": "modifié", "A": "ajouté", "D": "supprimé", "R": "renommé", "??": "non suivi"}
        for chemin, etat in git:
            restes.append(f"modele/{chemin} · non enregistré · {noms.get(etat, noms.get(etat[:1], etat))}")

    for r in restes:
        print(r)
    print(f"Résultat : {len(restes)} reste(s)")
    return 1 if restes else 0


if __name__ == "__main__":
    sys.exit(main())
