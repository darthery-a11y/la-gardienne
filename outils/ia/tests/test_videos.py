"""Vidéos : envoi par l'API Files au-delà de la limite en ligne, suppression après usage, liens YouTube.
Sans appel réel : les requêtes HTTP sont simulées."""
import pytest

from ia import ErreurServeur, clients, taches
from ia.compteurs import Compteurs
from ia.reglages import Reglages


def reglages():
    f = {"format": "gemini", "adresse": "https://faux/v1beta", "cle": "", "remise_a_zero": "UTC", "classes": ["A"],
         "politique_verifiee": "2026-12-17"}
    m = {"fournisseur": "g", "capacites": ["texte", "video"], "par_jour": 0, "par_minute": 0}
    return Reglages({"fournisseurs": {"g": f}, "modeles": {"v1": dict(m, id="v1"), "v2": dict(m, id="v2")},
                     "taches": {"regarder": ["v1", "v2"]}})


class FausseAPI:
    """Imite l'envoi en deux temps, la génération et la suppression ; garde la trace des requêtes."""

    def __init__(self, generations):
        self.generations = list(generations)   # par appel : texte rendu, ou exception levée
        self.requetes = []
        self.n = 0

    def __call__(self, url, corps=None, entetes=None, methode=None, delai=180, brut=False):
        if url.endswith("/upload/v1beta/files"):
            self.requetes.append(("ouverture", None))
            return 200, {"X-Goog-Upload-URL": "https://faux/envoi/1"}, b""
        if url == "https://faux/envoi/1":
            taille = len(corps.read())     # le contenu arrive en flux (fichier ouvert), pas en mémoire
            self.n += 1
            self.requetes.append(("contenu", taille))
            return {"file": {"name": f"files/f{self.n}", "uri": f"https://faux/files/f{self.n}", "state": "ACTIVE"}}
        if methode == "DELETE":
            self.requetes.append(("suppression", url.rsplit("/", 1)[1]))
            return {}
        if ":generateContent" in url:
            parties = corps["contents"][0]["parts"]
            self.requetes.append(("generation", parties[0]))
            r = self.generations.pop(0)
            if isinstance(r, Exception):
                raise r
            return {"candidates": [{"content": {"parts": [{"text": r}]}}], "usageMetadata": {}}
        raise AssertionError(url)


@pytest.fixture
def grosse_video(tmp_path, monkeypatch):
    monkeypatch.setattr(clients, "EN_LIGNE_MAX", 1000)   # seuil abaissé : pas besoin d'un vrai fichier de plus de 14 Mo
    p = tmp_path / "film.mp4"
    p.write_bytes(b"\x00" * 5000)
    return p


def ctx():
    return taches.Contexte(reglages(), Compteurs(":memory:"))


def test_petite_video_en_ligne(tmp_path, monkeypatch):
    api = FausseAPI(["une scène"])
    monkeypatch.setattr(clients, "_requete", api)
    p = tmp_path / "court.mp4"
    p.write_bytes(b"\x00" * 100)
    r = taches.regarder(ctx(), str(p), "décris")
    assert r.texte == "une scène" and [q[0] for q in api.requetes] == ["generation"]
    assert "inline_data" in api.requetes[0][1] and "fichiers_envoyes" not in r.mesures


def test_grosse_video_envoyee_puis_supprimee(grosse_video, monkeypatch):
    api = FausseAPI(["une scène"])
    monkeypatch.setattr(clients, "_requete", api)
    r = taches.regarder(ctx(), str(grosse_video), "décris")
    assert [q[0] for q in api.requetes] == ["ouverture", "contenu", "generation", "suppression"]
    assert api.requetes[1][1] == 5000 and api.requetes[3][1] == "f1"
    assert api.requetes[2][1]["file_data"]["file_uri"] == "https://faux/files/f1"
    assert r.mesures["fichiers_envoyes"] == 1 and r.mesures["fichiers_supprimes"] == 1


def test_envoi_unique_malgre_la_bascule(grosse_video, monkeypatch):
    api = FausseAPI([ErreurServeur("503"), ErreurServeur("503"), "vu par v2"])
    monkeypatch.setattr(clients, "_requete", api)
    monkeypatch.setattr("time.sleep", lambda s: None)
    r = taches.regarder(ctx(), str(grosse_video), "décris")
    genre = [q[0] for q in api.requetes]
    assert r.texte == "vu par v2" and genre.count("contenu") == 1 and genre[-1] == "suppression"


def test_suppression_meme_en_cas_d_echec(grosse_video, monkeypatch):
    from ia import AucunService
    api = FausseAPI([ErreurServeur("503")] * 4)
    monkeypatch.setattr(clients, "_requete", api)
    monkeypatch.setattr("time.sleep", lambda s: None)
    with pytest.raises(AucunService):
        taches.regarder(ctx(), str(grosse_video), "décris")
    assert api.requetes[-1] == ("suppression", "f1")


def test_lien_youtube_tel_quel(monkeypatch):
    api = FausseAPI(["un lapin"])
    monkeypatch.setattr(clients, "_requete", api)
    for lien in ("https://www.youtube.com/watch?v=aqz-KE-bpKQ", "https://youtu.be/aqz-KE-bpKQ"):
        api.generations = ["un lapin"]
        taches.regarder(ctx(), lien, "décris")
        assert api.requetes[-1][1] == {"file_data": {"file_uri": lien}}   # sans type, comme la documentation
    assert "contenu" not in [q[0] for q in api.requetes]
