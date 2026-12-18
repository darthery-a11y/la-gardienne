"""Correctifs après l'essai pilote : double lecture des valeurs (`regarder --double`) et `transcrire`
sur gros fichier (son extrait, découpé, recollé ; erreur nommée au lieu de « vide »). Aucun appel réseau."""
import shutil
import subprocess

import pytest

from ia import EntreeInvalide, ErreurRequete, clients, double, son, taches
from ia.compteurs import Compteurs
from ia.reglages import charger
from tests.test_videos import FausseAPI, reglages

# ------------------------------------------------------------------ double lecture : comparaison

L1 = """PARTIE 2 ...
VALEURS DÉCISIVES
- ISO Kali : kali-linux-2026.2-live-amd64.iso
- Clé USB : Kingston DataTraveler 3.0
- Ventoy : https://www.ventoy.net/
- Taille de la partition : 2,5 Go
- Score GPTZero après traitement : 81 % humain
- Site de l'outil : alexthenny.com
- Taille minimale de la clé : 16 Go
"""
L2 = """Texte libre : on voit ventoy.net/en/download.html et la version 1.1.17.
VALEURS DÉCISIVES
- Fichier ISO de Kali : kali-linux-2024.2-live-amd64.iso
- Modèle de la clé USB : Kingston DataTraveler G4
- Ventoy : ventoy.net
- Partition : 2.5 go
- Score GPTZero après traitement : 61 % humain / 39 % IA
- Adresse du site de l'outil : aloksharma.com
- Version de Ventoy : 1.1.17
"""


def test_normaliser():
    assert double.normaliser("https://www.Ventoy.net/") == "ventoy.net"
    assert double.normaliser("2,5 Go") == double.normaliser("2.5 go") == "2.5go"
    assert double.normaliser("« 81 % »") == "81%"
    assert double.normaliser("environ 180 °C") == "180°c"


def test_normaliser_unites_et_nombres_en_lettres():
    n = double.normaliser
    assert n("25 g") == n("25 grammes") == n("25g") == "25g"
    assert n("1 h") == n("1 heure") == n("une heure") == n("Une heure") == "1h"
    assert n("100 °C") == n("100 degrés") == n("100°") == "100°c"
    assert n("32GB") == n("32 Go") == n("32 gigaoctets") == "32go"
    assert n("30 pour cent") == n("30 %")
    assert n("deux") == "2" and n("Kingston DataTraveler G4") == "kingstondatatravelerg4"   # G4 : pas une unité
    assert n("1,5 kilo") == n("1.5 kg")
    assert n("Porto") == "porto" and n("une pincée") == "unepincee"   # « une » sans unité : laissé tel quel


# Les 6 faux « à confirmer » de la mesure après : unités ou nombres écrits autrement d'une lecture à l'autre.
R1 = """VALEURS DÉCISIVES
- Farine : 500 g
- Sucre : 25 g
- Beurre : 15 g
- Levure : 7 g
- Température : 100 °C
- Temps de cuisson : 1 h
- Vin : Porto
"""
R2 = """VALEURS DÉCISIVES
- Farine : 500 grammes
- Sucre : 25 grammes
- Beurre : 15 grammes
- Levure : 7 grammes
- Température du four : 100 degrés
- Cuisson : une heure
- Vin : porto
"""


def test_unites_ecrites_autrement_concordantes():
    conc, conf = double.comparer(R1, R2)
    assert conf == [] and len(conc) == 7


def test_pas_d_appariement_sans_rapport():
    a = "VALEURS DÉCISIVES\n- Capacités de la clé USB : 32GB, 64GB\n"
    b = "VALEURS DÉCISIVES\n- Modèle de la clé USB : Kingston DataTraveler G4\n"
    conc, conf = double.comparer(a, b)
    assert conc == [] and ("Capacités de la clé USB", "32GB, 64GB", None) in conf
    assert ("Modèle de la clé USB", None, "Kingston DataTraveler G4") in conf
    # même objet, même unité, valeurs différentes : toujours appariées
    conc, conf = double.comparer("VALEURS DÉCISIVES\n- Sucre : 25 g\n", "VALEURS DÉCISIVES\n- Sucre : 20 grammes\n")
    assert conf == [("Sucre", "25 g", "20 grammes")]


def test_valeurs_lues_dans_la_section():
    v = double.valeurs(L1)
    assert len(v) == 7 and v[0] == ("ISO Kali", "kali-linux-2026.2-live-amd64.iso")
    assert double.valeurs("pas de section") == []


def test_comparer_cas_reels_du_pilote():
    conc, conf = double.comparer(L1, L2)
    sures = {o for o, _ in conc}
    assert sures == {"Ventoy", "Taille de la partition"}
    # les 4 écarts relevés par la gardienne ne sont jamais présentés comme sûrs, et sont appariés
    paires = {(v1, v2) for _, v1, v2 in conf}
    assert ("kali-linux-2026.2-live-amd64.iso", "kali-linux-2024.2-live-amd64.iso") in paires
    assert ("Kingston DataTraveler 3.0", "Kingston DataTraveler G4") in paires
    assert ("81 % humain", "61 % humain / 39 % IA") in paires
    assert ("alexthenny.com", "aloksharma.com") in paires
    # valeur vue une seule fois : à confirmer, avec « absente » de l'autre côté
    assert ("Taille minimale de la clé", "16 Go", None) in conf
    assert any(v1 is None and v2 == "1.1.17" for _, v1, v2 in conf)   # 1.1.17 : vue par la lecture 2 seule
    rendu, comptes = double.rapport(L1, "m1", L2, "m2")
    assert comptes == {"concordantes": 2, "a_confirmer": len(conf)}
    assert rendu.index("## Concordantes") < rendu.index("## À confirmer") < rendu.index("## Lecture 1 (m1)")


def test_valeur_retrouvee_dans_le_texte_de_l_autre_lecture():
    a = "VALEURS DÉCISIVES\n- Version de Ventoy : 1.1.17\n"
    conc, conf = double.comparer(a, L2)     # absente de la liste de L2, mais présente dans son texte
    assert conc == [("Version de Ventoy", "1.1.17")]


def test_section_absente_signalee():
    rendu, comptes = double.rapport("rien", "m1", L2, "m2")
    assert comptes["concordantes"] == 0 and "section « VALEURS DÉCISIVES » absente" in rendu


# ------------------------------------------------------------------ double lecture : deux modèles

def ctx_videos():
    return taches.Contexte(reglages(), Compteurs(":memory:"))


def test_regarder_double_deux_modeles(tmp_path, monkeypatch):
    api = FausseAPI([L1, L2])
    monkeypatch.setattr(clients, "_requete", api)
    p = tmp_path / "court.mp4"
    p.write_bytes(b"\x00" * 100)
    r = taches.regarder(ctx_videos(), str(p), "décris", double=True)
    assert [t.modele for t in r.trajets] == ["v1", "v2"]
    assert "## Concordantes (2)" in r.texte and "## À confirmer" in r.texte
    assert [q[0] for q in api.requetes] == ["generation", "generation"]


def test_regarder_double_second_modele_indisponible(tmp_path, monkeypatch):
    api = FausseAPI([L1, ErreurRequete("400 refus")])
    monkeypatch.setattr(clients, "_requete", api)
    p = tmp_path / "court.mp4"
    p.write_bytes(b"\x00" * 100)
    r = taches.regarder(ctx_videos(), str(p), "décris", double=True)
    assert "## Concordantes (0)" in r.texte and "## À confirmer (7)" in r.texte
    assert "2e lecture impossible" in r.texte


def test_double_refuse_avec_modele_impose():
    c = ctx_videos()
    c.force = "v1"
    with pytest.raises(EntreeInvalide):
        taches.regarder(c, "x.mp4", "décris", double=True)


# ------------------------------------------------------------------ transcrire : découpe et recollage

def test_plan_morceaux_sous_la_limite_et_recouverts():
    plan = son.plan_morceaux(3600.0, 60_000_000, limite=24_000_000, recouvrement=4.0)
    assert plan[0][0] == 0.0 and abs(sum(p for _, p in plan) - 3600.0 - 4.0 * (len(plan) - 1)) < 1e-6
    for d, l in plan:
        assert l * 60_000_000 / 3600 <= 24_000_000           # chaque morceau tient sous la limite
    for (d1, l1), (d2, _) in zip(plan, plan[1:]):
        assert abs(d1 + l1 - d2 - 4.0) < 1e-6                   # recouvrement de 4 s
    assert son.plan_morceaux(60.0, 1000) == [(0.0, 60.0)]


def test_recoller_sans_doublon():
    parts = [(0.0, [(0.0, 5.0, "a"), (98.0, 101.0, "b"), (102.5, 104.0, "c")]),
             (100.0, [(0.5, 2.0, "c-doublon"), (2.5, 4.0, "c"), (10.0, 12.0, "d")])]
    # frontière au milieu du recouvrement (100 + 4/2 = 102 s) : « b » du 1er morceau, « c » du 2e une seule fois
    assert [t for _, _, t in son.recoller(parts)] == ["a", "b", "c", "d"]
    assert son.recoller(parts)[-1][0] == 110.0


def test_transcrire_par_morceaux(monkeypatch, tmp_path):
    video = tmp_path / "v.mp4"
    video.write_bytes(b"0" * 100)
    m0, m1 = tmp_path / "m0.mp3", tmp_path / "m1.mp3"
    m0.write_bytes(b"0" * 10)
    m1.write_bytes(b"0" * 10)
    monkeypatch.setattr(son, "preparer", lambda c, d, limite=0: m0)
    monkeypatch.setattr(son, "decouper", lambda a, d, limite=0: [(0.0, m0), (100.0, m1)])
    rep = {m0: [(0.0, 3.0, "Bonjour."), (101.0, 103.0, "fin du 1er")],
           m1: [(0.0, 2.0, "doublon"), (5.0, 7.0, "Au revoir.")]}
    monkeypatch.setattr(taches.clients, "transcrire", lambda m, c, l: {"segments": rep[c], "duree_audio": 10.0})
    r = taches.transcrire(taches.Contexte(charger(), Compteurs(":memory:")), video, tmp_path / "t.txt")
    assert (tmp_path / "t.txt").read_text(encoding="utf-8") == \
        "[00:00:00] Bonjour.\n[00:01:41] fin du 1er\n[00:01:45] Au revoir.\n"
    assert "2 morceaux recollés" in r.texte and len(r.trajets) == 2


def test_transcrire_vide_erreur_nommee(monkeypatch, tmp_path):
    audio = tmp_path / "a.mp3"
    audio.write_bytes(b"0" * 100)
    monkeypatch.setattr(taches.clients, "transcrire", lambda m, c, l: {"segments": [], "duree_audio": None})
    with pytest.raises(EntreeInvalide, match="groq-whisper-turbo n'a rendu aucun texte"):
        taches.transcrire(taches.Contexte(charger(), Compteurs(":memory:")), audio, tmp_path / "t.txt")


def test_gemini_reponse_vide_devient_erreur(monkeypatch, tmp_path):
    audio = tmp_path / "a.mp3"
    audio.write_bytes(b"0" * 100)
    monkeypatch.setattr(clients, "_gemini", lambda *a, **k: {"texte": ""})
    with pytest.raises(ErreurRequete, match="réponse vide"):
        clients.transcrire(charger().modele("gemini-transcribe-1"), audio)


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg absent")
def test_ffmpeg_extrait_et_decoupe(tmp_path):
    video = tmp_path / "v.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=440:duration=90", "-f", "lavfi",
                    "-i", "color=c=black:s=64x64:d=90", "-shortest", str(video)], check=True)
    sonx = son.preparer(video, tmp_path)
    assert sonx.suffix == ".mp3" and sonx != video
    morceaux = son.decouper(sonx, tmp_path, limite=sonx.stat().st_size // 2)
    assert len(morceaux) >= 2 and all(p.stat().st_size <= sonx.stat().st_size // 2 for _, p in morceaux)
    assert abs(sum(son.duree(p) for _, p in morceaux) - 90 - son.RECOUVREMENT * (len(morceaux) - 1)) < 3
