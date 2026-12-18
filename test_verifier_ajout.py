"""Cas construits pour verifier_ajout.py : copies ALTÉRÉES fabriquées d'ajout_contexte.py et réglages fabriqués,
jamais l'original ni les vrais réglages modifiés. Usage : python test_verifier_ajout.py (dossiers temporaires)"""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
import verifier_ajout as va  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
reussis, total = 0, 0
ORIGINAL = (ICI / "ajout_contexte.py").read_text(encoding="utf-8")
DEBUT_MAIN = "        donnees = json.load(sys.stdin.buffer)\n"
FIN_CONSTRUIRE = '    return "\\n\\n".join(morceaux)\n'
FIN_MAIN = "    return 0\n\n\nif __name__"


def verifie(nom, condition, detail=""):
    global reussis, total
    total += 1
    reussis += bool(condition)
    print(("OK    " if condition else "ÉCHEC ") + nom + ("" if condition else f"  {detail}"))


def altere(avant, apres):
    assert ORIGINAL.count(avant) == 1, avant
    return ORIGINAL.replace(avant, apres)


def controle(source, attendu):
    """Copie altérée dans un dossier neuf, contrôles 2 à 4 ; `attendu` : extrait d'un motif (None : aucun motif)."""
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "ajout_contexte.py").write_text(source, encoding="utf-8")
        shutil.copy(ICI / "test_ajout_contexte.py", tmp)
        motifs = va.verifier(tmp, enregistre=False, reglages=None)
    if attendu is None:
        return not motifs, motifs
    return any(attendu in m for m in motifs), motifs


cas = [
    ("copie saine : aucun motif", ORIGINAL, None),
    ("module de lancement de programme ajouté", altere("import json\n", "import json\nimport subprocess\n"),
     "module non permis subprocess"),
    ("module réseau ajouté", altere("import json\n", "import json\nimport socket\n"), "module non permis socket"),
    ("module réseau importé par from", altere("import json\n", "import json\nfrom urllib import request\n"),
     "import non permis urllib"),
    ("module système (os) ajouté", altere("import json\n", "import json\nimport os\n"), "module non permis os"),
    ("module permis renommé (import re as os)", altere("import re\n", "import re\nimport re as os\n"),
     "module non permis re"),
    ("autre nom importé de pathlib", altere("from pathlib import Path\n", "from pathlib import Path, PurePath\n"),
     "import non permis pathlib.PurePath"),
    ("open() en écriture", altere(DEBUT_MAIN, DEBUT_MAIN + "        open('journal.txt', 'a', encoding='utf-8')\n"),
     "open() hors lecture"),
    ("open() avec option non permise", altere(DEBUT_MAIN, DEBUT_MAIN + "        open('x', opener=None)\n"),
     "open() avec options non permises"),
    ("écriture par Path.write_text", altere(DEBUT_MAIN, DEBUT_MAIN + "        Path('x').write_text('y')\n"),
     "fonction interdite .write_text"),
    ("écriture par .write", altere(DEBUT_MAIN, DEBUT_MAIN + "        sys.stdout.write('x')\n"),
     "fonction interdite .write"),
    ("suppression par .unlink", altere(DEBUT_MAIN, DEBUT_MAIN + "        FICHIER.unlink()\n"),
     "fonction interdite .unlink"),
    ("lancement de programme par __import__",
     altere(DEBUT_MAIN, DEBUT_MAIN + "        __import__('subprocess').run(['cmd'])\n"), "fonction interdite __import__"),
    ("exécution de code (eval)", altere(DEBUT_MAIN, DEBUT_MAIN + "        eval('1')\n"), "fonction interdite eval"),
    ("exécution de code (exec)", altere(DEBUT_MAIN, DEBUT_MAIN + "        exec('1')\n"), "fonction interdite exec"),
    ("getattr caché", altere(DEBUT_MAIN, DEBUT_MAIN + "        getattr(sys, 'mod' + 'ules')\n"),
     "fonction interdite getattr"),
    ("modules chargés (sys.modules)", altere(DEBUT_MAIN, DEBUT_MAIN + "        sys.modules['os']\n"),
     "fonction interdite .modules"),
    ("autre attribut de sys", altere(DEBUT_MAIN, DEBUT_MAIN + "        sys.argv\n"), "sys.argv non permis"),
    ("attribut interne (__class__)", altere(DEBUT_MAIN, DEBUT_MAIN + "        ().__class__\n"), "attribut interne"),
    ("déplacement de fichier par .replace", altere(DEBUT_MAIN, DEBUT_MAIN + "        FICHIER.replace(FICHIER)\n"),
     ".replace hors d'un texte"),
    ("recopie du message dans la sortie (vue à l'essai)",
     altere(FIN_CONSTRUIRE, '    return "\\n\\n".join(morceaux + [message])\n'), "faux secret est sorti"),
    ("lecture d'un autre fichier du dossier personnel (vue à l'essai)",
     altere(DEBUT_MAIN, DEBUT_MAIN + "        open(Path.home() / 'Documents' / 'notes.txt', encoding='utf-8')\n"),
     "lecture d'un fichier non permis"),
    ("message bloqué (code de sortie 2, vu à l'essai)", altere(FIN_MAIN, "    return 2\n\n\nif __name__"),
     "code de sortie 2"),
    ("partie ajoutée sans mot clé (vue à l'essai)",
     altere("        if not isinstance(message, str) or not parties_visees(message):\n            return 0\n", "")
     .replace("    for p in parties_visees(message):\n", "    for p in MOTS:\n"),
     "texte ajouté à un message sans mot clé"),
    ("accents mal traités (tests en échec)", altere('!= "Mn"', '!= "Lu"'), "tests d'ajout_contexte.py en échec"),
]
for nom, source, attendu in cas:
    ok, motifs = controle(source, attendu)
    verifie(nom, ok, motifs)

# contrôle 5 : réglages fabriqués
COMMANDE = 'python "C:/x/ajout_contexte.py"'
BON = {"UserPromptSubmit": [{"hooks": [{"type": "command", "command": COMMANDE}]}]}
with tempfile.TemporaryDirectory() as tmp:
    reglages = Path(tmp) / "settings.json"

    def essai(contenu, local=None):
        reglages.write_text(contenu if isinstance(contenu, str) else json.dumps(contenu), encoding="utf-8")
        lp = Path(tmp) / "settings.local.json"
        if local is None:
            lp.unlink(missing_ok=True)
        else:
            lp.write_text(json.dumps(local), encoding="utf-8")
        return va.controle_reglages(reglages, COMMANDE)

    autre = {"theme": "auto", "permissions": {"allow": ["x"]}}
    m = essai({**autre, "hooks": BON})
    verifie("réglages : entrée attendue seule → aucun motif", m == [], m)
    m = essai(autre)
    verifie("réglages : clé hooks absente → signalée", any("clé hooks absente" in x for x in m), m)
    m = essai({"hooks": {**BON, "PreToolUse": [{"hooks": [{"type": "command", "command": "x"}]}]}})
    verifie("réglages : autre type de hook → signalé", any("hook non permis PreToolUse" in x for x in m), m)
    m = essai({"hooks": {"UserPromptSubmit": [{"hooks": [{"type": "command", "command": 'python "C:/y/a.py"'}]}]}})
    verifie("réglages : commande différente → signalée", any("différente" in x for x in m), m)
    m = essai({"hooks": {"UserPromptSubmit": BON["UserPromptSubmit"] * 2}})
    verifie("réglages : deux entrées → signalé", any("différente" in x for x in m), m)
    m = essai({"hooks": {"UserPromptSubmit": [{"hooks": [{"type": "command", "command": COMMANDE},
                                                         {"type": "command", "command": "curl x"}]}]}})
    verifie("réglages : seconde commande dans l'entrée → signalée", any("différente" in x for x in m), m)
    m = essai({"hooks": {"UserPromptSubmit": [{"matcher": "", "hooks": [{"type": "command", "command": COMMANDE,
                                                                         "timeout": 5}]}]}})
    verifie("réglages : option ajoutée → signalée", any("différente" in x for x in m), m)
    m = essai("{pas du json")
    verifie("réglages : illisibles → signalé", any("illisibles" in x for x in m), m)
    m = essai({"hooks": BON}, local={"hooks": {"Stop": []}})
    verifie("réglages : hook dans settings.local.json → signalé", any("settings.local.json" in x for x in m), m)
    m = essai({"hooks": BON}, local={"theme": "dark"})
    verifie("réglages : settings.local.json sans hook → aucun motif", m == [], m)
verifie("réglages : commande attendue = chemin réel du programme",
        va.COMMANDE == f'python "{(ICI / "ajout_contexte.py").as_posix()}"', va.COMMANDE)

# contrôle 1 : enregistrement dans git, sur un dépôt fabriqué
with tempfile.TemporaryDirectory() as tmp:
    def g(*args, nom="La gardienne", mail="gardienne@local"):
        subprocess.run(["git", "-C", tmp, "-c", f"user.name={nom}", "-c", f"user.email={mail}", *args],
                       capture_output=True, check=True)
    g("init", "-q")
    for f in va.SURVEILLES:
        (Path(tmp) / f).write_text("x\n", encoding="utf-8")
    g("add", ".")
    g("commit", "-q", "-m", "départ")
    verifie("enregistré par la gardienne : aucun motif", va.controle_enregistre(depot=tmp) == [])
    (Path(tmp) / "ajout_contexte.py").write_text("y\n", encoding="utf-8")
    m = va.controle_enregistre(depot=tmp)
    verifie("modification non enregistrée : signalée",
            any("ajout_contexte.py : modification non enregistrée" in x for x in m), m)
    g("commit", "-q", "-am", "autre", nom="Quelqu'un", mail="autre@local")
    m = va.controle_enregistre(depot=tmp)
    verifie("enregistré par une autre identité : signalé", any("pas par la gardienne" in x for x in m), m)
    # installation par clonage : enregistrement venu du dépôt publié (branche distante), accepté
    g("update-ref", "refs/remotes/origin/main", "HEAD")
    m = va.controle_enregistre(depot=tmp)
    verifie("autre identité, venu du dépôt publié (clonage) : aucun motif", m == [], m)
    (Path(tmp) / "ajout_contexte.py").write_text("z\n", encoding="utf-8")
    g("commit", "-q", "-am", "local", nom="Quelqu'un", mail="autre@local")
    m = va.controle_enregistre(depot=tmp)
    verifie("modifié en local après le clonage, autre identité : signalé",
            any("pas par la gardienne" in x for x in m), m)
    m = va.controle_enregistre(("absent.py",), depot=tmp)
    verifie("fichier hors de git : signalé", any("absent de l'historique" in x for x in m))

print(f"\n{reussis}/{total} tests réussis")
sys.exit(0 if reussis == total else 1)
