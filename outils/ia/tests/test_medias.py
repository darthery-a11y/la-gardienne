"""`ia image` et `ia voix` (lot C2), sans appel réel : les requêtes HTTP sont simulées."""
import base64
import io
import json
import wave

import pytest
from PIL import Image

from ia import AucunService, EntreeInvalide, ErreurRequete, ErreurServeur, Quota, clients, medias
from ia.__main__ import principal
from ia.compteurs import Compteurs
from ia.reglages import Reglages
from ia.taches import Contexte


def reglages():
    cf = {"format": "openai", "adresse": "https://faux/v1", "adresse_run": "https://faux/run", "cle": "",
          "remise_a_zero": "UTC", "classes": ["A", "B"], "politique_verifiee": "2026-12-17"}
    g = {"format": "gemini", "adresse": "https://faux/v1beta", "cle": "", "remise_a_zero": "America/Los_Angeles",
         "classes": ["A", "B"], "politique_verifiee": "2026-12-17"}
    v = {"fournisseur": "g", "capacites": ["voix"], "par_jour": 10, "par_minute": 0}
    return Reglages({"fournisseurs": {"cf": cf, "g": g}, "modeles": {
        "flux": {"fournisseur": "cf", "id": "@cf/flux", "capacites": ["image"], "par_jour": 0, "par_minute": 0},
        "tts-neuf": dict(v, id="tts-neuf", voix_etendues=True),
        "tts-ancien": dict(v, id="tts-ancien", voix_format="prebuilt")},
        "taches": {"image": ["flux"], "voix": ["tts-neuf", "tts-ancien"]}})


@pytest.fixture
def ctx():
    return Contexte(reglages(), Compteurs(":memory:"))


def jpeg(l=1024, h=1024):
    t = io.BytesIO()
    Image.new("RGB", (l, h), (200, 30, 30)).save(t, "JPEG")
    return base64.b64encode(t.getvalue()).decode()


def pcm(secondes, freq=24000):
    return b"\x00\x01" * int(secondes * freq)


def wav(secondes):
    return medias._wav_depuis_pcm(pcm(secondes))


class FausseAPI:
    """Par appel : dict rendu, ou exception levée. Garde (url, corps) de chaque requête."""

    def __init__(self, reponses):
        self.reponses = list(reponses)
        self.requetes = []

    def __call__(self, url, corps=None, entetes=None, methode=None, delai=180, brut=False):
        self.requetes.append((url, corps))
        r = self.reponses.pop(0)
        if isinstance(r, Exception):
            raise r
        return r


def poser(monkeypatch, reponses):
    api = FausseAPI(reponses)
    monkeypatch.setattr(clients, "_requete", api)
    return api


# ------------------------------------------------------------------ image

@pytest.mark.parametrize("format_,taille", [("9:16", (576, 1024)), ("16:9", (1024, 576)), ("1:1", (1024, 1024)),
                                            ("4:5", (819, 1024))])
def test_image_formats(ctx, tmp_path, monkeypatch, format_, taille):
    api = poser(monkeypatch, [{"result": {"image": jpeg()}, "success": True}])
    r = medias.image(ctx, "a red fox in snow", tmp_path / "i.png", format_)
    img = Image.open(tmp_path / "i.png")
    assert img.format == "PNG" and img.size == taille
    assert api.requetes[0][0] == "https://faux/run/@cf/flux"
    assert api.requetes[0][1] == {"prompt": "a red fox in snow", "steps": 4}
    assert r.mesures["unites_cf"] == 172.8 and "172.8 unités" in r.texte


def test_image_agrandie_sans_graine(ctx, tmp_path, monkeypatch):
    api = poser(monkeypatch, [{"result": {"image": jpeg()}}])
    medias.image(ctx, "x", tmp_path / "i.png", "9:16", agrandir=True, pas=2)
    assert Image.open(tmp_path / "i.png").size == (1080, 1920)
    assert api.requetes[0][1] == {"prompt": "x", "steps": 2}   # Cloudflare refuse « seed »


def test_image_jamais_ecrasee(ctx, tmp_path, monkeypatch):
    poser(monkeypatch, [{"result": {"image": jpeg()}}] * 2)
    medias.image(ctx, "x", tmp_path / "i.png")
    r = medias.image(ctx, "x", tmp_path / "i.png")
    assert (tmp_path / "i-2.png").exists() and "i-2.png" in r.texte


@pytest.mark.parametrize("erreur", [Quota("429 trop", None),
                                    ErreurRequete('400 {"errors":[{"code":4006,"message":"you have used up your '
                                                  'daily free allocation of 10,000 neurons"}]}')])
def test_image_quota_message_clair(ctx, tmp_path, monkeypatch, erreur):
    poser(monkeypatch, [erreur])
    with pytest.raises(AucunService) as e:
        medias.image(ctx, "x", tmp_path / "i.png")
    assert "quota d'images épuisé" in str(e.value) and "10 000" in str(e.value)
    assert ctx.cpt.pause("flux", __import__("time").time())   # en pause jusqu'à minuit UTC
    assert not (tmp_path / "i.png").exists()


def test_image_reponse_non_image(ctx, tmp_path, monkeypatch):
    poser(monkeypatch, [{"result": {"image": base64.b64encode(b"pas une image").decode()}}])
    with pytest.raises(ErreurServeur):
        medias.image(ctx, "x", tmp_path / "i.png")


def test_image_entrees_refusees(ctx, tmp_path):
    for kw in ({"consigne": " "}, {"consigne": "x" * 2049}, {"consigne": "x", "format_": "3:2"},
               {"consigne": "x", "pas": 9}):
        with pytest.raises(EntreeInvalide):
            medias.image(ctx, sortie=tmp_path / "i.png", **kw)


def test_cout_image():
    assert medias.cout_image(1024, 1024, 4) == 172.8   # mesuré : en-tête cf-ai-neurons 172.80
    assert medias.cout_image(1024, 1024, 2) == 96.0    # mesuré : 96.00
    assert medias.cout_image(1024, 1024, 8) == 326.4
    assert medias.cout_image(600, 512, 1) == 28.8


# ------------------------------------------------------------------ voix

def reponse_audio(donnees, mime):
    return {"candidates": [{"content": {"parts": [{"inlineData": {"mimeType": mime,
                                                                   "data": base64.b64encode(donnees).decode()}}]}}]}


def test_voix_modele_neuf_wav(ctx, tmp_path, monkeypatch):
    api = poser(monkeypatch, [reponse_audio(wav(2.0), "audio/wav")])
    r = medias.voix(ctx, "Bonjour à tous.", tmp_path / "v.wav", "Charon", "calme")
    with wave.open(str(tmp_path / "v.wav")) as w:
        assert w.getnframes() / w.getframerate() == pytest.approx(2.0)
    url, corps = api.requetes[0]
    assert url.endswith("/models/tts-neuf:generateContent")
    assert corps["generationConfig"]["speechConfig"]["voiceConfig"] == {"voice": "Charon"}
    assert corps["contents"][0]["parts"][0] == {"text": "Bonjour à tous.", "speech_metadata": {"style": "calme"}}
    assert r.mesures == {"voix": "Charon", "duree_audio": 2.0}


def test_voix_bascule_quota_vers_ancien_modele_pcm(ctx, tmp_path, monkeypatch):
    api = poser(monkeypatch, [Quota("429 PerDay", None), reponse_audio(pcm(1.5), "audio/L16;codec=pcm;rate=24000")])
    r = medias.voix(ctx, "Salut.", tmp_path / "v.wav")
    assert r.trajets[0].modele == "tts-ancien" and r.trajets[0].bascules[0][0] == "tts-neuf"
    corps = api.requetes[1][1]
    assert corps["generationConfig"]["speechConfig"]["voiceConfig"] == {"prebuiltVoiceConfig": {"voiceName": "Kore"}}
    assert medias.duree_wav((tmp_path / "v.wav").read_bytes()) == pytest.approx(1.5)


def test_voix_tous_quotas_epuises(ctx, tmp_path, monkeypatch):
    poser(monkeypatch, [Quota("429", None), Quota("429", None)])
    with pytest.raises(AucunService) as e:
        medias.voix(ctx, "Salut.", tmp_path / "v.wav")
    assert "quota de voix épuisé" in str(e.value) and "--local" in str(e.value)


def test_voix_compteur_local_10_par_jour(ctx, tmp_path, monkeypatch):
    poser(monkeypatch, [reponse_audio(wav(0.5), "audio/wav")] * 11)
    for _ in range(11):
        r = medias.voix(ctx, "Salut.", tmp_path / "v.wav")
    assert r.trajets[0].modele == "tts-ancien"   # la 11e passe au modèle suivant sans appel refusé


def test_voix_etendue_seulement_modeles_neufs(ctx, tmp_path, monkeypatch):
    poser(monkeypatch, [Quota("429", None)])
    with pytest.raises(AucunService) as e:
        medias.voix(ctx, "Salut.", tmp_path / "v.wav", "voice_abc123")
    assert "tts-ancien" not in str(e.value)


def test_voix_locale_non_disponible(ctx):
    with pytest.raises(medias.AucunServiceLocal) as e:
        medias.voix(ctx, "x", local=True)
    assert "non disponible" in str(e.value) and e.value.code == 4


def test_voix_entrees_refusees(ctx, tmp_path):
    for t in ("", "x" * (medias.TEXTE_MAX + 1)):
        with pytest.raises(EntreeInvalide):
            medias.voix(ctx, t, tmp_path / "v.wav")


def test_voix_reponse_sans_audio(ctx, tmp_path, monkeypatch):
    poser(monkeypatch, [{"candidates": [{"content": {"parts": [{"text": "non"}]}}]}] * 2)
    with pytest.raises(AucunService):
        medias.voix(ctx, "Salut.", tmp_path / "v.wav")


def test_liste_voix_sans_service(monkeypatch):
    poser(monkeypatch, [ErreurServeur("réseau")])
    t = medias.liste_voix(reglages())
    assert "Kore" in t and "Sulafat" in t and "non obtenue" in t


def test_liste_voix_bibliotheque(monkeypatch):
    poser(monkeypatch, [{"voices": [{"id": "voice_fr1", "display_name": "Narratrice", "gender": "female"}]}])
    reg = reglages()
    reg.fournisseurs["google"] = reg.fournisseurs["g"]
    assert "voice_fr1 : Narratrice ; female" in medias.liste_voix(reg)


# ------------------------------------------------------------------ ligne de commande

@pytest.fixture
def prive(tmp_path, monkeypatch):
    monkeypatch.setenv("IA_PRIVE", str(tmp_path))
    return tmp_path


def test_cli_classes_refusees(prive, capsys):
    assert principal(["image", "--classe", "B", "--consigne", "x"]) == 3
    assert principal(["voix", "--classe", "C", "--texte", "x"]) == 3
    assert principal(["image", "--consigne", "x"]) == 3


def test_cli_voix_locale(prive, capsys):
    assert principal(["voix", "--classe", "A", "--texte", "x", "--local"]) == 4
    assert "non disponible" in capsys.readouterr().err


def test_cli_image_fichier_et_journal(prive, capsys, monkeypatch):
    poser(monkeypatch, [{"result": {"image": jpeg()}}])
    monkeypatch.setattr(clients, "_entetes", lambda f: {})   # aucune clé lue
    sortie = prive / "out.png"
    assert principal(["image", "--classe", "A", "--consigne", "secret prompt", "--sortie", str(sortie)]) == 0
    assert Image.open(sortie).size == (576, 1024)
    out = capsys.readouterr().out
    assert "cf-flux-schnell" in out
    journal = (prive / "journal.jsonl").read_text(encoding="utf-8")
    assert "secret prompt" not in journal and json.loads(journal.splitlines()[-1])["hauteur"] == 1024
