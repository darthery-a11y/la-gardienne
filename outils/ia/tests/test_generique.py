"""Version générique : aucun chemin ni compte en dur ; réglages livrés prudents ; plafond lu dans le fichier
d'installation ; identifiant de compte Cloudflare lu dans le coffre d'identifiants. Cas construits, sans réseau."""
import datetime as dt
import json
import re
from pathlib import Path

import pytest

from ia import plafond
from ia.reglages import Fournisseur, Reglages, charger

RACINE_OUTIL = Path(__file__).resolve().parent.parent
REGLAGES = RACINE_OUTIL / "services.toml"


# ---------------------------------------------------------------- réglages livrés
def test_reglages_livres_prudents():
    reg = charger(REGLAGES)
    assert reg.classe_B_ouverte is False
    assert reg.plafond_actif is False
    assert reg.sections_refusees == []
    for nom, f in reg.fournisseurs.items():
        assert f.get("politique_verifiee") == "", nom          # aucune politique « lue » à la livraison
    assert reg.fournisseurs["groq"]["classes"] == ["A"]          # Groq : classe A seulement


def test_aucun_chemin_ni_compte_en_dur():
    texte = REGLAGES.read_text(encoding="utf-8")
    assert not re.search(r"(?<![A-Za-z])[A-Za-z]:[\\/]", texte)   # aucun chemin absolu Windows (« https:// » admis)
    assert not re.search(r"accounts/[0-9a-f]{16,}", texte)         # aucun identifiant de compte
    assert "accounts/{compte}/" in texte
    for f in (RACINE_OUTIL / "ia").glob("*.py"):
        assert not re.search(r"[A-Za-z]:\\\\?Users\\", f.read_text(encoding="utf-8")), f.name


def test_dossier_prive_developpe(monkeypatch, tmp_path):
    monkeypatch.delenv("IA_PRIVE", raising=False)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    reg = charger(REGLAGES)
    assert reg.dossier_prive == tmp_path / ".ia-prive"
    monkeypatch.setenv("IA_PRIVE", str(tmp_path / "autre"))
    assert charger(REGLAGES).dossier_prive == tmp_path / "autre"


def test_politique_vide_ferme_la_classe_B():
    reg = Reglages({"general": {"classe_B_ouverte": True, "fraicheur_jours": 90},
                    "fournisseurs": {"f": {"classes": ["A", "B"], "politique_verifiee": ""}},
                    "modeles": {"m": {"fournisseur": "f"}}})
    assert reg.admet("m", "A") and not reg.admet("m", "B")
    reg.fournisseurs["f"]["politique_verifiee"] = dt.date.today().isoformat()
    assert reg.admet("m", "B")
    vieux = dt.date.today() - dt.timedelta(days=91)
    reg.fournisseurs["f"]["politique_verifiee"] = vieux.isoformat()
    assert not reg.admet("m", "B")                                  # fraîcheur dépassée : relire la politique


# ---------------------------------------------------------------- compte Cloudflare
def test_adresse_cloudflare_construite_a_l_appel(monkeypatch):
    lus = []

    def faux(service, nom):
        lus.append((service, nom))
        return "compte-factice-42"
    import keyring
    monkeypatch.setattr(keyring, "get_password", faux)
    reg = charger(REGLAGES)
    assert not lus                                                  # rien lu au chargement
    m = reg.modele("cf-gpt-oss-120b")
    assert m["f"]["adresse"] == "https://api.cloudflare.com/client/v4/accounts/compte-factice-42/ai/v1"
    assert m["f"].get("adresse_run").endswith("/accounts/compte-factice-42/ai/run")
    assert ("ia-gratuites", "cloudflare-compte") in lus
    from ia.cles import filtrer
    assert "compte-factice-42" not in filtrer("erreur sur accounts/compte-factice-42/ai/v1")


def test_compte_cloudflare_absent(monkeypatch):
    import keyring
    monkeypatch.setattr(keyring, "get_password", lambda s, n: None)
    m = charger(REGLAGES).modele("cf-gpt-oss-120b")
    with pytest.raises(RuntimeError, match="cloudflare-compte"):
        m["f"]["adresse"]


def test_fournisseur_sans_compte_inchange():
    f = Fournisseur({"adresse": "https://x/v1", "cle": "k"})
    assert f["adresse"] == "https://x/v1" and f.get("adresse_run") is None
    with pytest.raises(RuntimeError, match="compte"):
        Fournisseur({"adresse": "https://x/{compte}"})["adresse"]


def test_noms_du_coffre_inchanges():
    """Interface avec l'outil d'accueil : service ia-gratuites ; noms gemini, groq, cloudflare-jeton, cloudflare-compte."""
    from ia import cles
    assert cles.SERVICE == "ia-gratuites"
    f = charger(REGLAGES).fournisseurs
    assert {f["google"]["cle"], f["groq"]["cle"], f["cloudflare"]["cle"], f["cloudflare"]["compte"]} == \
        {"gemini", "groq", "cloudflare-jeton", "cloudflare-compte"}


# ---------------------------------------------------------------- plafond lu dans le fichier d'installation
@pytest.fixture
def installation(tmp_path, monkeypatch):
    racine = tmp_path / "sections"
    gardienne = racine / "La gardienne"
    (gardienne / "modele" / "blocs").mkdir(parents=True)
    (gardienne / "modele" / "blocs" / "ia.md").write_text("Clients : section-a (A), atelier (B)\n", encoding="utf-8")
    conf = tmp_path / "installation.json"
    conf.write_text(json.dumps({"racine": str(racine), "gardienne": str(gardienne)}), encoding="utf-8")
    monkeypatch.setenv("LA_GARDIENNE_CONFIG", str(conf))
    # le dossier temporaire des tests serait refusé comme « temporaire » : on le retire de TEMP/TMP pour ce test
    for v in ("TEMP", "TMP", "TMPDIR"):
        monkeypatch.delenv(v, raising=False)
    monkeypatch.setattr(plafond, "est_temporaire", lambda d: False)
    return racine, conf


def test_plafond_lu_dans_installation(installation):
    racine, _ = installation
    assert not plafond.decider("A", racine / "section-a" / "sous").refus
    assert plafond.decider("B", racine / "section-a").refus
    r = plafond.decider("A", racine / "atelier")
    assert not r.refus and r.seconde_passe_A
    assert "pas cliente" in plafond.decider("A", racine / "autre").refus


def test_sections_refusees_reglables(installation):
    racine, _ = installation
    assert "n'envoie jamais" in plafond.decider("A", racine / "Atelier", refusees=["atelier"]).refus


@pytest.mark.parametrize("contenu", [None, "pas du json", json.dumps({"racine": "x"}), json.dumps(["x"])])
def test_installation_absente_ou_incomplete_refuse(installation, contenu):
    racine, conf = installation
    if contenu is None:
        conf.unlink()
    else:
        conf.write_text(contenu, encoding="utf-8")
    r = plafond.decider("A", racine / "section-a")
    assert r.refus and "installation" in r.refus


def test_config_par_defaut_dans_le_dossier_personnel(monkeypatch, tmp_path):
    monkeypatch.delenv("LA_GARDIENNE_CONFIG", raising=False)
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))
    assert plafond.fichier_installation() == tmp_path / ".la-gardienne" / "installation.json"
