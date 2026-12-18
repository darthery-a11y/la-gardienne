"""Cas construits pour recalcul_k.py. Usage : python test_recalcul_k.py (dossier temporaire, supprimé à la fin)"""
import subprocess
import sys
import tempfile
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
import recalcul_k as rk  # noqa: E402

reussis, total = 0, 0


def verifie(nom, condition):
    global reussis, total
    total += 1
    reussis += bool(condition)
    print(("OK    " if condition else "ÉCHEC ") + nom)


ENTETE = [
    "# Estimations de coût en tokens",
    "Format :",
    "JJ/MM/AAAA · section · modèle · type · tâche · appels prévus / réels · tours prévus / réels · contexte début / fin · bas – haut sans k · réel · r = réel ÷ haut sans k",
]
L1 = "10/01/2001 · section-a · modele-x · lecture · inventaire · 11 / 17 · 4 / 13 · 60 000 (estimé) / 115 000 · 240 000 – 720 000 · 1 140 000 · r = 1,58"
L2 = "11/01/2001 · section-b · modele-x · écriture · script · 10 / 10 · 5 / 5 · 50 000 / 70 000 · 250 000 – 550 000 · 300 000 ·"
L3 = "- 12/01/2001 · section-a · modele-y · tests · jeu · 20 / 20 · 3 / 3 · 46 000 / 90 000 · 138 000 – 966 000 · 1,1 M · r = 1,1"
EXCLUE = "13/01/2001 · section-c · modele-x · autre · essai · 1 / 9 · 1 / 9 · 40 000 / 80 000 · 40 000 – 80 000 · 900 000 · r = 11,25 · exclue : session interrompue"
ABIMEE = "14/01/2001 · section-a · ligne incomplète"

# nombre()
verifie("nombre : espaces de milliers", rk.nombre("1 140 000") == 1_140_000)
verifie("nombre : mention entre parenthèses", rk.nombre("60 000 (estimé)") == 60_000)
verifie("nombre : virgule décimale", abs(rk.nombre("1,58") - 1.58) < 1e-9)
verifie("nombre : suffixe M", rk.nombre("1,1 M") == 1_100_000)
verifie("nombre : absent", rk.nombre("aucun") is None)

# lire_ligne()
d = rk.lire_ligne(L1)
verifie("ligne : r lu dans le dernier champ", d and abs(d["r"] - 1.58) < 1e-9)
d = rk.lire_ligne(L2)
verifie("ligne : r calculé = réel ÷ haut", d and abs(d["r"] - 300_000 / 550_000) < 1e-9)
verifie("ligne : tiret de liste accepté", rk.lire_ligne(L3) is not None)
verifie("ligne : exclusion repérée", rk.lire_ligne(EXCLUE)["exclue"])
verifie("ligne : incomplète refusée", rk.lire_ligne(ABIMEE) is None)

# recalculer()
k, n, ret, exc, inc = rk.recalculer(ENTETE + [L1], 1.5, 1)
verifie("calcul : une ligne, k = (1,5 + 1,58) / 2", abs(k - 1.54) < 1e-9 and n == 2)
k, n, ret, exc, inc = rk.recalculer(ENTETE + [L1, L2, L3, EXCLUE, ABIMEE], 1.5, 1)
attendu = 1.5
for i, r in enumerate([1.58, 300_000 / 550_000, 1.1], start=1):
    attendu = (attendu * i + r) / (i + 1)
verifie("calcul : moyenne pondérée dans l'ordre", abs(k - attendu) < 1e-9 and n == 4)
verifie("calcul : en-tête ignoré, exclue et incomprise à part", len(ret) == 3 and len(exc) == 1 and len(inc) == 1)
ANCIENNE = "09/01/2001 · section-a · ancienne ligne sans le format · 0,5 · exclue : antérieure au format"
k, n, ret, exc, inc = rk.recalculer(ENTETE + [ANCIENNE, L1], 1.5, 1)
verifie("calcul : ligne exclue au format incomplet mise à part, pas incomprise",
        len(exc) == 1 and exc[0]["r"] is None and not inc and abs(k - 1.54) < 1e-9)
k, n, *_ = rk.recalculer(ENTETE + [L1], 1.5, 0)
verifie("calcul : --n0 0, k = r de la seule ligne", abs(k - 1.58) < 1e-9 and n == 1)
k, n, ret, *_ = rk.recalculer(ENTETE, 1.5, 1)
verifie("calcul : aucune ligne, k inchangé", k == 1.5 and not ret)
m = rk.moyennes(rk.recalculer([L1, L2, L3])[2], "modele")
verifie("moyennes par modèle", set(m) == {"modele-x", "modele-y"} and m["modele-x"][1] == 2)

PROVISOIRE = ("15/01/2001 · section-a · modele-x · tests · jeu cible · 10 / à compléter · 5 / à compléter · "
              "60 000 / à compléter · 300 000 – 660 000 · à compléter · r à compléter")
att = []
k, n, ret, exc, inc = rk.recalculer(ENTETE + [L1, PROVISOIRE], 1.5, 1, att)
verifie("calcul : ligne provisoire mise à part, ni retenue ni incomprise",
        len(att) == 1 and len(ret) == 1 and not inc and abs(k - 1.54) < 1e-9)
TESTS = [f"0{i}/02/2001 · s · modele-x · tests · t{i} · 1 / 1 · 1 / 1 · 1 / 1 · 1 – 10 · 20 · r = 2" for i in range(1, 6)]

# script complet
with tempfile.TemporaryDirectory() as t:
    f = Path(t) / "estimations.md"
    f.write_text("\n".join(ENTETE + [L1, L2, EXCLUE]) + "\n", encoding="utf-8")
    p = subprocess.run([sys.executable, str(ICI / "recalcul_k.py"), "--fichier", str(f)],
                       capture_output=True, text=True, encoding="utf-8")
    verifie("script : code 0 sans ligne incomprise", p.returncode == 0)
    verifie("script : k proposé affiché", "k proposé :" in p.stdout and "3 mesure(s)" in p.stdout)
    verifie("script : r moyen par type affiché", "r moyen par type" in p.stdout)
    f.write_text("\n".join(ENTETE + [L1, ABIMEE]) + "\n", encoding="utf-8")
    p = subprocess.run([sys.executable, str(ICI / "recalcul_k.py"), "--fichier", str(f)],
                       capture_output=True, text=True, encoding="utf-8")
    verifie("script : ligne incomprise signalée, code 1", p.returncode == 1 and "non comprise" in p.stdout)
    p = subprocess.run([sys.executable, str(ICI / "recalcul_k.py"), "--fichier", str(Path(t) / "absent.md")],
                       capture_output=True, text=True, encoding="utf-8")
    verifie("script : fichier absent, code 2", p.returncode == 2)
    avant = f.read_text(encoding="utf-8")
    subprocess.run([sys.executable, str(ICI / "recalcul_k.py"), "--fichier", str(f)], capture_output=True)
    verifie("script : n'écrit rien dans le fichier", f.read_text(encoding="utf-8") == avant)
    f.write_text("\n".join(ENTETE + [L1, PROVISOIRE]) + "\n", encoding="utf-8")
    p = subprocess.run([sys.executable, str(ICI / "recalcul_k.py"), "--fichier", str(f)],
                       capture_output=True, text=True, encoding="utf-8")
    verifie("script : réel absent signalé, code 1", p.returncode == 1 and "réel absent" in p.stdout)
    f.write_text("\n".join(ENTETE + [L1] + TESTS) + "\n", encoding="utf-8")
    p = subprocess.run([sys.executable, str(ICI / "recalcul_k.py"), "--fichier", str(f)],
                       capture_output=True, text=True, encoding="utf-8")
    verifie("script : k par type affiché dès 5 mesures, pas en dessous",
            "k par type" in p.stdout and "tests 2,00" in p.stdout.split("k par type")[1]
            and "lecture" not in p.stdout.split("k par type")[1])

print(f"Total : {reussis}/{total} réussis")
sys.exit(0 if reussis == total else 1)
