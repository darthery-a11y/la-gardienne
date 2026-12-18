"""Contrôle de conformité d'une section.

Usage : python controle.py "<dossier de la section>" [--modele DIR] [--claude-json FICHIER] [--home DIR]
        python controle.py --toutes            (toutes les sections du dossier racine, parent de celui de la gardienne)
Lecture seule. Affiche OK / ÉCART / INFO par point ; code de sortie 1 s'il y a un écart.
Tests : python test_controle.py

Points contrôlés :
 1. global, règles lues à la demande, skill clearprob et fichier commun identiques à leur source dans modele/ ;
    lecture de ~/.claude/regles-a-la-demande.md autorisée dans ~/.claude/settings.json (lu, jamais modifié) ;
 2. CLAUDE.local.md présent ;
 3. imports @ de la section et de chacun de ses bots (sous-dossier doté d'un CLAUDE.md ou CLAUDE.local.md) :
    syntaxe (espaces échappés), cible existante dans modele/blocs/, section (ou « section/bot ») autorisée par
    la ligne « Clients : » du bloc (sinon « import interdit ») ;
 4. bloc dont la ligne Clients nomme la section mais non importé (« bloc manquant ») ;
 5. approbation des imports externes (hasClaudeMdExternalIncludesApproved dans ~/.claude.json) pour la
    section et pour chaque bot (sous-dossier connu de ~/.claude.json) dès qu'un import externe s'applique ;
 6. caractères sensibles (＠ ～ “ ”) dans CLAUDE.md et CLAUDE.local.md.
 7. avec --toutes : chaque session de client/sessions.txt a sa fiche dans l'application, n'est pas archivée
    et travaille dans le dossier de sa section ou un sous-dossier (--sessions-dir pour les tests).
    Fiches lues : %LOCALAPPDATA%/Claude-Data/*/claude-code-sessions/*/*/local_<id>.json (format interne de
    l'application, susceptible de changer : fiche introuvable partout → INFO, pas d'écart).
 8. une fois par lancement : chaque chemin absolu (C:\\...) cité entre accents graves dans un bloc existe
    (outils partagés, PROTOCOLE.md).
 9. avec --toutes : aucune session active (non archivée, toutes sections) ne partage son dossier de travail
    avec une autre ; mêmes fiches que le point 7.
10. avec --toutes : contrôle du programme d'ajout automatique de règles (modele/verifier_ajout.py : enregistré,
    code, essai surveillé, tests, réglages), seulement si un réglage hooks de ~/.claude cite ajout_contexte.py
    (installer.py, étape « ajout ») ; sinon INFO (facultatif) ; échec ou contrôleur absent → écart.
"""
import os
import argparse
import fnmatch
import json
import pathlib
import re
import subprocess
import sys

SENSIBLES = {"＠": "U+FF20", "～": "U+FF5E", "“": "U+201C", "”": "U+201D"}
# Bots volontairement non approuvés (aucun import externe utile), notés « section/bot » ;
# exemple : {"gardienne/suivi-modules"}.
NON_APPROUVES = set()
ecarts = 0


def dire(statut, texte):
    global ecarts
    if statut == "ÉCART":
        ecarts += 1
    print(f"{statut:5} {texte}")


def lire(p):
    return p.read_text(encoding="utf-8") if p.exists() else None


def cle(p):
    """Clé de projet de ~/.claude.json : chemin absolu à barres obliques."""
    return str(p.resolve()).replace("\\", "/")


def imports(texte):
    """Lignes d'import @ (hors blocs de code) → liste de (ligne brute, chemin sans échappement, syntaxe_ok)."""
    out, code = [], False
    for ligne in (texte or "").splitlines():
        s = ligne.strip()
        if s.startswith("```"):
            code = not code
            continue
        if code or not s.startswith("@"):
            continue
        brut = s[1:]
        syntaxe_ok = re.search(r"(?<!\\) ", brut) is None
        out.append((s, brut.replace("\\ ", " "), syntaxe_ok))
    return out


def clients(texte):
    for ligne in (texte or "").splitlines():
        if ligne.startswith("Clients :"):
            noms = [re.sub(r"\s*\(.*?\)", "", n).strip() for n in ligne[len("Clients :"):].split(",")]
            return {n for n in noms if n}
    return set()


def chemins_cites(texte):
    """Chemins absolus Windows cités entre accents graves (guillemets compris : `& "C:\\x\\ia.cmd"`)."""
    out = []
    for span in re.findall(r"`([^`\n]*)`", texte or ""):
        for c in re.findall(r"[A-Za-z]:[\\/][^`\"\n]*", span):
            c = c.strip()
            if c and c not in out:
                out.append(c)
    return out


def controler_chemins(modele):
    print("== blocs : chemins cités")
    for b in sorted((modele / "blocs").glob("*.md")):
        for c in chemins_cites(lire(b)):
            if pathlib.Path(c).exists():
                dire("OK", f"{b.name} : chemin présent {c}")
            else:
                dire("ÉCART", f"{b.name} : chemin cité absent {c} → demande de correction à l'atelier de l'outil")


def externe(cible, dossier):
    try:
        cible.resolve().relative_to(dossier.resolve())
        return False
    except ValueError:
        return True


def identique(source, copie, nom):
    s, c = lire(source), lire(copie)
    if s is None:
        dire("ÉCART", f"{nom} : source absente ({source})")
    elif c is None:
        dire("ÉCART", f"{nom} : copie absente ({copie})")
    elif s != c:
        dire("ÉCART", f"{nom} : copie différente de la source")
    else:
        dire("OK", f"{nom} identique à la source")


LECTURE = "~/.claude/regles-a-la-demande.md"


def lecture_autorisee(home):
    """La lecture du fichier à la demande est-elle autorisée dans ~/.claude/settings.json (permissions.allow) ?"""
    try:
        regles = json.loads((home / ".claude" / "settings.json").read_text(encoding="utf-8")).get("permissions", {}).get("allow", [])
    except (OSError, ValueError, AttributeError):
        return False
    for r in regles:
        if r == "Read":
            return True
        m = re.fullmatch(r"Read\((.+)\)", r if isinstance(r, str) else "")
        if m and fnmatch.fnmatch(LECTURE, m.group(1).replace("\\", "/")):
            return True
    return False


def controler_imports(dossier, section, modele, blocs, prefixe=""):
    """Imports @ de CLAUDE.local.md et CLAUDE.md d'un dossier (section ou bot) → (blocs importés, import externe ?).

    Un bot est autorisé si la ligne Clients du bloc nomme sa section ou « section/bot »."""
    nom = section.name
    admis = {nom} if dossier == section else {nom, f"{nom}/{dossier.name}"}
    importes, a_externe = set(), False
    for fichier in ("CLAUDE.local.md", "CLAUDE.md"):
        for brut, chemin, ok in imports(lire(dossier / fichier)):
            cible = pathlib.Path(chemin) if pathlib.Path(chemin).is_absolute() else dossier / chemin
            if not ok:
                dire("ÉCART", f"{prefixe}{fichier} : espace non échappé dans {brut}")
                continue
            # Claude Code ne charge pas un import écrit avec « \ » comme séparateur (constaté à l'essai)
            if re.search(r"\\(?! )", brut[1:]):
                dire("ÉCART", f"{prefixe}{fichier} : barre oblique inverse dans {brut} (non chargé ; écrire avec /)")
                continue
            if not cible.exists():
                dire("ÉCART", f"{prefixe}{fichier} : cible absente {brut}")
                continue
            if externe(cible, dossier):
                a_externe = True
            if cible.resolve().parent == (modele / "blocs").resolve():
                importes.add(cible.name)
                if admis & blocs.get(cible.name, set()):
                    dire("OK", f"{prefixe}import autorisé : {cible.name}")
                else:
                    dire("ÉCART", f"{prefixe}import interdit : {cible.name} (Clients : {', '.join(sorted(blocs.get(cible.name, set()))) or 'aucun'})")
            else:
                dire("INFO", f"{prefixe}{fichier} : import hors blocs {brut}")
    return importes, a_externe


def controler(section, modele, projets, home):
    nom = section.name
    print(f"== {nom} ({section})")
    if not section.is_dir():
        dire("ÉCART", "dossier absent")
        return
    identique(modele / "comportement-general" / "CLAUDE-global.md", home / ".claude" / "CLAUDE.md", "global")
    identique(modele / "comportement-general" / "regles-a-la-demande.md", home / ".claude" / "regles-a-la-demande.md",
              "règles lues à la demande")
    if lecture_autorisee(home):
        dire("OK", "lecture des règles à la demande autorisée (~/.claude/settings.json)")
    else:
        dire("ÉCART", f"lecture non autorisée : Read({LECTURE}) absent de ~/.claude/settings.json → les renvois "
                      "« À la demande » du global sont refusés hors de ~/.claude (à soumettre à l'utilisateur)")
    identique(modele / "clearprob" / "SKILL.md", home / ".claude" / "skills" / "clearprob" / "SKILL.md", "skill clearprob")
    identique(modele / "commun" / "CLAUDE-commun.md", section.parent / "CLAUDE.md", "fichier commun")

    local = section / "CLAUDE.local.md"
    t_local, t_md = lire(local), lire(section / "CLAUDE.md")
    if t_local is None:
        dire("ÉCART", "CLAUDE.local.md absent")
    else:
        dire("OK", f"CLAUDE.local.md présent ({len(t_local.splitlines())} lignes)")

    blocs = {b.name: clients(lire(b)) for b in sorted((modele / "blocs").glob("*.md"))}
    importes, a_externe = controler_imports(section, section, modele, blocs)
    for bot in sorted(d for d in section.iterdir() if d.is_dir() and not d.name.startswith(".")
                      and ((d / "CLAUDE.md").exists() or (d / "CLAUDE.local.md").exists())):
        _, ext_bot = controler_imports(bot, section, modele, blocs, prefixe=f"bot {bot.name} : ")
        a_externe = a_externe or ext_bot
    for b, cl in blocs.items():
        if nom in cl and b not in importes:
            dire("ÉCART", f"bloc manquant : {b} (la section figure dans ses Clients)")

    if a_externe:
        base = cle(section)
        bots = {cle(d) for d in section.iterdir() if d.is_dir()
                and ((d / "CLAUDE.md").exists() or (d / "CLAUDE.local.md").exists())}
        bots |= {k for k in projets if k.startswith(base + "/")}
        bots = {k for k in bots if not any(k.endswith("/" + e) for e in NON_APPROUVES)}
        dossiers = [base] + sorted(bots)
        for k in dossiers:
            approuve = projets.get(k, {}).get("hasClaudeMdExternalIncludesApproved")
            if approuve is True:
                dire("OK", f"imports externes approuvés : {k}")
            else:
                dire("ÉCART", f"imports externes non approuvés ({approuve}) : {k} → CLI dans ce dossier (PROTOCOLE, « Sections et blocs »)")
    else:
        dire("INFO", "aucun import externe : approbation sans objet")

    for fichier, texte in (("CLAUDE.md", t_md), ("CLAUDE.local.md", t_local)):
        for c, code in SENSIBLES.items():
            if texte and c in texte:
                dire("ÉCART", f"{fichier} : caractère sensible {code}")


def fiches_sessions(dossier):
    """id de session → chemin de sa fiche, à l'emplacement documenté seulement (*/claude-code-sessions/*/*/).
    Les fiches des sous-dossiers (ex. waiting-input/, sans cwd) sont ignorées : elles faisaient signaler à tort
    une session hors de son dossier."""
    return {f.stem: f for f in pathlib.Path(dossier).glob("*/claude-code-sessions/*/*/local_*.json")}


def controler_sessions(racine, sessions_txt, dossier):
    print("== Sessions à joindre (client/sessions.txt)")
    texte = lire(sessions_txt)
    if texte is None:
        dire("ÉCART", f"fichier absent : {sessions_txt}")
        return
    fiches = fiches_sessions(dossier) if dossier and pathlib.Path(dossier).is_dir() else {}
    if not fiches:
        dire("INFO", f"aucune fiche de session trouvée ({dossier}) : contrôle sans objet")
        return
    for ligne in texte.splitlines():
        champs = [c.strip() for c in ligne.split("·")]
        if ligne.startswith("#") or len(champs) < 2 or not champs[1].startswith("local_"):
            continue
        section, sid = champs[0], champs[1]
        f = fiches.get(sid)
        if f is None:
            dire("ÉCART", f"{section} : session {sid} introuvable (supprimée ?) → mettre à jour sessions.txt")
            continue
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            dire("ÉCART", f"{section} : fiche illisible {f}")
            continue
        if d.get("isArchived"):
            dire("ÉCART", f"{section} : session {sid} archivée → mettre à jour sessions.txt")
            continue
        cwd = pathlib.Path(d.get("cwd") or "")
        attendu = racine / section
        try:
            cwd.resolve().relative_to(attendu.resolve())
            dire("OK", f"{section} : session active dans son dossier")
        except ValueError:
            dire("ÉCART", f"{section} : session hors de son dossier ({cwd}) → s'installer dans {attendu}")


def controler_dossiers_partages(dossier):
    """Point 9 : deux sessions actives (non archivées) ne travaillent jamais dans le même dossier : après un
    /clear, elles confondraient leurs rôles (un dossier, un rôle)."""
    print("== Un dossier par session (toutes les sessions actives)")
    fiches = fiches_sessions(dossier) if dossier and pathlib.Path(dossier).is_dir() else {}
    if not fiches:
        dire("INFO", f"aucune fiche de session trouvée ({dossier}) : contrôle sans objet")
        return
    par_dossier = {}
    for sid, f in sorted(fiches.items()):
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            dire("ÉCART", f"fiche illisible {f}")
            continue
        # session ouverte par une tâche planifiée (scheduledTaskId) : passage de quelques secondes, ignoré
        if d.get("isArchived") or not d.get("cwd") or d.get("scheduledTaskId"):
            continue
        k = os.path.normcase(os.path.normpath(d["cwd"]))
        par_dossier.setdefault(k, []).append((d["cwd"], d.get("title") or "(sans titre)", sid))
    partages = {k: v for k, v in par_dossier.items() if len(v) > 1}
    for k, v in sorted(partages.items()):
        noms = " ; ".join(f"« {t} » ({sid})" for _, t, sid in v)
        dire("ÉCART", f"dossier partagé {v[0][0]} : {noms} → un sous-dossier par rôle, demande à la session principale")
    if not partages:
        dire("OK", f"{len(par_dossier)} session(s) active(s), chacune dans son propre dossier")


def ajout_branche(home):
    """Vrai si un réglage de Claude Code (clé hooks de ~/.claude/settings.json ou settings.local.json) cite
    ajout_contexte.py, c'est-à-dire si le programme d'ajout automatique reçoit les messages."""
    for nom in ("settings.json", "settings.local.json"):
        f = pathlib.Path(home) / ".claude" / nom
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(d, dict) and "ajout_contexte.py" in json.dumps(d.get("hooks"), ensure_ascii=False):
            return True
    return False


def controler_ajout(modele, home):
    """Point 10 : le programme d'ajout automatique de règles reçoit chaque message ; son contrôleur doit réussir
    (même surveillance que l'outil de mesure). Facultatif : contrôlé seulement si un réglage le branche ; sinon
    (refusé à l'installation, arrêté, autres réglages de ce type sur le poste) information, pas d'écart."""
    print("== Programme d'ajout automatique de règles (verifier_ajout.py)")
    script = pathlib.Path(modele) / "verifier_ajout.py"
    if not ajout_branche(home):
        dire("INFO", "programme d'ajout automatique non installé (facultatif ; installer.py --seulement ajout)")
        return
    if not script.is_file():
        dire("ÉCART", f"réglage présent mais contrôleur absent : {script}")
        return
    # même dossier personnel que ce contrôle (--home) : le contrôleur lit ~/.claude/settings.json
    env = dict(os.environ, USERPROFILE=str(home), HOME=str(home))
    r = subprocess.run([sys.executable, "-B", str(script)], capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=300, env=env)
    if r.returncode == 0:
        dire("OK", "programme d'ajout automatique : contrôle bon")
    else:
        lignes = [x for x in r.stdout.splitlines() if x.startswith("- ")] or [r.stderr.strip()[-300:] or "?"]
        dire("ÉCART", "programme d'ajout automatique : contrôle en échec → retirer la clé hooks de "
                      "~/.claude/settings.json et voir la gardienne : " + " ; ".join(x.lstrip("- ") for x in lignes))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser()
    p.add_argument("section", nargs="?")
    p.add_argument("--toutes", action="store_true")
    p.add_argument("--modele", default=str(pathlib.Path(__file__).resolve().parent.parent))
    p.add_argument("--claude-json", default=str(pathlib.Path.home() / ".claude.json"))
    p.add_argument("--home", default=str(pathlib.Path.home()))
    p.add_argument("--sessions-dir", default=os.path.join(os.environ.get("LOCALAPPDATA", ""), "Claude-Data"))
    a = p.parse_args()
    modele, home = pathlib.Path(a.modele), pathlib.Path(a.home)
    cj = pathlib.Path(a.claude_json)
    projets = json.loads(cj.read_text(encoding="utf-8")).get("projects", {}) if cj.exists() else {}
    if a.toutes:
        racine = modele.parent.parent
        sections = [d for d in sorted(racine.iterdir()) if d.is_dir() and (d / "CLAUDE.local.md").exists()]
    elif a.section:
        sections = [pathlib.Path(a.section)]
    else:
        p.error("dossier de section ou --toutes")
    for s in sections:
        controler(s, modele, projets, home)
    controler_chemins(modele)
    if a.toutes:
        controler_sessions(modele.parent.parent, modele / "client" / "sessions.txt", a.sessions_dir)
        controler_dossiers_partages(a.sessions_dir)
        controler_ajout(modele, home)
    print(f"Résultat : {ecarts} écart(s)")
    sys.exit(1 if ecarts else 0)


if __name__ == "__main__":
    main()
