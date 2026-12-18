"""Faux service au format OpenAI, sur 127.0.0.1 (aucun accès au réseau), pour les tests d'usage simultané.

Il renvoie « ECHO:<message reçu> » ; si le message contient LONG, la réponse dépasse sortie_max.
Il garde chaque message reçu, pour vérifier qu'aucun nom masqué n'est parti."""
import datetime as dt
import json
import random
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


class FauxService:
    def __init__(self):
        self.verrou = threading.Lock()
        self.appels = {}      # id du modèle -> nombre d'appels
        self.recus = []       # messages reçus
        service = self

        class Gestionnaire(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                corps = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                message = corps["messages"][-1]["content"]
                with service.verrou:
                    service.appels[corps["model"]] = service.appels.get(corps["model"], 0) + 1
                    service.recus.append(message)
                time.sleep(random.uniform(0.05, 0.4))   # réponses dans le désordre
                texte = "ECHO:" + message + (" " + "x" * 3000 if "LONG" in message else "")
                donnees = json.dumps({"choices": [{"message": {"content": texte}}],
                                      "usage": {"prompt_tokens": 1, "completion_tokens": 1}}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(donnees)))
                self.end_headers()
                self.wfile.write(donnees)

        self.serveur = ThreadingHTTPServer(("127.0.0.1", 0), Gestionnaire)
        self.adresse = f"http://127.0.0.1:{self.serveur.server_address[1]}/v1"
        threading.Thread(target=self.serveur.serve_forever, daemon=True).start()

    def arreter(self):
        self.serveur.shutdown()
        self.serveur.server_close()


def reglages_faux(dossier: Path, adresse: str, quota_1: int = 5) -> Path:
    """services.toml de test : deux faux modèles, le premier limité à `quota_1` appels par jour."""
    aujourd_hui = dt.date.today().isoformat()
    modele = ('fournisseur = "faux"\nid = "{id}"\nfamille = "{id}"\ncapacites = ["texte"]\ncontexte = 100000\n'
              'par_minute = 0\npar_jour = {q}\ntokens_minute = 0\n')
    t = f"""[general]
classe_B_ouverte = true
sortie_max = 2000
fraicheur_jours = 90
seuil_detection = 0.3

[fournisseurs.faux]
format = "openai"
adresse = "{adresse}"
cle = ""
remise_a_zero = "UTC"
classes = ["A", "B"]
politique_verifiee = "{aujourd_hui}"

[modeles.faux-1]
{modele.format(id="m1", q=quota_1)}
[modeles.faux-2]
{modele.format(id="m2", q=0)}
[taches]
demander = ["faux-1", "faux-2"]
classer = ["faux-1", "faux-2"]
contredire_1 = ["faux-1"]
contredire_2 = ["faux-2"]
contredire_secours = []
"""
    chemin = dossier / "services-faux.toml"
    chemin.write_text(t, encoding="utf-8")
    return chemin
