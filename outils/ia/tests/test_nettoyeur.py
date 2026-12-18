"""Nettoyeur : couches, seconde passe, réversibilité, circuit complet de la classe B (service simulé).
Les tests marqués `modele` chargent GLiNER2 (environ 10 s)."""
from pathlib import Path

import pytest

from ia.nettoyeur import Nettoyeur, formes, lire_liste, variantes

ICI = Path(__file__).resolve().parent


def ouvrir_classe_B(reg):
    """Livré fermé : verrou ouvert et politiques « lues aujourd'hui », pour ce test seulement."""
    import datetime as dt
    reg.classe_B_ouverte = True
    for f in reg.fournisseurs.values():
        f["politique_verifiee"] = dt.date.today().isoformat()
    return reg
LISTE = ICI / "noms-test.txt"


def test_liste_lue_et_variantes():
    entrees = dict(lire_liste(LISTE))
    assert entrees["Ondine Varlet"] == "PERSONNE" and entrees["Montbrison"] == "LIEU"
    v = variantes("Jean-Marc Delorme", "PERSONNE")
    assert {"Jean-Marc", "Delorme", "J. Delorme", "J.-M. Delorme", "Delorme Jean-Marc"} <= v


@pytest.mark.parametrize("texte", ["ONDINE VARLET a appelé", "ondine varlet a appelé", "O. Varlet a appelé",
                                   "Varlet Ondine a appelé", "Ondine a appelé", "Mme Varlet a appelé",
                                   "Ondine-Varlet a appelé"])
def test_couche_liste_sans_modele(texte):
    n = Nettoyeur(LISTE, modele=False)
    net = n.masquer(texte)
    assert "arlet" not in net.lower() and "ndine" not in net.lower(), net


def test_couche_liste_meme_etiquette():
    n = Nettoyeur(LISTE, modele=False)
    net = n.masquer("Coralie Moreau arrive. Coralie apporte le gâteau.")
    assert net.count("[PERSONNE_1]") == 2
    assert n.retablir(net) == "Coralie Moreau arrive. Coralie Moreau apporte le gâteau."


@pytest.mark.parametrize("texte,genre", [
    ("écrire à a.b@example.com.", "COURRIEL"), ("tél 0" "6 39 98 12 34.", "TELEPHONE"), ("+33 6 12 34 56 78", "TELEPHONE"),
    ("FR76 3000 6000 0112 3456 7890 189", "IBAN"), ("1 85 07 75 123 456 78", "NUMERO_SECU"),
    ("AB-123-CD", "PLAQUE"), ("10.0.0.1.", "IP"), ("2001:db8::1", "IP"), ("https://x.example.fr/a.", "URL"),
    ("C:\\Users\\jdoe\\Bureau", "CHEMIN"), ("née le 01/02/1990", "DATE_NAISSANCE"),
    ("45000 Orléans", "CODE_POSTAL")])
def test_formes(texte, genre):
    assert genre in {g for _, _, g in formes(texte)}


def test_formes_sans_faux_positif_courant():
    texte = "Rendez-vous à 14:30:00, total 1 250,50 euros, version 3.2, le 12/03."
    assert not [g for _, _, g in formes(texte) if g not in ("TELEPHONE",)], formes(texte)


def test_retablir_etiquette_sans_crochets():
    n = Nettoyeur(LISTE, modele=False)
    net = n.masquer("Bastien Lorrain vient.")
    assert n.retablir("Réponse : PERSONNE_1 viendra, [PERSONNE_1] aussi.") == \
        "Réponse : Bastien Lorrain viendra, Bastien Lorrain aussi."


@pytest.mark.modele
def test_seconde_passe_trouve_un_reste():
    n = Nettoyeur(None)
    restes = n.verifier("Hier, [PERSONNE_1] a croisé Gaston Lefebvre-Dumas au port.")
    assert restes


@pytest.mark.modele
def test_seconde_passe_texte_propre():
    n = Nettoyeur(LISTE)
    net = n.masquer("Bonjour Gaëlle Trémoulin, rendez-vous à Valence avec Kader Benslimane, tél. +33 6 39 98 11 22.")
    assert not n.verifier(net), net


@pytest.mark.modele
def test_circuit_classe_B(monkeypatch):
    """Le service simulé renvoie ce qu'il reçoit : on vérifie ce qui part et ce qui revient."""
    from ia import taches
    from ia.compteurs import Compteurs
    from ia.reglages import charger

    envoye = {}

    def faux_texte(m, systeme, message, *a, **k):
        envoye["message"] = message
        return {"texte": "Résumé : " + message.split("---")[-1].strip(), "tokens_entree": 1, "tokens_sortie": 1}

    monkeypatch.setattr(taches.clients, "texte", faux_texte)
    reg = ouvrir_classe_B(charger())
    ctx = taches.Contexte(reg, Compteurs(":memory:"), Nettoyeur(LISTE))
    texte = "Ondine Varlet et Kader Benslimane se retrouvent à Valence ; joindre ondine@example.com."
    r = taches.demander(ctx, "B", "Résume ce texte.", texte)
    for secret in ("Varlet", "Ondine", "Benslimane", "Kader", "Valence", "ondine@"):
        assert secret not in envoye["message"], envoye["message"]
    assert "Ondine Varlet" in r.texte and "Benslimane" in r.texte and "Valence" in r.texte
    assert ctx.masques >= 4


@pytest.mark.modele
def test_envoi_bloque_si_reste(monkeypatch):
    from ia import EnvoiBloque, taches
    from ia.compteurs import Compteurs
    from ia.reglages import charger

    appels = []
    monkeypatch.setattr(taches.clients, "texte", lambda *a, **k: appels.append(1))
    reg = charger()
    reg.classe_B_ouverte = True
    n = Nettoyeur(None)
    monkeypatch.setattr(n, "masquer", lambda t, *a: t)  # simule un premier passage défaillant
    ctx = taches.Contexte(reg, Compteurs(":memory:"), n)
    with pytest.raises(EnvoiBloque):
        taches.demander(ctx, "B", "Résume.", "Gaston Lefebvre-Dumas habite à Romorantin.")
    assert not appels  # rien n'est parti
