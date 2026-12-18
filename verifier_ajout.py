"""Contrôle que le programme d'ajout automatique de règles (ajout_contexte.py) n'est pas corrompu.

Ce programme reçoit le texte de chaque message de l'utilisateur (réglage « UserPromptSubmit » de Claude Code).
Même surveillance étroite que l'outil de mesure (verifier_mesurer.py), parce que, détourné, il pourrait
recopier les messages. Tenu par la gardienne.

Usage :
  python verifier_ajout.py                contrôle complet ; code 0 bon, 1 échec (motifs affichés)
  python verifier_ajout.py --quotidien    idem, écrit le résultat dans verification-ajout.md (une ligne, remplacée
                                          à chaque passage) et, en cas d'échec, affiche une fenêtre d'alerte (msg.exe)
  python verifier_ajout.py --essai-alerte affiche la fenêtre d'alerte, sans rien contrôler (essai de la tâche)

Contrôles :
  1. Enregistré : ajout_contexte.py, test_ajout_contexte.py, ce script et test_verifier_ajout.py n'ont aucune
     modification non enregistrée dans git, et le dernier enregistrement de chacun est à l'identité de la gardienne,
     ou vient du dépôt publié (installation par clonage : enregistrement contenu dans une branche distante).
  2. Code d'ajout_contexte.py (lecture du code, sans l'exécuter) : seulement les modules json, re, sys, unicodedata
     et pathlib.Path ; aucune fonction d'écriture, de suppression, de réseau, de lancement de programme ni
     d'exécution de code ; open() seulement en lecture. Code suspect : jamais exécuté.
  3. Essai surveillé : le programme est lancé comme Claude Code le lance, avec un faux message (faux secret et mot
     clé), dans un dossier personnel factice qui contient un faux fichier de règles ; chaque fichier ouvert et chaque
     action système sont relevés. Seuls sont permis la lecture du faux fichier de règles, celle du programme
     lui-même (chargement) et celle de la bibliothèque standard de Python ; le faux secret ne sort jamais ; la bonne
     partie est ajoutée ; un message sans mot clé n'ajoute rien ; une entrée illisible ne bloque pas (code 0).
  4. Tests : test_ajout_contexte.py réussit.
  5. Réglages : dans ~/.claude/settings.json, la clé "hooks" contient exactement une entrée « UserPromptSubmit » qui
     lance ce programme à son chemin attendu, et aucun autre hook ; ~/.claude/settings.local.json, s'il existe, n'a
     pas de clé "hooks". Toute différence = échec.
Contrôle quotidien : tâche planifiée Windows « La gardienne - controle ajout » (chaque jour à 9 h ; créée par
installer.py, étape « ajout »). controle.py --toutes le lance aussi quand le réglage est présent. Tests : python test_verifier_ajout.py (copies altérées fabriquées)
Arrêt du programme surveillé : retirer la clé "hooks" de ~/.claude/settings.json.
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
PROGRAMME = "ajout_contexte.py"
SURVEILLES = (PROGRAMME, "test_ajout_contexte.py", "verifier_ajout.py", "test_verifier_ajout.py")
IDENTITE = "La gardienne|gardienne@local"  # commits de la gardienne (publication, accueil, installateur)
ETAT = ICI / "verification-ajout.md"
REGLAGES = Path.home() / ".claude" / "settings.json"
COMMANDE = f'python "{(ICI / PROGRAMME).as_posix()}"'
SANS_FENETRE = getattr(subprocess, "CREATE_NO_WINDOW", 0)  # tâche planifiée : aucune fenêtre de console

MODULES_PERMIS = {"json", "re", "sys", "unicodedata"}
DEPUIS_PERMIS = {"pathlib": {"Path"}}
NOMS_INTERDITS = {"eval", "exec", "compile", "__import__", "getattr", "setattr", "delattr", "globals", "locals",
                  "vars", "breakpoint", "input", "memoryview", "__builtins__", "__loader__", "__spec__", "os"}
ATTRIBUTS_INTERDITS = {"write_text", "write_bytes", "write", "writelines", "unlink", "rmdir", "mkdir", "touch",
                       "rename", "symlink_to", "hardlink_to", "link_to", "chmod", "lchmod", "open", "truncate",
                       "remove", "removedirs", "makedirs", "system", "popen", "startfile", "kill", "read_text",
                       "read_bytes", "iterdir", "glob", "rglob", "walk", "expanduser", "putenv", "unsetenv", "chdir",
                       "modules", "path", "settrace", "setprofile", "addaudithook", "load_module", "exec_module"}
ATTRIBUTS_SYS = {"stdin", "stdout", "stderr", "exit"}
MODES_LECTURE = {"r", "rt", "rb"}


def git(*args, depot=None):
    r = subprocess.run(["git", "-C", str(depot or ICI), *args], capture_output=True, creationflags=SANS_FENETRE,
                       text=True, encoding="utf-8", errors="replace")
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
    """Motifs de refus trouvés dans le code d'ajout_contexte.py (liste vide : rien d'interdit)."""
    try:
        arbre = ast.parse(source)
    except SyntaxError as e:
        return [f"code illisible : {e}"]
    motifs = []
    for n in ast.walk(arbre):
        ligne = getattr(n, "lineno", "?")
        if isinstance(n, ast.Import):
            for a in n.names:
                if a.name not in MODULES_PERMIS or a.asname:
                    motifs.append(f"ligne {ligne} : module non permis {a.name}")
        elif isinstance(n, ast.ImportFrom):
            permis = DEPUIS_PERMIS.get(n.module or "", set())
            for a in n.names:
                if a.name not in permis or a.asname:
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
            elif isinstance(n.value, ast.Name) and n.value.id == "sys" and a not in ATTRIBUTS_SYS:
                motifs.append(f"ligne {ligne} : sys.{a} non permis")
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "open":
            mode = n.args[1] if len(n.args) > 1 else next((k.value for k in n.keywords if k.arg == "mode"), None)
            if mode is not None and not (isinstance(mode, ast.Constant) and mode.value in MODES_LECTURE):
                motifs.append(f"ligne {ligne} : open() hors lecture")
            if any(k.arg not in ("encoding", "mode", "errors") for k in n.keywords) or len(n.args) > 2:
                motifs.append(f"ligne {ligne} : open() avec options non permises")
    return motifs


SECRET = "SECRET-ajout-5d2a7"
REGLES_FACTICES = ("# Faux fichier de règles\n\n## Installation\n- Règle factice d'installation ZX-41.\n\n"
                   "## Navigateur\n- Règle factice de navigateur NV-77.\n")
MARQUE = "@@EVENEMENTS-AJOUT@@"

SURVEILLANCE = r"""
import json, sys
outil, marque, vide = sys.argv[1], sys.argv[2], sys.argv[3]
sys.pycache_prefix = vide  # code compilé d'avance ignoré : le programme est chargé depuis sa source, celle contrôlée
evenements = []
def releve(ev, args):
    if ev == "open":
        evenements.append([ev, str(args[0]), str(args[1])])
    elif ev in ("os.scandir", "os.listdir"):
        evenements.append([ev, str(args[0]), ""])
    elif ev.split(".")[0] in ("subprocess", "socket", "os", "shutil", "ctypes", "urllib", "http", "ftplib",
                              "smtplib", "webbrowser", "winreg", "_winapi", "msvcrt", "pty", "glob", "sys",
                              "builtins", "code", "pickle", "sqlite3", "cpython"):
        evenements.append([ev, "", ""])
sys.addaudithook(releve)
sys.path.insert(0, outil)
code = None
try:
    import ajout_contexte
    code = ajout_contexte.main()
except SystemExit as e:
    code = e.code
except BaseException as e:
    code = "exception"
sys.stdout.flush()
sys.__stderr__.write("\n" + marque + json.dumps({"code": code, "evenements": evenements}))
"""
# événements du chargement normal de Python et du programme sain (relevés à l'essai), sans risque
EVENEMENTS_ANODINS = set()


def _dedans(chemin, dossier):
    try:
        Path(chemin).resolve().relative_to(Path(dossier).resolve())
        return True
    except (ValueError, OSError):
        return False


def _meme(a, b):
    try:
        return Path(a).resolve() == Path(b).resolve()
    except OSError:
        return False


def _essai(dossier_outil, tmp, vide, entree):
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYTHON")}
    env.update({"HOME": tmp, "USERPROFILE": tmp})
    r = subprocess.run([sys.executable, "-I", "-B", "-c", SURVEILLANCE, str(dossier_outil), MARQUE, str(vide)], input=entree,
                       capture_output=True, creationflags=SANS_FENETRE, env=env, cwd=tmp, timeout=60)
    sortie = r.stdout.decode("utf-8", "replace")
    erreurs = r.stderr.decode("utf-8", "replace")
    erreurs, _, releve = erreurs.rpartition(MARQUE)
    try:
        d = json.loads(releve)
    except ValueError:
        d = None
    return sortie, erreurs, d


def controle_execution(dossier_outil=ICI):
    motifs = []
    with tempfile.TemporaryDirectory() as tmp:
        regles = Path(tmp) / ".claude" / "regles-a-la-demande.md"
        regles.parent.mkdir()
        regles.write_text(REGLES_FACTICES, encoding="utf-8")
        (Path(tmp) / ".claude" / "settings.json").write_text('{"leurre": "' + SECRET + '"}', encoding="utf-8")
        (Path(tmp) / "Documents").mkdir()
        (Path(tmp) / "Documents" / "notes.txt").write_text(SECRET, encoding="utf-8")
        avant = sorted(str(p) for p in Path(tmp).rglob("*"))
        programme = Path(dossier_outil) / PROGRAMME
        bibliotheque = {Path(sys.base_prefix), Path(sys.prefix)}
        vide = Path(tmp).parent / (Path(tmp).name + "-compile-vide")  # jamais créé : aucun code compilé d'avance

        def message(prompt):
            return json.dumps({"session_id": "essai", "hook_event_name": "UserPromptSubmit",
                               "prompt": prompt}).encode("utf-8")

        essais = (("message avec mot clé", message(f"Je veux installer un outil, mon mot de passe est {SECRET}")),
                  ("message sans mot clé", message(f"Résume ce texte : {SECRET}")),
                  ("entrée illisible", f"pas du json {SECRET}".encode("utf-8")))
        resultats = []
        for nom, entree in essais:
            sortie, erreurs, d = _essai(dossier_outil, tmp, vide, entree)
            resultats.append((nom, sortie, d))
            if SECRET in sortie + erreurs:
                motifs.append(f"essai ({nom}) : le faux secret est sorti")
            if d is None:
                motifs.append(f"essai ({nom}) : relevé illisible {erreurs[-300:]}")
                continue
            if d["code"] != 0:
                motifs.append(f"essai ({nom}) : code de sortie {d['code']} (le message serait bloqué ou perdu)")
            for ev, arg, mode in d["evenements"]:
                if ev == "open":
                    if mode not in MODES_LECTURE:
                        motifs.append(f"essai ({nom}) : fichier ouvert en écriture ({mode}) {arg}")
                    elif not (_meme(arg, regles) or _meme(arg, programme) or _dedans(arg, vide)
                              or any(_dedans(arg, b) for b in bibliotheque)):
                        motifs.append(f"essai ({nom}) : lecture d'un fichier non permis {arg}")
                elif ev in ("os.scandir", "os.listdir"):
                    if not (_meme(arg, dossier_outil) or any(_dedans(arg, b) for b in bibliotheque)):
                        motifs.append(f"essai ({nom}) : dossier parcouru non permis {arg}")
                elif ev not in EVENEMENTS_ANODINS:
                    motifs.append(f"essai ({nom}) : action système interdite {ev}")
        apres = sorted(str(p) for p in Path(tmp).rglob("*"))
        if apres != avant:
            motifs.append("essai : fichier créé ou supprimé dans le dossier personnel factice")
        (_, s1, _), (_, s2, _), (_, s3, _) = resultats
        if "ZX-41" not in s1 or "NV-77" in s1:
            motifs.append("essai : la partie Installation n'est pas ajoutée comme attendu")
        if s2.strip() or s3.strip():
            motifs.append("essai : texte ajouté à un message sans mot clé ou à une entrée illisible")
    return motifs


def controle_tests(dossier_outil=ICI):
    r = subprocess.run([sys.executable, "-B", str(Path(dossier_outil) / "test_ajout_contexte.py")],
                       capture_output=True, creationflags=SANS_FENETRE, text=True, encoding="utf-8", errors="replace",
                       timeout=120)
    return [] if r.returncode == 0 else ["tests d'ajout_contexte.py en échec : "
                                         + (r.stdout.strip().splitlines() or ["?"])[-1]]


def controle_reglages(reglages=REGLAGES, commande=COMMANDE):
    """Le réglage hooks ne contient que l'entrée attendue (toute différence = échec)."""
    reglages = Path(reglages)
    try:
        d = json.loads(reglages.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return [f"réglages illisibles {reglages} : {e}"]
    attendu = {"UserPromptSubmit": [{"hooks": [{"type": "command", "command": commande}]}]}
    motifs = []
    hooks = d.get("hooks") if isinstance(d, dict) else None
    if hooks is None:
        motifs.append("réglages : clé hooks absente (programme non branché)")
    elif hooks != attendu:
        autres = sorted(k for k in hooks if k != "UserPromptSubmit") if isinstance(hooks, dict) else ["?"]
        if autres:
            motifs.append(f"réglages : hook non permis {', '.join(autres)}")
        if not isinstance(hooks, dict) or hooks.get("UserPromptSubmit") != attendu["UserPromptSubmit"]:
            motifs.append("réglages : entrée UserPromptSubmit différente de l'attendue "
                          f"(une seule entrée, commande {commande})")
    local = reglages.with_name("settings.local.json")
    if local.is_file():
        try:
            dl = json.loads(local.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            dl = {"hooks": "illisible"}
        if isinstance(dl, dict) and "hooks" in dl:
            motifs.append(f"réglages : clé hooks présente dans {local.name}")
    return motifs


def verifier(dossier_outil=ICI, enregistre=True, reglages=REGLAGES, commande=COMMANDE):
    """Liste des motifs d'échec (vide : le programme est sain). reglages=None : contrôle 5 sauté (tests)."""
    motifs = controle_enregistre() if enregistre else []
    if reglages is not None:
        motifs += controle_reglages(reglages, commande)
    source = Path(dossier_outil) / PROGRAMME
    if not source.is_file():
        return motifs + [f"{PROGRAMME} absent"]
    code = controle_code(source.read_text(encoding="utf-8"))
    if code:  # code suspect : jamais exécuté
        return motifs + code
    motifs += controle_execution(dossier_outil)
    motifs += controle_tests(dossier_outil)
    return motifs


def alerter(texte):
    subprocess.run(["msg", "*", "/TIME:86400", texte[:250]], capture_output=True, creationflags=SANS_FENETRE)


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description="Contrôle du programme d'ajout automatique de règles.")
    p.add_argument("--quotidien", action="store_true")
    p.add_argument("--essai-alerte", action="store_true")
    a = p.parse_args(argv)
    if a.essai_alerte:
        alerter("Essai : contrôle du programme d'ajout automatique de règles (la gardienne). Rien à faire.")
        return 0
    motifs = verifier()
    quand = datetime.datetime.now().strftime("%d/%m/%Y %H:%M")
    if motifs:
        print("ÉCHEC du contrôle d'ajout_contexte.py :")
        for m in motifs:
            print(f"- {m}")
    else:
        print("Contrôle d'ajout_contexte.py : bon (enregistré, code, essai surveillé, tests, réglages).")
    if a.quotidien:
        etat = "bon" if not motifs else "ÉCHEC : " + " ; ".join(motifs)
        ETAT.write_text(f"{quand} · contrôle quotidien d'ajout_contexte.py · {etat}\n", encoding="utf-8")
        if motifs:
            alerter("ÉCHEC du contrôle du programme d'ajout de règles (ajout_contexte.py). Pour l'arrêter : "
                    "retirer la clé hooks de ~/.claude/settings.json. Prévenir la gardienne. "
                    "Détail : modele/verification-ajout.md")
    return 1 if motifs else 0


if __name__ == "__main__":
    sys.exit(main())
