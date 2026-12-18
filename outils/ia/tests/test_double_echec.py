"""`regarder --double` quand la seconde lecture échoue : passage par le journal, puis ligne de commande
de bout en bout. Sans réseau : requêtes simulées, ou faux service local sur 127.0.0.1 (boucle locale du PC)."""
import json
import os
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from ia import ErreurRequete, clients
from ia.__main__ import principal
from tests.test_correctifs_video import L1
from tests.test_videos import FausseAPI

RACINE = Path(__file__).resolve().parent.parent


def video(dossier):
    """Petite vidéo factice (le service est simulé : seul l'envoi compte, pas l'image)."""
    v = dossier / "essai.mp4"
    v.write_bytes(b"\x00\x00\x00\x18ftypmp42" + bytes(256))
    return v


def reglages_toml(adresse):
    return f"""
[fournisseurs.g]
format = "gemini"
adresse = "{adresse}"
cle = ""
remise_a_zero = "UTC"
classes = ["A"]
politique_verifiee = "2026-12-17"

[modeles.v1]
fournisseur = "g"
id = "v1"
capacites = ["texte", "video"]
par_jour = 0
par_minute = 0

[modeles.v2]
fournisseur = "g"
id = "v2"
capacites = ["texte", "video"]
par_jour = 0
par_minute = 0

[taches]
regarder = ["v1", "v2"]
"""


def verifier_journal(prive):
    lignes = [json.loads(l) for l in (prive / "journal.jsonl").read_text(encoding="utf-8").splitlines()]
    assert len(lignes) == 1
    j = lignes[0]
    assert j["statut"] == "ok" and j["code"] == 0 and j["tache"] == "regarder"
    assert j["modele"] == "v1" and j["service"] == "g"          # pas de « aucun » cherché dans les réglages
    assert any(b.startswith("v2 : ") for b in j["bascules"])    # l'échec de la 2e lecture reste tracé


def test_double_seconde_lecture_echoue_journal(tmp_path, monkeypatch, capsys):
    (tmp_path / "services.toml").write_text(reglages_toml("https://faux/v1beta"), encoding="utf-8")
    monkeypatch.setenv("IA_REGLAGES", str(tmp_path / "services.toml"))
    monkeypatch.setenv("IA_PRIVE", str(tmp_path))
    monkeypatch.setattr(clients, "_requete", FausseAPI([L1, ErreurRequete("400 refus")]))
    assert principal(["regarder", "--classe", "A", "--entree", str(video(tmp_path)), "--double", "--consigne", "décris"]) == 0
    sortie = capsys.readouterr().out
    assert "## Concordantes (0)" in sortie and "## À confirmer (7)" in sortie and "2e lecture impossible" in sortie
    assert "« absente »" in sortie
    verifier_journal(tmp_path)


class _FauxGemini(BaseHTTPRequestHandler):
    def do_POST(self):
        self.rfile.read(int(self.headers.get("Content-Length", 0)))
        if "/models/v1:generateContent" in self.path:
            code, corps = 200, {"candidates": [{"content": {"parts": [{"text": L1}]}}], "usageMetadata": {}}
        else:
            code, corps = 400, {"error": {"message": "refus simulé"}}
        donnees = json.dumps(corps).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(donnees)))
        self.end_headers()
        self.wfile.write(donnees)

    def log_message(self, *a):
        pass


def test_double_seconde_lecture_echoue_ligne_de_commande(tmp_path):
    serveur = HTTPServer(("127.0.0.1", 0), _FauxGemini)
    threading.Thread(target=serveur.serve_forever, daemon=True).start()
    try:
        adresse = f"http://127.0.0.1:{serveur.server_address[1]}/v1beta"
        (tmp_path / "services.toml").write_text(reglages_toml(adresse), encoding="utf-8")
        env = dict(os.environ, IA_REGLAGES=str(tmp_path / "services.toml"), IA_PRIVE=str(tmp_path),
                   PYTHONPATH=str(RACINE), HF_HUB_OFFLINE="1")
        env.pop("IA_LIGNE_CMD", None)
        p = subprocess.run([sys.executable, "-m", "ia", "regarder", "--classe", "A", "--entree", str(video(tmp_path)),
                            "--double", "--consigne", "décris"], cwd=RACINE, env=env, capture_output=True,
                           encoding="utf-8", timeout=120)
    finally:
        serveur.shutdown()
    assert p.returncode == 0, p.stderr
    assert "## Concordantes (0)" in p.stdout and "## À confirmer (7)" in p.stdout
    assert "2e lecture impossible" in p.stdout and "Traceback" not in p.stderr
    verifier_journal(tmp_path)
