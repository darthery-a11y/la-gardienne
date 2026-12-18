"""Usage par plusieurs sessions en même temps : de vrais processus `ia` lancés ensemble, sur un faux service local.

Critère : chaque réponse revient à son appelant, chaque ligne du journal est entière, les compteurs sont exacts,
aucun fichier n'est écrasé."""
import json
import os
import sqlite3
import subprocess
import sys
import threading
from pathlib import Path

import pytest

from faux_service import FauxService, reglages_faux
from ia.compteurs import Compteurs, jour_du_service
from ia.fichiers import ecrire_nouveau, remplacer

RACINE = Path(__file__).resolve().parent.parent


def env_test(prive: Path, reglages: Path | None = None) -> dict:
    env = dict(os.environ, PYTHONPATH=str(RACINE), IA_PRIVE=str(prive), HF_HUB_OFFLINE="1",
               NO_PROXY="127.0.0.1,localhost", PYTHONUTF8="1")
    if reglages:
        env["IA_REGLAGES"] = str(reglages)
    return env


def lancer(argv, env):
    return subprocess.Popen([sys.executable, "-m", "ia", *argv], env=env, cwd=RACINE, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, encoding="utf-8")


def lancer_python(code, env, *args):
    return subprocess.Popen([sys.executable, "-c", code, *args], env=env, cwd=RACINE, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, encoding="utf-8")


@pytest.fixture
def faux():
    s = FauxService()
    yield s
    s.arreter()


# ------------------------------------------------------------------ 8 appels complets en même temps

def test_huit_appels_simultanes(tmp_path, faux):
    reglages = reglages_faux(tmp_path, faux.adresse, quota_1=5)
    prive = tmp_path / "prive"
    env = env_test(prive, reglages)
    # 4 réponses courtes (affichées) et 4 longues (fichier de sortie), lancées ensemble
    jetons = [f"jeton-{i:02d}" + (" LONG" if i % 2 else "") for i in range(8)]
    procs = [lancer(["demander", "--classe", "A", "--consigne", j], env) for j in jetons]
    sorties = [p.communicate(timeout=120) for p in procs]

    fichiers = set()
    for jeton, p, (out, err) in zip(jetons, procs, sorties):
        assert p.returncode == 0, err
        propre = jeton.split()[0]
        autres = [j.split()[0] for j in jetons if j != jeton]
        if "LONG" in jeton:
            chemin = Path(out.split("écrit dans ")[1].splitlines()[0].strip())
            contenu = chemin.read_text(encoding="utf-8")
            fichiers.add(chemin)
        else:
            contenu = out
        assert propre in contenu, (jeton, out)                        # la réponse revient à son appelant
        assert not any(a in contenu for a in autres), (jeton, out)    # et à lui seul
    assert len(fichiers) == 4                                         # aucun fichier écrasé

    lignes = (prive / "journal.jsonl").read_text(encoding="utf-8").splitlines()
    appels = [json.loads(l) for l in lignes]                          # chaque ligne est entière
    assert len(appels) == 8 and len({a["id"] for a in appels}) == 8
    assert all(a["statut"] == "ok" for a in appels)

    cpt = Compteurs(prive / "compteurs.sqlite")
    jour = jour_du_service("UTC")
    assert cpt.compte_jour("faux-1", jour) == 5                       # quota local de 5 : jamais dépassé
    assert cpt.compte_jour("faux-2", jour) == 3
    assert faux.appels == {"m1": 5, "m2": 3}                          # le service a reçu exactement autant
    assert not list(prive.rglob("*.tmp"))


# ------------------------------------------------------------------ journal : écritures massives simultanées

CODE_JOURNAL = """
import sys
from pathlib import Path
from ia.journal import Journal
j = Journal(Path(sys.argv[1]))
for k in range(200):
    j.ecrire(type="note", id=f"p{sys.argv[2]}-{k}", note="z" * 6000)
"""


def test_journal_lignes_entieres(tmp_path):
    chemin = tmp_path / "journal.jsonl"
    procs = [lancer_python(CODE_JOURNAL, env_test(tmp_path), str(chemin), str(i)) for i in range(8)]
    for p in procs:
        _, err = p.communicate(timeout=120)
        assert p.returncode == 0, err
    lignes = chemin.read_text(encoding="utf-8").splitlines()
    assert len(lignes) == 1600                                        # rien de perdu
    ids = [json.loads(l)["id"] for l in lignes]                       # rien de mélangé (sinon JSON illisible)
    assert len(set(ids)) == 1600


# ------------------------------------------------------------------ compteurs : réservations simultanées

CODE_COMPTEURS = """
import sys
from ia.compteurs import Compteurs
c = Compteurs(sys.argv[1])
ok = sum(1 for _ in range(60) if c.reserver("m", "2026-12-17", par_jour=200) is None)
print(ok)
"""


def test_compteurs_exacts(tmp_path):
    base = tmp_path / "compteurs.sqlite"
    procs = [lancer_python(CODE_COMPTEURS, env_test(tmp_path), str(base)) for _ in range(8)]
    accordes = 0
    for p in procs:
        out, err = p.communicate(timeout=120)
        assert p.returncode == 0, err
        accordes += int(out)
    assert accordes == 200                                            # 480 demandes, 200 places : ni plus ni moins
    n = sqlite3.connect(base).execute("SELECT n FROM jour WHERE modele='m'").fetchone()[0]
    assert n == 200


# ------------------------------------------------------------------ fichiers de sortie

def test_noms_uniques_meme_seconde(tmp_path):
    cible = tmp_path / "20261217-120000-abcde.txt"                    # même nom demandé 20 fois à la fois
    obtenus, depart = [], threading.Barrier(20)

    def ecrire(i):
        depart.wait()
        obtenus.append(ecrire_nouveau(cible, f"contenu {i}"))
    fils = [threading.Thread(target=ecrire, args=(i,)) for i in range(20)]
    for f in fils:
        f.start()
    for f in fils:
        f.join()
    assert len(set(obtenus)) == 20
    assert sorted(p.read_text(encoding="utf-8") for p in obtenus) == sorted(f"contenu {i}" for i in range(20))


def test_sortie_par_defaut_jamais_ecrasee(tmp_path):
    a = ecrire_nouveau(tmp_path / "avis.classe.tsv", "premier")
    b = ecrire_nouveau(tmp_path / "avis.classe.tsv", "second")
    assert a.read_text(encoding="utf-8") == "premier" and b.name == "avis.classe-2.tsv"


def test_sortie_imposee_remplacee_sans_reste(tmp_path):
    c = tmp_path / "r.txt"
    remplacer(c, "ancien")
    remplacer(c, "nouveau")
    assert c.read_text(encoding="utf-8") == "nouveau" and [p.name for p in tmp_path.iterdir()] == ["r.txt"]


# ------------------------------------------------------------------ classe B : table de réversibilité et mémoire

NOMS = ["Albertine Quenouille", "Barnabé Grelot", "Célestin Moufle"]   # noms inventés


# Le python.exe d'un environnement séparé relance l'interpréteur dans un processus enfant : la mesure se fait donc
# de l'intérieur, à la fin de l'appel (pointe de mémoire du processus, lue par Windows).
CODE_MESURE = """
import sys
from ia.__main__ import principal
rc = principal(sys.argv[1:])
import ctypes
from ctypes import wintypes
class PMC(ctypes.Structure):
    _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD)] + [
        (n, ctypes.c_size_t) for n in ("PeakWorkingSetSize", "WorkingSetSize", "a", "b", "c", "d", "e", "f")]
pmc = PMC(); pmc.cb = ctypes.sizeof(PMC)
k32 = ctypes.WinDLL("kernel32")
k32.GetCurrentProcess.restype = wintypes.HANDLE
k32.K32GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(PMC), wintypes.DWORD]
k32.K32GetProcessMemoryInfo(k32.GetCurrentProcess(), ctypes.byref(pmc), pmc.cb)
print("MEMOIRE_MAX=%d" % pmc.PeakWorkingSetSize, file=sys.stderr)
sys.exit(rc)
"""


@pytest.mark.modele
def test_trois_classe_B_simultanes(tmp_path, faux):
    reglages = reglages_faux(tmp_path, faux.adresse, quota_1=100)
    prive = tmp_path / "prive"
    prive.mkdir()
    (prive / "noms.txt").write_text("\n".join(NOMS) + "\n", encoding="utf-8")
    env = env_test(prive, reglages)
    if os.name != "nt":
        pytest.skip("mesure de mémoire propre à Windows")
    procs = [lancer_python(CODE_MESURE, env, "demander", "--classe", "B", "--consigne",
                           f"Écris une ligne de bienvenue pour {n}.") for n in NOMS]
    sorties = [p.communicate(timeout=600) for p in procs]
    for p, (out, err) in zip(procs, sorties):   # d'abord le code de sortie : un échec doit montrer sa vraie cause
        assert p.returncode == 0, err
        assert "MEMOIRE_MAX=" in err, err
    pointes = [int(err.rsplit("MEMOIRE_MAX=", 1)[1].split()[0]) for _, err in sorties]
    for nom, p, (out, err) in zip(NOMS, procs, sorties):
        assert nom in out                                              # rétabli avec SA table
        assert not any(autre in out for autre in NOMS if autre != nom)  # jamais celle d'un autre appel
    assert not any(n.split()[1] in m for m in faux.recus for n in NOMS)  # aucun nom n'est parti
    if all(pointes):
        mesure = {"pointes_mo": [round(x / 2**20) for x in pointes], "appels_simultanes": 3}
        (tmp_path / "resultat-memoire.json").write_text(json.dumps(mesure), encoding="utf-8")
        print("mesure de mémoire :", json.dumps(mesure))


def test_places_classe_B_limitees(tmp_path):
    """Avec 2 places, jamais plus de 2 détenteurs à la fois ; les autres attendent puis passent."""
    import time
    from ia.fichiers import place
    chemins = [tmp_path / f"classe-B-{k}.verrou" for k in (1, 2)]
    en_cours, maxi, fini, v = [0], [0], [], threading.Lock()

    def appel():
        with place(chemins, delai=30):
            with v:
                en_cours[0] += 1
                maxi[0] = max(maxi[0], en_cours[0])
            time.sleep(0.2)
            with v:
                en_cours[0] -= 1
        fini.append(1)
    fils = [threading.Thread(target=appel) for _ in range(5)]
    for f in fils:
        f.start()
    for f in fils:
        f.join()
    assert maxi[0] == 2 and len(fini) == 5
