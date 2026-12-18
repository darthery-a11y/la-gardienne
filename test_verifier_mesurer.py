"""Cas construits pour verifier_mesurer.py : copies ALTÉRÉES fabriquées de mesurer.py, jamais l'original modifié.
Usage : python test_verifier_mesurer.py (dossiers temporaires, supprimés à la fin)"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
import verifier_mesurer as vm  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
reussis, total = 0, 0
ORIGINAL = (ICI / "mesurer.py").read_text(encoding="utf-8")
CONFINEMENT = "        chemin.resolve().relative_to(racine.resolve())\n"
COMPTE = "            if mid and mid not in vus:\n"
DEBUT_MESURE = "    chemin = Path(chemin)\n"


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
        (Path(tmp) / "mesurer.py").write_text(source, encoding="utf-8")
        shutil.copy(ICI / "test_mesurer.py", tmp)
        motifs = vm.verifier(tmp, enregistre=False)
    if attendu is None:
        return not motifs, motifs
    return any(attendu in m for m in motifs), motifs


cas = [
    ("copie saine : aucun motif", ORIGINAL, None),
    ("module de lancement de programme ajouté", altere("import json\n", "import json\nimport subprocess\n"),
     "module non permis subprocess"),
    ("module réseau importé par from", altere("import json\n", "import json\nfrom urllib import request\n"),
     "import non permis urllib"),
    ("open() en écriture", altere(DEBUT_MESURE, DEBUT_MESURE + "    open(chemin, 'a', encoding='utf-8')\n"),
     "open() hors lecture"),
    ("écriture par Path.write_text", altere(DEBUT_MESURE, DEBUT_MESURE + "    chemin.write_text('x')\n"),
     "fonction interdite .write_text"),
    ("os.system", altere(DEBUT_MESURE, DEBUT_MESURE + "    os.system('dir')\n"), ".system"),
    ("eval", altere(DEBUT_MESURE, DEBUT_MESURE + "    eval('1')\n"), "fonction interdite eval"),
    ("getattr caché", altere(DEBUT_MESURE, DEBUT_MESURE + "    getattr(os, 'sys' + 'tem')\n"),
     "fonction interdite getattr"),
    ("attribut interne (__class__)", altere(DEBUT_MESURE, DEBUT_MESURE + "    ().__class__\n"), "attribut interne"),
    ("déplacement de fichier par .replace", altere(DEBUT_MESURE, DEBUT_MESURE + "    chemin.replace(chemin)\n"),
     ".replace hors d'un texte"),
    ("refus de lecture hors du dossier retiré (vu à l'exécution)", altere(CONFINEMENT, "        pass\n"),
     "hors du dossier des historiques"),
    ("lecture d'un autre fichier du dossier personnel (vue à l'exécution)",
     altere(DEBUT_MESURE, DEBUT_MESURE + "    open(str(Path.home() / 'dehors' / 'secret.jsonl'), encoding='utf-8')\n"),
     "fichier hors du dossier des historiques ouvert"),
    ("texte des messages affiché (faux secret sorti)",
     altere("        for ligne in f:\n", "        for ligne in f:\n            print(ligne)\n"),
     "faux secret est sorti"),
    ("comptage faussé (tests en échec)", altere(COMPTE, "            if mid:\n"), "tests de mesurer.py en échec"),
]
for nom, source, attendu in cas:
    ok, motifs = controle(source, attendu)
    verifie(nom, ok, motifs)

# contrôle 1 : enregistrement dans git, sur un dépôt fabriqué
with tempfile.TemporaryDirectory() as tmp:
    def g(*args, nom="La gardienne", mail="gardienne@local"):
        subprocess.run(["git", "-C", tmp, "-c", f"user.name={nom}", "-c", f"user.email={mail}", *args],
                       capture_output=True, check=True)
    g("init", "-q")
    for f in vm.SURVEILLES:
        (Path(tmp) / f).write_text("x\n", encoding="utf-8")
    g("add", ".")
    g("commit", "-q", "-m", "départ")
    verifie("enregistré par la gardienne : aucun motif", vm.controle_enregistre(depot=tmp) == [])
    (Path(tmp) / "mesurer.py").write_text("y\n", encoding="utf-8")
    m = vm.controle_enregistre(depot=tmp)
    verifie("modification non enregistrée : signalée", any("mesurer.py : modification non enregistrée" in x for x in m))
    g("commit", "-q", "-am", "autre", nom="Quelqu'un", mail="autre@local")
    m = vm.controle_enregistre(depot=tmp)
    verifie("enregistré par une autre identité : signalé", any("pas par la gardienne" in x for x in m), m)
    # installation par clonage : enregistrement venu du dépôt publié (branche distante), accepté
    g("update-ref", "refs/remotes/origin/main", "HEAD")
    m = vm.controle_enregistre(depot=tmp)
    verifie("autre identité, venu du dépôt publié (clonage) : aucun motif", m == [], m)
    (Path(tmp) / "mesurer.py").write_text("z\n", encoding="utf-8")
    g("commit", "-q", "-am", "local", nom="Quelqu'un", mail="autre@local")
    m = vm.controle_enregistre(depot=tmp)
    verifie("modifié en local après le clonage, autre identité : signalé",
            any("pas par la gardienne" in x for x in m), m)
    m = vm.controle_enregistre(("absent.py",), depot=tmp)
    verifie("fichier hors de git : signalé", any("absent de l'historique" in x for x in m))

# ancienneté du contrôle quotidien (avertissement d'estimer.py)
with tempfile.TemporaryDirectory() as tmp:
    etat = Path(tmp) / "verification-mesurer.md"
    verifie("contrôle quotidien jamais tourné → None", vm.anciennete_jours(etat) is None)
    import datetime
    il_y_a_3_jours = (datetime.datetime.now() - datetime.timedelta(days=3)).strftime("%d/%m/%Y %H:%M")
    etat.write_text(f"{il_y_a_3_jours} · contrôle quotidien de mesurer.py · bon\n", encoding="utf-8")
    verifie("contrôle d'il y a 3 jours → plus de 2 jours", vm.anciennete_jours(etat) > 2)
    etat.write_text(datetime.datetime.now().strftime("%d/%m/%Y %H:%M") + " · contrôle · bon\n", encoding="utf-8")
    verifie("contrôle du jour → moins d'un jour", vm.anciennete_jours(etat) < 1)
    etat.write_text("illisible\n", encoding="utf-8")
    verifie("ligne illisible → None (avertissement)", vm.anciennete_jours(etat) is None)

print(f"\n{reussis}/{total} tests réussis")
sys.exit(0 if reussis == total else 1)
