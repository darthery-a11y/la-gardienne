"""Plafond de classe par dossier d'appel (ia/plafond.py). Cas construits : racine et bloc de test, aucun appel en ligne.
La racine de test n'existe pas sur le disque (les chemins ne sont que comparés) et n'est pas dans un dossier temporaire."""
import json
import re
from pathlib import Path

import pytest

from ia import plafond, taches, EnvoiBloque, ErreurIA
from ia.__main__ import principal

RACINE = Path(r"C:\Racine-test-ia")
REGLAGES = Path(__file__).resolve().parent.parent / "services.toml"


@pytest.fixture
def bloc(tmp_path):
    f = tmp_path / "ia.md"
    f.write_text("# Bloc ia (test)\nClients : Section Un (A), Section Deux (B), Sante (B)\n- règle\n", encoding="utf-8")
    return f


REFUSEES = ["Sante"]   # section toujours refusée, comme `[plafond] sections_refusees` de services.toml


def d(classe, dossier, bloc):
    return plafond.decider(classe, dossier, bloc=bloc, racine=RACINE, refusees=REFUSEES)


# ---------------------------------------------------------------- décisions
def test_dossier_de_section(bloc):
    r = d("A", RACINE / "Section Un", bloc)
    assert not r.refus and r.section == "Section Un" and r.plafond == "A" and not r.seconde_passe_A


def test_sous_dossier_sans_casse(bloc):
    r = d("B", Path(r"c:\racine-TEST-ia\section deux\outils\x"), bloc)
    assert not r.refus and r.section == "Section Deux" and r.plafond == "B"


def test_section_refusee_toujours(bloc, tmp_path):
    assert d("A", RACINE / "Sante" / "dossier", bloc).refus          # même inscrit au bloc
    assert d("A", RACINE / "sante", tmp_path / "absent.md").refus     # même sans bloc


@pytest.mark.parametrize("dossier", [r"C:\Ailleurs\projet", r"C:\Racine-test-ia", r"C:\Racine-test-ia\Non cliente",
                                     r"C:\Racine-test-ia-bis\Section Un"])
def test_dossier_inconnu(bloc, dossier):
    r = d("A", Path(dossier), bloc)
    assert r.refus and r.section == "inconnu"


def test_dossier_temporaire(bloc, monkeypatch):
    monkeypatch.setenv("TEMP", r"C:\Tmp-test-ia")
    monkeypatch.setenv("TMP", r"C:\Tmp-test-ia")
    assert d("A", Path(r"C:\tmp-test-ia\x"), bloc).section == "temporaire"
    assert d("A", Path(r"D:\Users\Y\AppData\Local\Temp\z"), bloc).section == "temporaire"
    assert not d("A", RACINE / "Section Un" / "Temporaire", bloc).refus   # nom voisin : pas un dossier temporaire


def test_bloc_absent(tmp_path):
    r = d("A", RACINE / "Section Un", tmp_path / "absent.md")
    assert r.refus and "absent" in r.refus


@pytest.mark.parametrize("contenu", ["Clients : Section Un A\n", "Clients : Section Un (C)\n", "Clients :\n",
                                     "Clients : Section Un (A),\n", "Clients : Section Un (A), section un (B)\n",
                                     "Clients : Section Un (A)\nClients : Section Deux (B)\n", "Pas de ligne\n"])
def test_ligne_mal_formee(tmp_path, contenu):
    f = tmp_path / "ia.md"
    f.write_text(contenu, encoding="utf-8")
    r = d("A", RACINE / "Section Un", f)
    assert r.refus and "bloc des plafonds" in r.refus


def test_plafond_depasse(bloc):
    assert not d("A", RACINE / "Section Un", bloc).refus
    r = d("B", RACINE / "Section Un", bloc)
    assert r.refus and all(m in r.refus for m in ("Section Un", "plafond A", "classe demandée B"))


def test_section_B_appel_A_seconde_passe(bloc):
    assert d("A", RACINE / "Section Deux", bloc).seconde_passe_A
    assert not d("B", RACINE / "Section Deux", bloc).seconde_passe_A   # en B, le nettoyeur complet s'applique déjà


def test_bloc_livre_lisible():
    """Le bloc livré avec le squelette (manuel/blocs/ia.md) a une ligne Clients bien formée."""
    livre = Path(__file__).resolve().parents[3] / "blocs" / "ia.md"
    if not livre.exists():
        pytest.skip("bloc livré absent (outil copié seul)")
    assert plafond.lire_plafonds(livre)


# ---------------------------------------------------------------- de bout en bout (principal)
class FauxNettoyeur:
    """Signale « Durand » comme nom ; aucun modèle chargé."""
    def __init__(self, *a, **k):
        self.table = {}

    def verifier(self, texte):
        return [("personne", "x")] if "Durand" in texte else []

    def masquer(self, texte, minuscules=True):
        return texte


@pytest.fixture
def cadre(tmp_path, monkeypatch, bloc):
    monkeypatch.setenv("IA_PRIVE", str(tmp_path))
    monkeypatch.setattr(plafond, "BLOC", bloc)
    monkeypatch.setattr(plafond, "RACINE", RACINE)
    import ia.nettoyeur
    monkeypatch.setattr(ia.nettoyeur, "Nettoyeur", FauxNettoyeur)
    import ia.__main__

    def arret(a, ctx):   # remplace la tâche : rien n'est envoyé, code 1
        raise ErreurIA("arrêt du test")
    monkeypatch.setattr(ia.__main__, "executer_tache", arret)

    def regler(actif, dossier):
        f = tmp_path / "services.toml"
        texte = REGLAGES.read_text(encoding="utf-8")
        assert re.search(r"(?m)^actif = (true|false)$", texte)
        texte = re.sub(r"(?m)^actif = (true|false)$", f"actif = {'true' if actif else 'false'}", texte)
        texte = re.sub(r"(?m)^sections_refusees = .*$", 'sections_refusees = ["Sante"]', texte)
        f.write_text(texte, encoding="utf-8")
        monkeypatch.setenv("IA_REGLAGES", str(f))
        monkeypatch.setattr(plafond, "dossier_appel", lambda: str(dossier))

    def journal():
        return [json.loads(l) for l in (tmp_path / "journal.jsonl").read_text(encoding="utf-8").splitlines()]
    return regler, journal


# la tâche est remplacée par un arrêt (code 1) : l'appel va jusqu'à l'envoi, sans rien envoyer
ARRET = []


def test_allume_refus_code_3(cadre):
    regler, journal = cadre
    regler(True, RACINE / "Section Un")
    assert principal(["demander", "--classe", "B", "--consigne", "x"]) == 3
    regler(True, RACINE / "Sante")
    assert principal(["demander", "--classe", "A", "--consigne", "x"]) == 3
    regler(True, r"C:\Ailleurs")
    assert principal(["lire-page", "--classe", "A", "--url", "https://x", "--question", "q"]) == 3
    assert [l["statut"] for l in journal()] == ["refus"] * 3


def test_allume_admis(cadre):
    regler, journal = cadre
    regler(True, RACINE / "Section Un" / "sous")
    assert principal(["demander", "--classe", "A", "--consigne", "x"] + ARRET) == 1
    assert journal()[-1]["plafond"] == "admis (Section Un, plafond A)"


def test_allume_section_B_appel_A_bloque(cadre):
    regler, journal = cadre
    regler(True, RACINE / "Section Deux")
    assert principal(["demander", "--classe", "A", "--consigne", "Résume la lettre de Paul Durand."] + ARRET) == 5
    assert principal(["demander", "--classe", "A", "--consigne", "Résume ce texte public."] + ARRET) == 1


def test_seconde_passe_dans_preparer():
    ctx = taches.Contexte(reg=None, cpt=None, nettoyeur=FauxNettoyeur(), seconde_passe_A=True)
    with pytest.raises(EnvoiBloque):
        ctx.preparer("A", "texte de Jean Durand")
    assert ctx.preparer("A", "texte public") == "texte public"
    ctx.seconde_passe_A = False
    assert ctx.preparer("A", "texte de Jean Durand") == "texte de Jean Durand"


def test_eteint_trace_sans_blocage(cadre):
    regler, journal = cadre
    regler(False, RACINE / "Sante")
    assert principal(["demander", "--classe", "A", "--consigne", "x"] + ARRET) == 1      # pas 3
    regler(False, RACINE / "Section Deux")
    assert principal(["demander", "--classe", "A", "--consigne", "Paul Durand"] + ARRET) == 1   # pas 5
    l = journal()
    assert l[0]["plafond"] == "éteint, aurait décidé : refus (Sante)"
    assert l[1]["plafond"] == "éteint, aurait décidé : admis (Section Deux, plafond B) ; seconde passe en A"


def test_reglage_present():
    # Livré éteint ; la gardienne l'allume après avoir rempli la ligne « Clients : » : l'interrupteur doit exister.
    from ia.reglages import charger
    assert isinstance(charger(REGLAGES).plafond_actif, bool)
