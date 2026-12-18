"""Règles fixes de la ligne de commande, sans appel réel."""
import json

import pytest

from ia.__main__ import principal


@pytest.fixture(autouse=True)
def prive(tmp_path, monkeypatch):
    monkeypatch.setenv("IA_PRIVE", str(tmp_path))
    return tmp_path


def test_sans_classe_refuse(capsys):
    assert principal(["demander", "--consigne", "x"]) == 3
    assert "obligatoire" in capsys.readouterr().err


def test_classe_C_toujours_refusee(capsys):
    for argv in (["demander", "--classe", "C", "--consigne", "x"], ["transcrire", "--classe", "C", "--entree", "a.mp3"]):
        assert principal(argv) == 3
    assert "jamais" in capsys.readouterr().err


def test_classe_B_verrou_ferme(capsys, tmp_path, monkeypatch):
    from ia.reglages import FICHIER
    t = FICHIER.read_text(encoding="utf-8").replace("classe_B_ouverte = true", "classe_B_ouverte = false")
    (tmp_path / "services.toml").write_text(t, encoding="utf-8")
    monkeypatch.setenv("IA_REGLAGES", str(tmp_path / "services.toml"))
    assert principal(["demander", "--classe", "B", "--consigne", "x"]) == 3
    assert "fermée" in capsys.readouterr().err


def test_tache_A_seulement():
    assert principal(["lire-page", "--classe", "B", "--url", "https://x", "--question", "q"]) == 3


def test_usage_incorrect():
    with pytest.raises(SystemExit) as e:
        principal(["demander"])
    assert e.value.code == 2


def test_journal_sans_contenu(prive):
    principal(["demander", "--classe", "C", "--consigne", "texte secret Marie Durand"])
    ligne = (prive / "journal.jsonl").read_text(encoding="utf-8")
    assert "secret" not in ligne and "Durand" not in ligne
    assert json.loads(ligne)["statut"] == "refus"


def test_noter_et_bilan(prive, capsys):
    principal(["demander", "--classe", "C", "--consigne", "x"])
    ident = json.loads((prive / "journal.jsonl").read_text(encoding="utf-8"))["id"]
    assert principal(["noter", ident, "utile"]) == 0
    assert principal(["noter", "inconnu", "utile"]) == 2
    capsys.readouterr()
    assert principal(["bilan", "--depuis", "7j"]) == 0
    assert "1 appels" in capsys.readouterr().out


def test_etat(capsys):
    assert principal(["etat"]) == 0
    sortie = capsys.readouterr().out
    assert "gemini-3.5-flash-lite" in sortie and "Classe B :" in sortie


def test_reglages_coherents():
    from ia.reglages import charger
    reg = charger()
    assert reg.classe_B_ouverte in (True, False)
    for tache, ordre in reg.taches.items():
        for nom in ordre:
            assert nom in reg.modeles, f"{tache} : {nom} absent"
    for nom, m in reg.modeles.items():
        assert m["fournisseur"] in reg.fournisseurs, nom


def test_motif_court_sans_message_du_service():
    from ia.__main__ import motif_court
    assert motif_court('erreur serveur : 503 {"error": "texte cité Marie Durand"}') == "erreur serveur 503"
    assert motif_court("requête refusée : 400 Invalid argument: Marie") == "requête refusée 400"
    assert motif_court("requête refusée : réponse non conforme (JSON attendu)") == "réponse non conforme"
    assert motif_court("429 (quota du jour)") == "429 (quota du jour)"


def test_filtrage_des_cles():
    from ia import cles
    cles._lues.add("CLE-SECRETE-123456")
    try:
        assert "CLE-SECRETE" not in cles.filtrer("erreur Bearer CLE-SECRETE-123456 refusée")
    finally:
        cles._lues.discard("CLE-SECRETE-123456")


def test_consigne_fichier_utf8_plusieurs_lignes(tmp_path):
    from ia.__main__ import analyseur, resoudre_consigne
    f = tmp_path / "c.txt"
    f.write_text("Première ligne é.\nDeuxième ligne.\n", encoding="utf-8")
    for argv, champ in ((["regarder", "--classe", "A", "--entree", "v.mp4", "--consigne-fichier", str(f)], "consigne"),
                        (["lire-page", "--classe", "A", "--url", "u", "--consigne-fichier", str(f)], "question"),
                        (["contredire", "--classe", "A", "--texte", "t", "--consigne-fichier", str(f)], "consigne")):
        a = analyseur().parse_args(argv)
        resoudre_consigne(a)
        assert getattr(a, champ) == "Première ligne é.\nDeuxième ligne."


def test_consigne_fichier_absent_ou_exclusif(tmp_path, capsys):
    assert principal(["demander", "--classe", "A", "--consigne-fichier", str(tmp_path / "absent.txt")]) == 6
    assert "introuvable" in capsys.readouterr().err
    with pytest.raises(SystemExit) as e:
        principal(["demander", "--classe", "A", "--consigne", "x", "--consigne-fichier", "f"])
    assert e.value.code == 2
    with pytest.raises(SystemExit):   # consigne toujours obligatoire, sous une forme ou l'autre
        principal(["regarder", "--classe", "A", "--entree", "v.mp4"])


def test_consigne_tronquee_par_ia_cmd_refusee(monkeypatch, capsys):
    monkeypatch.setenv("IA_LIGNE_CMD", 'cmd.exe /c ""ia.cmd" demander --classe A --consigne "Ligne un.\nLigne deux.""')
    assert principal(["demander", "--classe", "A", "--consigne", "Ligne un."]) == 6
    err = capsys.readouterr().err
    assert "tronqué" in err and "--consigne-fichier" in err
    monkeypatch.setenv("IA_LIGNE_CMD", 'cmd.exe /c ""ia.cmd" demander --classe C --consigne "une ligne""')
    assert principal(["demander", "--classe", "C", "--consigne", "une ligne"]) == 3   # pas de faux refus
