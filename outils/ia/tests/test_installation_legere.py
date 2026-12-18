"""Installation légère : la classe A fonctionne sans PyTorch, sans GLiNER2 ni transformers (requirements.txt seul) ;
la classe B est alors refusée proprement (code 3), sans rien envoyer.

Les bibliothèques de la classe B sont rendues introuvables dans un processus à part (crochet d'import), sur un faux
service local : aucun appel en ligne."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from faux_service import FauxService, reglages_faux

RACINE = Path(__file__).resolve().parent.parent

# Interdit l'import des bibliothèques de la classe B, puis lance `ia` avec les arguments donnés ; à la fin, écrit
# sur la sortie d'erreur la liste des modules interdits qui auraient été chargés (aucun attendu).
CODE = r"""
import sys
INTERDITS = ("torch", "gliner2", "transformers")
class Bloqueur:
    def find_spec(self, nom, chemin=None, cible=None):
        if nom.split(".")[0] in INTERDITS:
            raise ImportError("installation légère : " + nom + " absent")
        return None
sys.meta_path.insert(0, Bloqueur())
from ia.__main__ import principal
code = principal(sys.argv[1:])
charges = sorted(m for m in sys.modules if m.split(".")[0] in INTERDITS)
print("CHARGES=" + ",".join(charges), file=sys.stderr)
sys.exit(code)
"""


@pytest.fixture
def faux():
    s = FauxService()
    yield s
    s.arreter()


def lancer(tmp_path, faux, *argv):
    reglages = reglages_faux(tmp_path, faux.adresse)
    env = dict(os.environ, PYTHONPATH=str(RACINE), IA_PRIVE=str(tmp_path / "prive"), IA_REGLAGES=str(reglages),
               HF_HUB_OFFLINE="1", NO_PROXY="127.0.0.1,localhost", PYTHONUTF8="1")
    env.pop("IA_LIGNE_CMD", None)
    return subprocess.run([sys.executable, "-c", CODE, *argv], env=env, cwd=RACINE, capture_output=True,
                          encoding="utf-8", timeout=120)


def test_classe_A_sans_bibliotheques_de_la_classe_B(tmp_path, faux):
    p = lancer(tmp_path, faux, "demander", "--classe", "A", "--consigne", "jeton-leger")
    assert p.returncode == 0, p.stderr
    assert "CHARGES=\n" in p.stderr or p.stderr.rstrip().endswith("CHARGES="), p.stderr
    assert faux.recus, "le faux service n'a rien reçu"


def test_classe_B_refusee_proprement_sans_envoi(tmp_path, faux):
    p = lancer(tmp_path, faux, "demander", "--classe", "B", "--consigne", "Résume.", "--texte", "Paul Durand vient.")
    assert p.returncode == 3, p.stderr
    assert "installation légère" in p.stderr
    assert not faux.recus   # rien n'est parti
    ligne = json.loads((tmp_path / "prive" / "journal.jsonl").read_text(encoding="utf-8").splitlines()[-1])
    assert ligne["code"] == 3


def test_requirements_separes():
    base = (RACINE / "requirements.txt").read_text(encoding="utf-8").lower()
    b = (RACINE / "requirements-classe-b.txt").read_text(encoding="utf-8").lower()
    for nom in ("gliner2", "transformers", "torch"):
        assert not [l for l in base.splitlines() if l.strip().startswith(nom)], nom
    assert "-r requirements.txt" in b and "gliner2" in b and "transformers" in b
