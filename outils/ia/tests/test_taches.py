"""Parties des tâches testables sans appel : fusion des objections, validation des citations, classer, transcrire."""
from pathlib import Path

from ia import taches
from ia.compteurs import Compteurs
from ia.reglages import charger

# Objections réelles obtenues sur tests/donnees/plan.md (gemini-3.5-flash-lite et groq-gpt-oss-120b)
DOUBLONS = [
    ("Absence totale de plan de repli ou d'annulation en cas d'intempéries sur une durée de 12 heures en extérieur",
     "Pas de plan de secours en cas de pluie alors que l'événement se tient en plein air, risque d'annulation et de perte financière"),
    ("Stratégie publicitaire insuffisante (une seule affiche dans une boulangerie) pour atteindre l'objectif de 80 exposants",
     "Publicité limitée à une seule affiche à la boulangerie, risque de faible affluence"),
    ("Délai d'inscription trop tardif (la veille) ne permettant pas d'organiser le placement des 80 exposants",
     "Inscription par courriel uniquement jusqu'à la veille ne laisse pas assez de temps pour la gestion des emplacements"),
    ("Vente d'alcool (bière) par une association sans mention de la licence adéquate",
     "Vente de bière sans licence d'exploitation d'alcool ni contrôle d'âge, violation de la réglementation"),
]
DIFFERENTES = [
    ("Effectif insuffisant (3 bénévoles) pour gérer une buvette et un événement de 80 emplacements sur 12 heures",
     "Aucun dispositif de gestion des déchets ni de respect des normes d'hygiène pour la buvette"),
    ("Gestion des flux financiers en espèces (inscriptions et buvette) sans mention de dispositif de sécurité ou de caisse",
     "La date du dimanche 14 juin 2026 est déjà passée, rendant le planning invalide"),
]


def test_semblables():
    for a, b in DOUBLONS:
        assert taches.semblables(a, b), (a, b)
    for a, b in DIFFERENTES:
        assert not taches.semblables(a, b), (a, b)


def test_fusionner():
    l1 = [{"objection": a} for a, _ in DOUBLONS] + [{"objection": DIFFERENTES[0][0]}]
    l2 = [{"objection": b} for _, b in DOUBLONS] + [{"objection": DIFFERENTES[1][1]}]
    communes, s1, s2 = taches.fusionner(l1, l2)
    assert len(communes) == 4 and len(s1) == 1 and len(s2) == 1


PAGE = """# Canberra
Le site de **Canberra** a été choisi comme [capitale](/wiki/Capitale) australienne en 1908 ; ce choix fut un compromis
entre les deux villes rivales de Sydney et Melbourne. L’architecte Walter Burley Griffin dessina la ville."""


def test_citations():
    p = taches.normaliser(PAGE)
    assert taches.citation_valide("Le site de Canberra a été choisi comme capitale australienne en 1908", p)
    assert taches.citation_valide("L'architecte Walter Burley Griffin dessina la ville.", p)        # apostrophe droite
    assert taches.citation_valide("ce choix fut un compromis [...] Sydney et Melbourne", p)        # coupure
    assert not taches.citation_valide("Canberra fut fondée en 1913 par décret royal", p)            # inventée
    assert not taches.citation_valide("1908", p)                                                     # trop courte


def test_classer_simule(monkeypatch, tmp_path):
    def faux(m, systeme, message, *a, **k):
        n = len(message.split("Lignes :\n")[1].splitlines())
        import json
        return {"texte": json.dumps([{"n": i + 1, "etiquette": "positif"} for i in range(n)])}
    monkeypatch.setattr(taches.clients, "texte", faux)
    ctx = taches.Contexte(charger(), Compteurs(":memory:"))
    lignes = [f"avis {i}" for i in range(60)] + [""]
    r = taches.classer(ctx, "A", "positif ou négatif", lignes, tmp_path / "sortie.tsv", lot=25, graine=1)
    assert r.mesures["lignes"] == 60 and r.mesures["lignes_ok"] == 60
    ech = (tmp_path / "sortie.echantillon.tsv").read_text(encoding="utf-8").splitlines()
    assert len(ech) - 1 == 4   # 7 % de 60, arrondi


def test_transcrire_simule(monkeypatch, tmp_path):
    audio = tmp_path / "a.mp3"
    audio.write_bytes(b"0" * 100)
    monkeypatch.setattr(taches.clients, "transcrire",
                        lambda m, c, l: {"segments": [(0.0, 2.0, "Bonjour."), (65.2, 70.0, "Au revoir.")],
                                         "duree_audio": 70.0})
    ctx = taches.Contexte(charger(), Compteurs(":memory:"))
    r = taches.transcrire(ctx, audio, tmp_path / "t.txt")
    assert (tmp_path / "t.txt").read_text(encoding="utf-8") == "[00:00:00] Bonjour.\n[00:01:05] Au revoir.\n"
    assert "00:01:10" in r.texte
