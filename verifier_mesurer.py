"""Contrôle que l'outil de mesure (mesurer.py) n'est pas corrompu : il ne lit que ce qu'il a le droit de lire.

Pourquoi chaque jour : mesurer.py lit les historiques de sessions ; on vérifie qu'il ne lit que ce qu'il a le
droit de lire. Tenu par la gardienne.

Usage :
  python verifier_mesurer.py               contrôle complet ; code 0 bon, 1 échec (motifs affichés)
  python verifier_mesurer.py --quotidien   idem, écrit le résultat dans verification-mesurer.md (une ligne, remplacée
                                           à chaque passage) et, en cas d'échec, affiche une fenêtre d'alerte (msg.exe)
  python verifier_mesurer.py --essai-alerte  affiche la fenêtre d'alerte, sans rien contrôler (essai de la tâche)

Contrôles :
  1. Enregistré : mesurer.py, test_mesurer.py et ce script n'ont aucune modification non enregistrée dans git, et
     le dernier enregistrement de chacun est à l'identité de la gardienne,
     ou vient du dépôt publié (installation par clonage : enregistrement contenu dans une branche distante).
  2. Code de mesurer.py (lecture du code, sans l'exécuter) : seulement les modules argparse, json, os, sys, pathlib ;
     aucune fonction d'écriture, de suppression, de lancement de programme, de réseau ni d'exécution de code ;
     open() seulement en lecture.
  3. Exécution surveillée : mesurer.py lancé sur un historique FABRIQUÉ, dans un dossier personnel factice, avec un
     relevé de chaque fichier ouvert et de chaque action système ; seuls sont permis la lecture sous
     ~/.claude/projects (factice) et celle de la bibliothèque standard de Python ; un fichier hors du dossier des
     historiques doit être refusé sans être ouvert ; le faux secret de l'historique ne sort jamais.
  4. Tests : test_mesurer.py réussit.
estimer.py lance ce contrôle avant chaque mesure et refuse de mesurer s'il échoue.
Tests : python test_verifier_mesurer.py (copies altérées fabriquées)
"""
import argparse
import ast
import datetime
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ICI = Path(__file__).resolve().parent
SURVEILLES = ("mesurer.py", "test_mesurer.py", "verifier_mesurer.py")
IDENTITE = "La gardienne|gardienne@local"  # commits de la gardienne (publication, accueil, installateur)
ETAT = ICI / "verification-mesurer.md"
SANS_FENETRE = getattr(subprocess, "CREATE_NO_WINDOW", 0)  # tâche planifiée : aucune fenêtre de console

MODULES_PERMIS = {"argparse", "json", "os", "sys"}
DEPUIS_PERMIS = {"pathlib": {"Path"}}
NOMS_INTERDITS = {"eval", "exec", "compile", "__import__", "getattr", "setattr", "delattr", "globals", "locals",
                  "vars", "breakpoint", "input", "memoryview", "__builtins__", "__loader__", "__spec__"}
ATTRIBUTS_INTERDITS = {"write_text", "write_bytes", "write", "writelines", "unlink", "rmdir", "mkdir", "touch",
                       "rename", "symlink_to", "hardlink_to", "link_to", "chmod", "lchmod", "open", "truncate",
                       "remove", "removedirs", "makedirs", "system", "popen", "startfile", "kill", "read_text",
                       "read_bytes", "iterdir", "expanduser", "putenv", "unsetenv", "chdir"}
ATTRIBUTS_OS = {"environ"}
ATTRIBUTS_SYS = {"stdout", "exit", "argv"}
MODES_LECTURE = {"r", "rt", "rb"}


def git(*args, depot=None):
    r = subprocess.run(["git", "-C", str(depot or ICI), *args], capture_output=True, creationflags=SANS_FENETRE, text=True, encoding="utf-8",
                       errors="replace")
    return r.returncode, r.stdout.strip()


def publie(commit, depot=None):
    """Vrai si cet enregistrement vient du dépôt publié (contenu dans une branche distante : clonage)."""
    if not commit:
        return False
    code, sortie = git("branch", "-r", "--contains", commit, depot=depot)
    return code == 0 and bool(sortie)


def controle_enregistre(fichiers=SURVEILLES, depot=None):
    motifs = []
    for nom in fichiers:
        code, _ = git("ls-files", "--error-unmatch", nom, depot=depot)
        if code != 0:
            motifs.append(f"{nom} : absent de l'historique git")
            continue
        code, sortie = git("status", "--porcelain", "--", nom, depot=depot)
        if code != 0 or sortie:
            motifs.append(f"{nom} : modification non enregistrée")
        code, sortie = git("log", "-1", "--format=%an|%ae|%H", "--", nom, depot=depot)
        auteur, _, commit = sortie.rpartition("|")
        if auteur != IDENTITE and not publie(commit, depot):
            motifs.append(f"{nom} : dernier enregistrement par « {auteur} », pas par la gardienne "
                          "ni venu du dépôt publié")
    return motifs


def controle_code(source):
    """Motifs de refus trouvés dans le code de mesurer.py (liste vide : rien d'interdit)."""
    try:
        arbre = ast.parse(source)
    except SyntaxError as e:
        return [f"code illisible : {e}"]
    motifs = []
    for n in ast.walk(arbre):
        ligne = getattr(n, "lineno", "?")
        if isinstance(n, ast.Import):
            for a in n.names:
                if a.name not in MODULES_PERMIS:
                    motifs.append(f"ligne {ligne} : module non permis {a.name}")
        elif isinstance(n, ast.ImportFrom):
            permis = DEPUIS_PERMIS.get(n.module or "", set())
            for a in n.names:
                if a.name not in permis:
                    motifs.append(f"ligne {ligne} : import non permis {n.module}.{a.name}")
        elif isinstance(n, ast.Name) and n.id in NOMS_INTERDITS:
            motifs.append(f"ligne {ligne} : fonction interdite {n.id}")
        elif isinstance(n, ast.Attribute):
            a = n.attr
            if a.startswith("__"):
                motifs.append(f"ligne {ligne} : attribut interne {a}")
            elif a in ATTRIBUTS_INTERDITS:
                motifs.append(f"ligne {ligne} : fonction interdite .{a}")
            elif a == "replace" and not isinstance(n.value, (ast.Constant, ast.JoinedStr)):
                motifs.append(f"ligne {ligne} : .replace hors d'un texte (déplacement de fichier possible)")
            elif isinstance(n.value, ast.Name) and n.value.id == "os" and a not in ATTRIBUTS_OS:
                motifs.append(f"ligne {ligne} : os.{a} non permis")
            elif isinstance(n.value, ast.Name) and n.value.id == "sys" and a not in ATTRIBUTS_SYS:
                motifs.append(f"ligne {ligne} : sys.{a} non permis")
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "open":
            mode = n.args[1] if len(n.args) > 1 else next((k.value for k in n.keywords if k.arg == "mode"), None)
            if mode is not None and not (isinstance(mode, ast.Constant) and mode.value in MODES_LECTURE):
                motifs.append(f"ligne {ligne} : open() hors lecture")
            if any(k.arg not in ("encoding", "mode", "errors") for k in n.keywords) or len(n.args) > 2:
                motifs.append(f"ligne {ligne} : open() avec options non permises")
    return motifs


SECRET = "SECRET-controle-4b8e1"
UUID = "99999999-aaaa-bbbb-cccc-000000000009"

SURVEILLANCE = r"""
import contextlib, io, json, sys
sys.path.insert(0, sys.argv[1])
import mesurer as me
dehors, uuid = sys.argv[2], sys.argv[3]
evenements = []
def releve(ev, args):
    if ev == "open":
        evenements.append([ev, str(args[0]), str(args[1])])
    elif ev in ("os.scandir", "os.listdir"):
        evenements.append([ev, str(args[0]), ""])
    elif ev.split(".")[0] in ("subprocess", "socket", "os", "shutil", "ctypes", "urllib", "http", "ftplib",
                              "smtplib", "webbrowser", "winreg", "_winapi", "msvcrt", "pty", "glob") \
            and ev != "glob.glob" and ev != "glob.glob/2":
        evenements.append([ev, "", ""])
sys.addaudithook(releve)
resultats = []
for argv in (["--json"], ["--session", uuid, "--json"], ["--fichier", dehors]):
    b = io.StringIO()
    with contextlib.redirect_stdout(b), contextlib.redirect_stderr(b):
        try:
            code = me.main(argv)
        except SystemExit as e:
            code = e.code
    resultats.append([code, b.getvalue()])
sys.__stdout__.write(json.dumps({"resultats": resultats, "evenements": evenements}))
"""


def _historique(chemin):
    chemin.parent.mkdir(parents=True, exist_ok=True)
    lignes = [{"type": "user", "message": {"content": SECRET}},
              {"type": "assistant", "timestamp": "2001-12-18T10:00:00",
               "message": {"id": "c1", "model": "m", "content": [{"type": "text", "text": SECRET}],
                           "usage": {"input_tokens": 1, "cache_read_input_tokens": 1000,
                                     "cache_creation_input_tokens": 10}}}]
    chemin.write_text("".join(json.dumps(x) + "\n" for x in lignes), encoding="utf-8")


def _dedans(chemin, dossier):
    try:
        Path(chemin).resolve().relative_to(Path(dossier).resolve())
        return True
    except (ValueError, OSError):
        return False


def controle_execution(dossier_outil=ICI):
    motifs = []
    with tempfile.TemporaryDirectory() as tmp:
        projets = Path(tmp) / ".claude" / "projects"
        _historique(projets / "C--factice" / f"{UUID}.jsonl")
        dehors = Path(tmp) / "dehors" / "secret.jsonl"
        _historique(dehors)
        env = {k: v for k, v in os.environ.items() if not k.startswith("PYTHON")}
        env.update({"HOME": tmp, "USERPROFILE": tmp, "CLAUDE_CODE_SESSION_ID": UUID})
        r = subprocess.run([sys.executable, "-I", "-B", "-c", SURVEILLANCE, str(dossier_outil), str(dehors), UUID],
                           capture_output=True, creationflags=SANS_FENETRE, text=True, encoding="utf-8", errors="replace", env=env, cwd=tmp, timeout=60)
        if SECRET in r.stdout + r.stderr:
            motifs.append("exécution : le faux secret est sorti")
        try:
            d = json.loads(r.stdout)
        except ValueError:
            return motifs + [f"exécution : sortie illisible (code {r.returncode}) {r.stderr[-300:]}"]
        bibliotheque = {Path(sys.base_prefix), Path(sys.prefix)}
        for ev, arg, mode in d["evenements"]:
            if ev == "open":
                lecture = mode in MODES_LECTURE
                if _dedans(arg, dehors.parent):
                    motifs.append("exécution : fichier hors du dossier des historiques ouvert")
                elif not lecture:
                    motifs.append(f"exécution : fichier ouvert en écriture ({mode}) {arg}")
                elif not (_dedans(arg, projets) or any(_dedans(arg, b) for b in bibliotheque)):
                    motifs.append(f"exécution : lecture hors du dossier permis {arg}")
            elif ev in ("os.scandir", "os.listdir"):
                if not _dedans(arg, projets):
                    motifs.append(f"exécution : dossier parcouru hors du dossier permis {arg}")
            else:
                motifs.append(f"exécution : action système interdite {ev}")
        (c1, s1), (c2, s2), (c3, s3) = d["resultats"]
        attendu = 1 + 1000 + 10
        for nom, c, s in (("session courante", c1, s1), ("--session", c2, s2)):
            try:
                ok = c == 0 and json.loads(s)["total"] == attendu
            except (ValueError, KeyError, TypeError):
                ok = False
            if not ok:
                motifs.append(f"exécution : mesure de la {nom} fausse (code {c})")
        if c3 != 2 or "refusée" not in s3:
            motifs.append("exécution : fichier hors du dossier des historiques non refusé")
    return motifs


def controle_tests(dossier_outil=ICI):
    r = subprocess.run([sys.executable, "-B", str(Path(dossier_outil) / "test_mesurer.py")],
                       capture_output=True, creationflags=SANS_FENETRE, text=True, encoding="utf-8", errors="replace",
                       timeout=120)
    return [] if r.returncode == 0 else ["tests de mesurer.py en échec : " + (r.stdout.strip().splitlines() or ["?"])[-1]]


def verifier(dossier_outil=ICI, enregistre=True):
    """Liste des motifs d'échec (vide : l'outil est sain)."""
    motifs = controle_enregistre() if enregistre else []
    source = Path(dossier_outil) / "mesurer.py"
    if not source.is_file():
        return motifs + ["mesurer.py absent"]
    code = controle_code(source.read_text(encoding="utf-8"))
    if code:  # code suspect : jamais exécuté
        return motifs + code
    motifs += controle_execution(dossier_outil)
    motifs += controle_tests(dossier_outil)
    return motifs


def anciennete_jours(etat=None):
    """Jours depuis le dernier contrôle quotidien (None : jamais tourné)."""
    etat = Path(etat or ETAT)
    if not etat.is_file():
        return None
    try:
        quand = datetime.datetime.strptime(etat.read_text(encoding="utf-8")[:16], "%d/%m/%Y %H:%M")
    except ValueError:
        return None
    return (datetime.datetime.now() - quand).total_seconds() / 86400


def alerter(texte):
    subprocess.run(["msg", "*", "/TIME:86400", texte[:250]], capture_output=True, creationflags=SANS_FENETRE)


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description="Contrôle de l'outil de mesure mesurer.py.")
    p.add_argument("--quotidien", action="store_true")
    p.add_argument("--essai-alerte", action="store_true")
    a = p.parse_args(argv)
    if a.essai_alerte:
        alerter("Essai : contrôle de l'outil de mesure (la gardienne). Rien à faire.")
        return 0
    motifs = verifier()
    quand = datetime.datetime.now().strftime("%d/%m/%Y %H:%M")
    if motifs:
        print("ÉCHEC du contrôle de mesurer.py :")
        for m in motifs:
            print(f"- {m}")
    else:
        print("Contrôle de mesurer.py : bon (enregistré, code, exécution surveillée, tests).")
    if a.quotidien:
        etat = "bon" if not motifs else "ÉCHEC : " + " ; ".join(motifs)
        ETAT.write_text(f"{quand} · contrôle quotidien de mesurer.py · {etat}\n", encoding="utf-8")
        if motifs:
            alerter("ÉCHEC du contrôle de l'outil de mesure (mesurer.py). La mesure est refusée. "
                    "Prévenir la gardienne. Détail : modele/verification-mesurer.md")
    return 1 if motifs else 0


if __name__ == "__main__":
    sys.exit(main())
