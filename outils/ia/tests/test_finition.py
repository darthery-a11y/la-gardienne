"""Finition du lot A : retrait d'OVH, raisons des refus gardées au journal. Sans appel réel."""
import json
import re
from pathlib import Path

import pytest

from ia import AucunService, ErreurRequete, Quota, clients
from ia.__main__ import principal
from ia.compteurs import Compteurs
from ia.reglages import charger
from ia.routage import executer


@pytest.fixture
def prive(tmp_path, monkeypatch):
    monkeypatch.setenv("IA_PRIVE", str(tmp_path))
    return tmp_path


def journal(dossier):
    return [json.loads(l) for l in (dossier / "journal.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]


# ------------------------------------------------------------------ 1. OVH retiré

def test_ovh_absent_du_routage_et_des_reglages():
    reg = charger()
    assert "ovh" not in reg.fournisseurs
    assert not [n for n in reg.modeles if "ovh" in n]
    for tache, ordre in reg.taches.items():
        assert not [n for n in ordre if "ovh" in n], tache
        assert all(n in reg.modeles for n in ordre), tache   # aucun renvoi vers un modèle disparu


def test_ovh_garde_comme_retire_avec_raison():
    reg = charger()
    for nom in ("ovh-gpt-oss-120b", "ovh-qwen3.8-27b"):
        assert "un seul appel par an" in reg.retires[nom]


def test_modele_retire_refuse_sans_reseau(prive, capsys, monkeypatch):
    monkeypatch.setattr(clients, "_requete", lambda *a, **k: pytest.fail("aucun appel réseau attendu"))
    assert principal(["demander", "--classe", "A", "--consigne", "x", "--modele", "ovh-gpt-oss-120b"]) == 1
    err = capsys.readouterr().err
    assert "modèle retiré" in err and "un seul appel par an" in err


def test_nom_retire_dans_un_ordre_est_ecarte_avec_motif():
    reg = charger()
    with pytest.raises(AucunService) as e:
        executer(reg, Compteurs(":memory:"), ["ovh-gpt-oss-120b"], "A", lambda m: "x", dormir=lambda s: None)
    assert e.value.trajets[0].ecartes == [("ovh-gpt-oss-120b", "retiré")]


# ------------------------------------------------------------------ 2. raisons des refus au journal

SECRET = "Contenu-Confidentiel-Zorglub"


def test_aucun_service_garde_les_raisons_sans_contenu(prive, capsys, monkeypatch):
    """Chaque service de `demander` refuse : la ligne du journal garde nom, catégorie et code, jamais le message."""
    def refus(m, *a, **k):
        if m["fournisseur"] == "google":
            raise Quota(f"quota dépassé pour {SECRET}")
        if m["fournisseur"] == "cloudflare":
            raise ErreurRequete(f"400 Bad Request : {SECRET}")
        raise Quota(f"limite {SECRET}", attente=30)
    monkeypatch.setattr(clients, "texte", refus)
    assert principal(["demander", "--classe", "A", "--consigne", f"question {SECRET}"]) == 4
    ligne = journal(prive)[-1]
    assert ligne["statut"] == "aucun_service" and ligne["code"] == 4
    assert ligne["refus"] == ["gemini-3.5-flash-lite : 429 (quota du jour)",
                              "gemini-3.1-flash-lite : 429 (quota du jour)",
                              "cf-gpt-oss-120b : requête refusée 400",
                              "groq-gpt-oss-120b : 429 (limite courte)"]
    assert SECRET not in json.dumps(ligne, ensure_ascii=False)
    # Deuxième appel : services en pause, écartés sans réseau ; le motif est gardé aussi.
    capsys.readouterr()
    assert principal(["demander", "--classe", "A", "--consigne", "x"]) == 4
    refus2 = journal(prive)[-1]["refus"]
    assert "gemini-3.5-flash-lite : en pause (quota)" in refus2


def test_contredire_aucun_service_garde_les_raisons_des_deux_groupes(prive, monkeypatch):
    monkeypatch.setattr(clients, "texte", lambda m, *a, **k: (_ for _ in ()).throw(Quota()))
    (prive / "texte.txt").write_text("Un plan à critiquer.", encoding="utf-8")
    assert principal(["contredire", "--classe", "A", "--entree", str(prive / "texte.txt")]) == 4
    noms = {r.split(" : ")[0] for r in journal(prive)[-1]["refus"]}
    reg = charger()
    attendus = set(reg.ordre("contredire_1") + reg.ordre("contredire_2") + reg.ordre("contredire_secours"))
    assert noms == attendus


def test_contredire_un_seul_avis_garde_les_bascules_de_l_autre_groupe(prive, monkeypatch):
    def selon(m, *a, **k):
        if m["fournisseur"] == "google":
            return {"texte": '[{"objection": "risque de pluie", "gravite": "moyenne"}]'}
        raise Quota()
    monkeypatch.setattr(clients, "texte", selon)
    (prive / "texte.txt").write_text("Un plan à critiquer.", encoding="utf-8")
    assert principal(["contredire", "--classe", "A", "--entree", str(prive / "texte.txt")]) == 0
    ligne = journal(prive)[-1]
    assert ligne["statut"] == "ok" and "cf-gpt-oss-120b : 429 (quota du jour)" in ligne["bascules"]


def test_bilan_montre_les_raisons(prive, capsys, monkeypatch):
    monkeypatch.setattr(clients, "texte", lambda m, *a, **k: (_ for _ in ()).throw(Quota()))
    principal(["demander", "--classe", "A", "--consigne", "x"])
    capsys.readouterr()
    assert principal(["bilan"]) == 0
    sortie = capsys.readouterr().out
    assert "Raisons quand aucun service ne répond" in sortie and "429 (quota du jour)" in sortie


# ------------------------------------------------------------------ 3. classer en classe B

from ia import ErreurServeur, taches  # noqa: E402
from ia.nettoyeur import Nettoyeur  # noqa: E402


def rogne(texte, zone, genre):
    a = texte.index(zone)
    a2, b2, *_ = Nettoyeur._rogner((a, a + len(zone), genre, None, 2), texte)
    return texte[a2:b2]


@pytest.mark.parametrize("texte, zone, genre, reste", [
    ("Vidange chez le garage Lemarchal", "garage Lemarchal", "LIEU", "Lemarchal"),
    ("Anniversaire de Mamie Odette", "Mamie Odette", "PERSONNE", "Odette"),
    ("rendez-vous chez le docteur Delorme", "docteur Delorme", "PERSONNE", "Delorme"),
    ("Appel de Mme. Guillou", "Mme. Guillou", "PERSONNE", "Guillou"),
    ("le vaccin de Lucie", "vaccin de Lucie", "PERSONNE", "Lucie"),
    ("à la mairie de Montluçon", "mairie de Montluçon", "ORGANISATION", "Montluçon"),
    ("avec le club de marche de Vierzon", "club de marche de Vierzon", "ORGANISATION", "Vierzon"),
    ("la fête d'Hervé", "d'Hervé", "PERSONNE", "Hervé"),
    # ce qui ne doit pas être rogné
    ("à la pharmacie Le Roux", "Le Roux", "ORGANISATION", "Le Roux"),          # particule d'un nom
    ("réunion avec pierre lebrun", "pierre lebrun", "PERSONNE", "pierre lebrun"),  # plus de majuscule après
    ("appel de jean Dupont", "jean Dupont", "PERSONNE", "jean Dupont"),         # prénom en minuscules d'une personne
    ("chez Moto Centre Services", "Moto Centre Services", "ORGANISATION", "Moto Centre Services"),
])
def test_rognage_des_mots_porteurs_du_sens(texte, zone, genre, reste):
    assert rogne(texte, zone, genre) == reste


def test_retablir_etiquette_en_minuscules():
    n = Nettoyeur(None, modele=False)
    n.table["PERSONNE_1"] = "Odette"
    assert n.retablir("[personne_1] et [PERSONNE_1] et [Personne_1]") == "Odette et Odette et Odette"
    assert n.retablir("[inconnu_9]") == "[inconnu_9]"


@pytest.mark.modele
def test_classer_B_garde_le_sens_et_les_categories(monkeypatch, tmp_path):
    """Ce que reçoit l'IA pour classer-b.txt : catégories de la consigne intactes, mots porteurs du sens visibles,
    noms masqués ; réponse en étiquettes minuscules rétablie."""
    envoye = {}

    def faux(m, systeme, message, *a, **k):
        envoye["message"] = message
        # l'IA recopie l'étiquette de la première ligne en minuscules (cas réel)
        etiquette = re.search(r"^1\. .*?\[(PERSONNE_\d+)\]", message, re.M).group(1).lower()
        return {"texte": f'[{{"n": 1, "etiquette": "[{etiquette}]"}}, {{"n": 2, "etiquette": "véhicule"}}]'}
    monkeypatch.setattr(taches.clients, "texte", faux)
    from tests.test_nettoyeur import ouvrir_classe_B
    ctx = taches.Contexte(ouvrir_classe_B(charger()), Compteurs(":memory:"), Nettoyeur(None), force="gemma-4-31b")
    lignes = (Path(__file__).parent / "donnees/classer-b.txt").read_text(encoding="utf-8").splitlines()
    consigne = ("Range chaque ligne dans une seule de ces catégories : famille, santé, véhicule, logement, travail, "
                "administratif, loisirs.")
    sortie = tmp_path / "r.tsv"
    taches.classer(ctx, "B", consigne, lignes, sortie, remplacer=True)
    assert sortie.read_text(encoding="utf-8").splitlines()[1].split("\t")[1] == "Odette"   # rétablie
    msg = envoye["message"]
    assert consigne in msg                                   # catégories intactes
    for mot in ("Mamie", "garage", "docteur", "vaccin", "mairie", "tonton", "pharmacie", "gymnase", "club de marche"):
        assert mot in msg, mot
    for nom in ("Odette", "Lemarchal", "Delorme", "Lucie", "Montluçon", "Agathe", "Lemaire", "Vierzon"):
        assert nom not in msg, nom


def test_classer_sans_aucune_ligne_classee_code_4(prive, monkeypatch):
    monkeypatch.setattr(clients, "texte", lambda m, *a, **k: (_ for _ in ()).throw(ErreurServeur("503 surcharge")))
    monkeypatch.setattr("time.sleep", lambda s: None)
    (prive / "l.txt").write_text("une ligne\nune autre\n", encoding="utf-8")
    code = principal(["classer", "--classe", "A", "--modele", "gemma-4-31b", "--consigne", "a ou b",
                      "--entree", str(prive / "l.txt")])
    assert code == 4
    ligne = journal(prive)[-1]
    assert ligne["statut"] == "aucun_service" and ligne["refus"] == ["gemma-4-31b : erreur serveur 503"]
