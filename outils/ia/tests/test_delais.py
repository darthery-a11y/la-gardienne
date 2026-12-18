"""Délai maximum des appels réseau : un appel bloqué plus de 10 minutes.

Serveurs locaux (127.0.0.1) : un qui répond au compte-gouttes, un qui ne répond jamais. Aucun appel réel.
"""
import http.server
import socket
import threading
import time

import pytest

from ia import DelaiDepasse, ErreurServeur, clients
from ia import controle_image as ci
from ia.__main__ import motif_court
from ia.compteurs import Compteurs
from ia.routage import executer
from test_controle_image import CONSIGNE, ctx, gemini, png  # noqa: F401  (fixtures)
from test_medias import poser
from test_routage import ORDRE, Faux, reglages


class GoutteAGoutte(http.server.BaseHTTPRequestHandler):
    """Répond 200, puis envoie un octet toutes les 0,1 s pendant 5 s : chaque lecture tient sous le délai d'urllib."""

    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Length", "50")
        self.end_headers()
        try:
            for _ in range(50):
                self.wfile.write(b" ")
                self.wfile.flush()
                time.sleep(0.1)
        except OSError:
            pass

    def log_message(self, *a):
        pass


@pytest.fixture
def goutte():
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), GoutteAGoutte)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}/"
    srv.shutdown()


@pytest.fixture
def muet():
    """Accepte la connexion et ne répond jamais."""
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    s.listen(5)
    yield f"http://127.0.0.1:{s.getsockname()[1]}/"
    s.close()


def test_delai_total_meme_si_le_service_repond_au_compte_gouttes(goutte):
    debut = time.monotonic()
    with pytest.raises(DelaiDepasse, match="délai dépassé"):
        clients._requete(goutte, delai=1)
    assert time.monotonic() - debut < 2.5   # sans délai total : 5 s


def test_delai_si_le_service_ne_repond_jamais(muet):
    debut = time.monotonic()
    with pytest.raises(DelaiDepasse):
        clients._requete(muet, delai=0.5)
    assert time.monotonic() - debut < 2


def test_delai_depasse_est_une_erreur_serveur():
    assert issubclass(DelaiDepasse, ErreurServeur)   # les appelants qui attrapent ErreurServeur l'attrapent aussi


def test_delai_depasse_bascule_sans_reprise_avec_raison():
    faux = Faux(un=[DelaiDepasse("délai dépassé (120 s)")])
    _, t = executer(reglages(), Compteurs(":memory:"), ORDRE, "A", faux, dormir=lambda s: None)
    assert faux.appels == ["un", "deux"] and t.modele == "deux"
    assert t.bascules == [("un", "délai dépassé (120 s)")]


def test_analyse_d_image_delai_120_s_puis_service_suivant(ctx, png, monkeypatch):  # noqa: F811
    api = poser(monkeypatch, [DelaiDepasse("délai dépassé (120 s)"), gemini({"defauts": []})])
    delais = []
    vrai_texte = clients.texte
    monkeypatch.setattr(clients, "texte", lambda *a, **k: delais.append(k.get("delai")) or vrai_texte(*a, **k))
    r = ci.controle_image(ctx, png, CONSIGNE)
    assert delais == [ci.DELAI_ANALYSE, ci.DELAI_ANALYSE] and ci.DELAI_ANALYSE == 120
    assert len(api.requetes) == 2 and r.trajets[0].modele == "flash"
    assert r.trajets[0].bascules == [("lite", "délai dépassé (120 s)")]
    assert motif_court("délai dépassé (120 s)") == "délai dépassé (120 s)"   # raison gardée telle quelle au journal
