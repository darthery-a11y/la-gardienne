"""`lire-page` : pages d'erreur, de blocage ou vides détectées avant tout appel au modèle (hors ligne)."""
import pytest

from ia import ENTREE_INVALIDE, ErreurRequete, ErreurServeur, taches
from ia.taches import PageErreur, page_erreur, telecharger_page

NORMALE = ("Le lac Léman est un lac alpin situé entre la Suisse et la France. " * 20).strip()
LONGUE_AVEC_MOT = NORMALE * 3 + " Ce formulaire est protégé par un captcha. " + NORMALE * 3


@pytest.mark.parametrize("texte, statut, attendu", [
    ("", None, "trop court"),
    ("   \n  ", None, "trop court"),
    ("Title: x\nURL Source: https://x\nMarkdown Content:\nBonjour", None, "trop court"),
    (NORMALE, 403, "HTTP 403"),
    ("Title: \nWarning: Target URL returned error 403: Forbidden\n" + NORMALE, None, "HTTP 403"),
    ("# 403 Forbidden\nYou don't have permission to access this resource. " + "x " * 120, None, "403 forbidden"),
    ("Access Denied. Reference #18.abc " + "nginx " * 50, None, "access denied"),
    ("Just a moment... Enable JavaScript and cookies to continue " + "cf " * 80, None, "just a moment"),
    ("Merci de confirmer que vous n'êtes pas un robot : captcha " + "z " * 100, None, "captcha"),
    ("Erreur 404 - page introuvable. Retour à l'accueil. " + "y " * 100, None, "introuvable"),
])
def test_pages_d_erreur(texte, statut, attendu):
    motif = page_erreur(texte, statut)
    assert motif and attendu.lower() in motif.lower()


@pytest.mark.parametrize("texte", [NORMALE, LONGUE_AVEC_MOT, "Article sur le code 404 des serveurs web. " * 10])
def test_pages_normales(texte):
    assert page_erreur(texte, 200) is None


class Faux:
    """Remplace clients._requete : réponse du site direct puis de Jina Reader."""

    def __init__(self, direct, jina):
        self.direct, self.jina, self.appels = direct, jina, []

    def __call__(self, url, corps, entetes, delai=60, brut=False):
        r = self.jina if url.startswith("https://r.jina.ai/") else self.direct
        self.appels.append(url)
        if isinstance(r, Exception):
            raise r
        return r


def test_403_partout_code_6(monkeypatch):
    monkeypatch.setattr(taches.clients, "_requete",
                        Faux(ErreurRequete("403 Forbidden"),
                             (200, {}, b"Title: \nWarning: Target URL returned error 403: Forbidden\n")))
    with pytest.raises(PageErreur) as e:
        telecharger_page("https://exemple.invalid/p")
    assert e.value.code == ENTREE_INVALIDE
    assert "code HTTP 403" in str(e.value) and "Rien n'a été envoyé" in str(e.value)


def test_direct_bloque_jina_reussit(monkeypatch):
    monkeypatch.setattr(taches.clients, "_requete",
                        Faux(ErreurRequete("403 Forbidden"), (200, {}, NORMALE.encode("utf-8"))))
    texte, outil = telecharger_page("https://exemple.invalid/p")
    assert outil == "jina" and texte == NORMALE


def test_captcha_direct_puis_jina_en_panne(monkeypatch):
    html = b"<html><body><h1>Are you a robot?</h1><p>Please complete the captcha.</p>" + b"<p>.</p>" * 300 + \
           b"<p>" + b"filler text " * 30 + b"</p></body></html>"
    monkeypatch.setattr(taches.clients, "_requete",
                        Faux((200, {"Content-Type": "text/html"}, html), ErreurServeur("503 x")))
    with pytest.raises(PageErreur, match="captcha|robot"):
        telecharger_page("https://exemple.invalid/p")


def test_page_fournie_vide_sans_appel_au_modele(monkeypatch):
    def interdit(*a, **k):
        raise AssertionError("le modèle ne doit pas être appelé")

    monkeypatch.setattr(taches, "executer", interdit)
    with pytest.raises(PageErreur):
        taches.lire_page(taches.Contexte(None, None), "https://x", "q", page_texte="Access denied")


def test_cli_code_6_et_journal(monkeypatch, tmp_path, capsys):
    import json
    from ia.__main__ import principal
    monkeypatch.setenv("IA_PRIVE", str(tmp_path))
    monkeypatch.setattr(taches.clients, "_requete", Faux(ErreurRequete("404 Not Found"), ErreurRequete("422 x")))
    assert principal(["lire-page", "--classe", "A", "--url", "https://exemple.invalid/p", "--question", "q"]) == 6
    assert "page d'erreur" in capsys.readouterr().err
    assert json.loads((tmp_path / "journal.jsonl").read_text(encoding="utf-8"))["statut"] == "entree"
