"""Routage et bascules, sans appel réel : les services sont simulés."""
import datetime as dt

import pytest

from ia import AucunService, ErreurRequete, ErreurServeur, Quota
from ia.compteurs import Compteurs
from ia.reglages import Reglages
from ia.routage import executer


def reglages(ouverte=False, date_politique=None):
    date_politique = date_politique or dt.date.today().isoformat()
    f = {"format": "openai", "adresse": "x", "cle": "", "remise_a_zero": "UTC", "politique_verifiee": date_politique}
    return Reglages({
        "general": {"classe_B_ouverte": ouverte},
        "fournisseurs": {"p": dict(f, classes=["A", "B"]), "q": dict(f, classes=["A"])},
        "modeles": {
            "un": {"fournisseur": "p", "id": "1", "capacites": ["texte"], "par_jour": 2, "par_minute": 0, "contexte": 1000},
            "deux": {"fournisseur": "p", "id": "2", "capacites": ["texte"], "par_jour": 0, "par_minute": 1, "tokens_minute": 50},
            "trois": {"fournisseur": "q", "id": "3", "capacites": ["texte", "audio"]},
        },
    })


ORDRE = ["un", "deux", "trois"]


class Faux:
    """Service simulé : comportements par modèle, consommés dans l'ordre."""

    def __init__(self, **comportements):
        self.c = {k: list(v) for k, v in comportements.items()}
        self.appels = []

    def __call__(self, m):
        self.appels.append(m["nom"])
        file = self.c.get(m["nom"], ["ok"])
        r = file.pop(0) if len(file) > 1 else file[0]
        if isinstance(r, Exception):
            raise r
        return f"réponse de {m['nom']}"


def test_premier_choix():
    r, t = executer(reglages(), Compteurs(":memory:"), ORDRE, "A", Faux(), dormir=lambda s: None)
    assert t.modele == "un" and r == "réponse de un"


def test_bascule_sur_quota_et_pause():
    cpt = Compteurs(":memory:")
    faux = Faux(un=[Quota("429", attente=None)])
    r, t = executer(reglages(), cpt, ORDRE, "A", faux, dormir=lambda s: None)
    assert t.modele == "deux" and t.bascules[0][0] == "un"
    assert cpt.pause("un") is not None  # mis en pause jusqu'à la remise à zéro
    # appel suivant : « un » est écarté sans être appelé
    faux2 = Faux()
    executer(reglages(), cpt, ORDRE, "A", faux2, dormir=lambda s: None)
    assert faux2.appels[0] != "un"


def test_quota_court_pause_courte():
    cpt = Compteurs(":memory:")
    executer(reglages(), cpt, ORDRE, "A", Faux(un=[Quota("429", attente=10)]), dormir=lambda s: None)
    import time
    assert cpt.pause("un") < time.time() + 11


def test_compteur_local_du_jour():
    cpt = Compteurs(":memory:")
    for _ in range(2):
        executer(reglages(), cpt, ORDRE, "A", Faux(), dormir=lambda s: None)
    faux = Faux()
    _, t = executer(reglages(), cpt, ORDRE, "A", faux, dormir=lambda s: None)
    assert "un" not in faux.appels and ("un", "quota du jour atteint (compteur local)") in t.ecartes


def test_erreur_serveur_une_reprise_puis_bascule():
    faux = Faux(un=[ErreurServeur("503"), ErreurServeur("503")])
    _, t = executer(reglages(), Compteurs(":memory:"), ORDRE, "A", faux, dormir=lambda s: None)
    assert faux.appels[:3] == ["un", "un", "deux"] and t.modele == "deux"


def test_erreur_serveur_reprise_reussie():
    faux = Faux(un=[ErreurServeur("503"), "ok"])
    _, t = executer(reglages(), Compteurs(":memory:"), ORDRE, "A", faux, dormir=lambda s: None)
    assert t.modele == "un" and faux.appels == ["un", "un"]


def test_requete_refusee_bascule_directe():
    faux = Faux(un=[ErreurRequete("400")])
    _, t = executer(reglages(), Compteurs(":memory:"), ORDRE, "A", faux, dormir=lambda s: None)
    assert faux.appels == ["un", "deux"]


def test_plus_aucun_service():
    faux = Faux(un=[Quota()], deux=[Quota()], trois=[Quota()])
    with pytest.raises(AucunService) as e:
        executer(reglages(), Compteurs(":memory:"), ORDRE, "A", faux, dormir=lambda s: None)
    assert e.value.code == 4


def test_classe_B_verrou_ferme():
    with pytest.raises(AucunService):
        executer(reglages(ouverte=False), Compteurs(":memory:"), ORDRE, "B", Faux(), dormir=lambda s: None)


def test_classe_B_verrou_ouvert_filtre_fournisseur():
    faux = Faux(un=[Quota()], deux=[Quota()])
    with pytest.raises(AucunService) as e:
        executer(reglages(ouverte=True), Compteurs(":memory:"), ORDRE, "B", faux, dormir=lambda s: None)
    assert "trois" not in faux.appels and "classe B non admise" in str(e.value)


def test_fraicheur_90_jours():
    vieux = (dt.date.today() - dt.timedelta(days=91)).isoformat()
    with pytest.raises(AucunService):
        executer(reglages(ouverte=True, date_politique=vieux), Compteurs(":memory:"), ORDRE, "B", Faux(),
                 dormir=lambda s: None)
    # la classe A reste admise
    _, t = executer(reglages(date_politique=vieux), Compteurs(":memory:"), ORDRE, "A", Faux(), dormir=lambda s: None)
    assert t.modele == "un"


def test_taille_et_capacite():
    faux = Faux()
    _, t = executer(reglages(), Compteurs(":memory:"), ORDRE, "A", faux, tokens=950, dormir=lambda s: None)
    assert t.modele == "trois"  # « un » : contexte ; « deux » : limite par minute
    _, t = executer(reglages(), Compteurs(":memory:"), ORDRE, "A", Faux(), capacite="audio", dormir=lambda s: None)
    assert t.modele == "trois"


def test_limite_par_minute_attente():
    cpt = Compteurs(":memory:")
    ordre = ["deux"]
    executer(reglages(), cpt, ordre, "A", Faux(), dormir=lambda s: None)
    import time
    horloge = [time.time()]
    dormi = []

    def dormir(s):   # l'horloge simulée avance pendant l'attente : la place est de nouveau réservée après
        dormi.append(s)
        horloge[0] += s
    _, t = executer(reglages(), cpt, ordre, "A", Faux(), attendre_minute=True, dormir=dormir, horloge=lambda: horloge[0])
    assert dormi and dormi[0] > 50 and t.modele == "deux"
