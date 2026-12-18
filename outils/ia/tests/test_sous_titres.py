"""Lot C3 : sous-titres et contrôle de la voix, sur de fausses transcriptions (aucun appel réseau)."""
import json

import pytest

from ia import AucunService, ErreurRequete, clients
from ia import sous_titres as st
from ia.__main__ import principal
from ia.compteurs import Compteurs
from ia.reglages import charger
from ia.taches import Contexte


def mots(*triplets):
    return [st.Mot(t, d, f) for t, d, f in triplets]


def suite(texte, debut=0.0, pas=0.4):
    """Fausse transcription Whisper : un mot toutes les `pas` secondes, sans ponctuation (comme Groq)."""
    return [st.Mot(w.strip(".,;:!?"), debut + i * pas, debut + i * pas + pas * 0.8) for i, w in enumerate(texte.split())]


# ------------------------------------------------------------------ comparaison tolérante

@pytest.mark.parametrize("n, attendu", [
    (0, "zero"), (7, "sept"), (17, "dix sept"), (21, "vingt et un"), (71, "soixante et onze"),
    (80, "quatre vingt"), (81, "quatre vingt un"), (99, "quatre vingt dix neuf"), (100, "cent"),
    (200, "deux cent"), (301, "trois cent un"), (1000, "mille"), (2026, "deux mille vingt six"),
    (10000, "dix mille"), (1_500_000, "un million cinq cent mille")])
def test_en_lettres(n, attendu):
    assert " ".join(st.en_lettres(n)) == attendu


@pytest.mark.parametrize("a, b", [
    ("Vingt-et-un,", "21"), ("quatre-vingts", "80"), ("L'homme", "l'homme"), ("Été", "ete"),
    ("deux mille vingt-six.", "2026"), ("dix mille", "10000"), ("3,5", "trois virgule cinq"),
    ("1er", "premier"), ("deuxième", "2e"), ("cinquante pour cent", "50 %"), ("«Bonjour»", "bonjour")])
def test_jetons_equivalents(a, b):
    assert [j for w in a.split() for j in st.jetons(w)] == [j for w in b.split() for j in st.jetons(w)]


# ------------------------------------------------------------------ alignement et contrôle

SCRIPT = ("Le phare de Cordouan veille sur l'estuaire depuis 1611. Ses 301 marches mènent à la lanterne, "
          "à soixante-huit mètres du sol !")


def test_aucun_faux_ecart_ponctuation_nombres():
    # transcription : nombres en chiffres là où le script les écrit en lettres, et l'inverse, sans ponctuation
    entendu = suite("le phare de cordouan veille sur l'estuaire depuis seize cent onze ses trois cent un marches "
                    "mènent à la lanterne à 68 mètres du sol")
    horodates, ecarts = st.aligner(entendu, SCRIPT)
    assert ecarts == []
    assert " ".join(m.texte for m in horodates) == SCRIPT   # le texte affiché est celui du script


def test_trois_ecarts_detectes():
    script = "Le chat noir dort sur le grand tapis rouge du salon depuis ce matin."
    entendu = suite("le chat noir dort sous le tapis rouge du salon depuis ce bon matin")
    _, ecarts = st.aligner(entendu, script)
    types = sorted(e["type"] for e in ecarts)
    assert types == ["ajoute", "different", "manquant"]
    diff = next(e for e in ecarts if e["type"] == "different")
    assert diff["script"] == "sur" and diff["entendu"] == "sous" and diff["debut"] == pytest.approx(1.6)
    manq = next(e for e in ecarts if e["type"] == "manquant")
    assert manq["script"] == "grand" and 2.0 <= manq["debut"] <= 2.4
    ajout = next(e for e in ecarts if e["type"] == "ajoute")
    assert ajout["entendu"] == "bon" and ajout["debut"] == pytest.approx(4.8)
    rapport = st.rapport_ecarts(ecarts)
    assert "« sur »" in rapport and "00:00:01.60" in rapport


def test_rapport_sans_ponctuation_collee():
    ecarts = [{"type": "different", "script": "soir,", "entendu": "matin,", "debut": 2.3},
              {"type": "manquant", "script": "l'effet.", "entendu": None, "debut": 3.0}]
    rapport = st.rapport_ecarts(ecarts)
    assert "« soir » ; entendu « matin »" in rapport and "« l'effet » non entendu" in rapport


def test_heures_reprises_de_la_transcription():
    entendu = mots(("bonjour", 0.5, 0.9), ("à", 1.0, 1.1), ("tous", 1.2, 1.6))
    horodates, ecarts = st.aligner(entendu, "Bonjour à tous !")
    assert ecarts == []
    assert [(m.texte, m.debut, m.fin) for m in horodates] == [("Bonjour", 0.5, 0.9), ("à", 1.0, 1.1),
                                                              ("tous !", 1.2, 1.6)]


def test_milliers_separes_par_la_transcription():
    entendu = mots(("plus", 0.0, 0.3), ("de", 0.3, 0.5), ("10", 0.5, 0.8), ("000", 0.8, 1.2), ("visiteurs", 1.2, 1.9))
    horodates, ecarts = st.aligner(entendu, "Plus de dix mille visiteurs.")
    assert ecarts == []
    assert horodates[2].texte == "dix" and horodates[2].debut == 0.5 and horodates[3].fin == pytest.approx(1.2)


def test_mot_remplace_par_plusieurs():
    # « Cordouan » mal entendu en deux mots : un seul écart, heure couvrant les deux mots entendus
    entendu = mots(("le", 0.0, 0.2), ("phare", 0.2, 0.6), ("corde", 0.6, 0.9), ("ouanne", 0.9, 1.3))
    horodates, ecarts = st.aligner(entendu, "Le phare Cordouan")
    assert len(ecarts) == 1 and ecarts[0]["entendu"] == "corde ouanne"
    assert horodates[2].debut == 0.6 and horodates[2].fin == 1.3


# ------------------------------------------------------------------ découpage et formats

def test_decoupage_lignes_courtes():
    texte = "Ceci est une phrase assez longue pour être coupée en plusieurs lignes. Et voici la suivante."
    horodates, _ = st.aligner(suite(texte), texte)
    lignes = st.decouper(horodates, st.Reglage(mots=4, caracteres=24, duree=2.5))
    assert all(len(t.split()) <= 4 and len(t) <= 24 for _, _, t in lignes)
    assert any(t.endswith("lignes.") for _, _, t in lignes)          # coupure en fin de phrase
    assert all(a[1] <= b[0] for a, b in zip(lignes, lignes[1:]))     # aucun chevauchement
    assert all(f - d <= 2.5 + 0.5 for d, f, _ in lignes)


def test_decoupage_reglable():
    texte = "un deux trois quatre cinq six sept huit"
    l2 = st.decouper(suite(texte), st.Reglage(mots=2, caracteres=99, duree=99))
    assert [t for _, _, t in l2] == ["un deux", "trois quatre", "cinq six", "sept huit"]
    lc = st.decouper(suite(texte), st.Reglage(mots=99, caracteres=10, duree=99))
    assert all(len(t) <= 10 for _, _, t in lc)
    ld = st.decouper(suite(texte, pas=0.5), st.Reglage(mots=99, caracteres=99, duree=1.0))
    assert all(len(t.split()) <= 2 for _, _, t in ld)


def test_pause_force_nouvelle_ligne():
    m = mots(("Bonjour", 0.0, 0.4), ("Claire", 2.0, 2.4))
    assert len(st.decouper(m)) == 2


def test_srt_valide_et_ass():
    lignes = [(0.0, 1.234, "Bonjour à tous"), (1.5, 3661.5, "et {bienvenue}")]
    srt = st.en_srt(lignes)
    assert "00:00:01,234" in srt and "01:01:01,500" in srt
    assert st.lire_srt(srt) == [(0.0, 1.234, "Bonjour à tous"), (1.5, 3661.5, "et {bienvenue}")]
    ass = st.en_ass(lignes)
    assert "PlayResY: 1920" in ass and "Dialogue: 0,1:01:01.50," not in ass
    assert "Dialogue: 0,0:00:01.50,1:01:01.50,Default,,0,0,0,,et (bienvenue)" in ass
    with pytest.raises(ValueError):
        st.lire_srt("1\n00:00:02,000 --> 00:00:01,000\nà rebours\n")


# ------------------------------------------------------------------ client et tâches (faux service)

def test_mots_de_formats():
    assert clients._mots_de({"words": [{"word": "a", "start": 0, "end": 1}]}) == [("a", 0, 1)]
    assert clients._mots_de({"segments": [{"words": [{"word": " b", "start": 1, "end": 2}]}]}) == [(" b", 1, 2)]
    assert clients._mots_de({"segments": [{"text": "c", "start": 0, "end": 1}]}) == []


def test_requete_groq_demande_heure_par_mot(monkeypatch, tmp_path):
    vu = {}

    def api(url, corps, ent, delai=None):
        vu["url"], vu["corps"] = url, corps
        return {"text": "Bonjour.", "duration": 1.0, "words": [{"word": "Bonjour", "start": 0.1, "end": 0.6}]}
    monkeypatch.setattr(clients, "_requete", api)
    monkeypatch.setattr(clients, "_entetes", lambda f: {})
    audio = tmp_path / "a.wav"
    audio.write_bytes(b"RIFF0000")
    reg = charger()
    r = clients.transcrire_mots(reg.modele("groq-whisper-turbo"), audio)
    assert vu["url"].endswith("/audio/transcriptions")
    assert b'name="timestamp_granularities[]"\r\n\r\nword' in vu["corps"]
    assert b"verbose_json" in vu["corps"]
    assert r["mots"] == [("Bonjour", 0.1, 0.6)] and r["texte"] == "Bonjour."


def test_cloudflare_sans_heure_par_mot_le_dit(monkeypatch, tmp_path):
    monkeypatch.setattr(clients, "_requete", lambda *a, **k: {"result": {"text": "x", "segments": [{"text": "x"}]}})
    monkeypatch.setattr(clients, "_entetes", lambda f: {})
    audio = tmp_path / "a.wav"
    audio.write_bytes(b"RIFF0000")
    with pytest.raises(ErreurRequete, match="sans heure par mot"):
        clients.transcrire_mots(charger().modele("cf-whisper-turbo"), audio)


def faux_service(monkeypatch, texte):
    entendu = suite(texte)
    monkeypatch.setattr(st.clients, "transcrire_mots",
                        lambda m, c, l: {"mots": [(x.texte, x.debut, x.fin) for x in entendu], "texte": texte})


def test_tache_sous_titres(monkeypatch, tmp_path):
    texte = "Bonjour à tous. Aujourd'hui, nous visitons un phare !"
    faux_service(monkeypatch, texte)
    audio = tmp_path / "voix.wav"
    audio.write_bytes(b"RIFF0000")
    ctx = Contexte(charger(), Compteurs(":memory:"))
    r = st.sous_titres(ctx, audio, tmp_path / "voix", st.Reglage())
    srt = st.lire_srt((tmp_path / "voix.srt").read_text(encoding="utf-8"))
    assert srt[0][2] == "Bonjour à tous."      # ponctuation reprise du texte entier de la transcription
    assert (tmp_path / "voix.ass").is_file() and (tmp_path / "voix.mots.tsv").is_file()
    assert r.mesures["mots"] == 8
    st.sous_titres(ctx, audio, tmp_path / "voix", st.Reglage())   # jamais d'écrasement sans --sortie
    assert len(list(tmp_path.glob("voix*.srt"))) == 2


def test_sous_titres_avertit_si_renomme(monkeypatch, tmp_path, capsys):
    faux_service(monkeypatch, "Bonjour à tous.")
    audio = tmp_path / "voix.wav"
    audio.write_bytes(b"RIFF0000")
    ctx = Contexte(charger(), Compteurs(":memory:"))
    st.sous_titres(ctx, audio, tmp_path / "voix", st.Reglage())
    assert capsys.readouterr().err == ""                       # premier passage : rien à signaler
    st.sous_titres(ctx, audio, tmp_path / "voix", st.Reglage())
    err = capsys.readouterr().err
    for voulu, ecrit in (("voix.srt", "voix-2.srt"), ("voix.ass", "voix-2.ass"),
                         ("voix.mots.tsv", "voix.mots-2.tsv")):
        assert f"{voulu} existe déjà : écrit sous {ecrit} (--sortie pour remplacer)" in err
    st.sous_titres(ctx, audio, tmp_path / "voix", st.Reglage(), remplacer=True)
    assert capsys.readouterr().err == ""                       # --sortie : remplacement, sans avertissement


def test_tache_sous_titres_avec_script(monkeypatch, tmp_path):
    faux_service(monkeypatch, "bonjour a tous on visite 1 phare")
    audio = tmp_path / "v.wav"
    audio.write_bytes(b"RIFF0000")
    ctx = Contexte(charger(), Compteurs(":memory:"))
    st.sous_titres(ctx, audio, tmp_path / "v", st.Reglage(mots=3), "Bonjour à tous ! On visite un phare.")
    lignes = st.lire_srt((tmp_path / "v.srt").read_text(encoding="utf-8"))
    assert " ".join(t for _, _, t in lignes) == "Bonjour à tous ! On visite un phare."


def test_cli_controle_voix(monkeypatch, tmp_path, capsys):
    faux_service(monkeypatch, "le chat dort sous le tapis")
    audio = tmp_path / "v.wav"
    audio.write_bytes(b"RIFF0000")
    script = tmp_path / "s.txt"
    script.write_text("Le chat dort sur le tapis.", encoding="utf-8")
    reg = charger()
    reg.dossier_prive = tmp_path   # journal et compteurs de test hors du dossier privé réel
    monkeypatch.setattr("ia.__main__.charger", lambda: reg)
    code = principal(["controle-voix", "--classe", "A", "--audio", str(audio), "--script", str(script)])
    sortie, err = capsys.readouterr()
    assert code == 0, err and "1 écart" in sortie and "« sur »" in sortie and "« sous »" in sortie


def test_cli_refuse_classe_c(capsys):
    assert principal(["sous-titres", "--classe", "C", "--entree", "x.wav"]) == 3


def test_aucun_service_avec_heure_par_mot(monkeypatch, tmp_path):
    def refus(m, c, l):
        raise ErreurRequete(f"{m['id']} : réponse sans heure par mot")
    monkeypatch.setattr(st.clients, "transcrire_mots", refus)
    audio = tmp_path / "v.wav"
    audio.write_bytes(b"RIFF0000")
    ctx = Contexte(charger(), Compteurs(":memory:"))
    with pytest.raises(AucunService, match="sans heure par mot"):
        st.controle_voix(ctx, audio, "bonjour")


def test_video_sans_ffmpeg(monkeypatch, tmp_path):
    from ia import EntreeInvalide
    video = tmp_path / "v.mov"
    video.write_bytes(b"0" * 10)
    monkeypatch.setattr(st.shutil, "which", lambda n: None)
    with pytest.raises(EntreeInvalide, match="ffmpeg"):
        st.preparer_audio(video, tmp_path)
