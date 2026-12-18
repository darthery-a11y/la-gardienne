"""Lecture de services.toml.

Dossier privé : `dossier_prive` (« ~ » développé au chargement) ; IA_PRIVE le remplace (tests).
Adresse d'un fournisseur : « {compte} » y est remplacé, au moment de l'appel seulement, par l'identifiant lu dans le
coffre d'identifiants sous le nom donné par `compte` (Cloudflare : `cloudflare-compte`). Rien n'est écrit en dur.
"""
import datetime as dt
import os
import tomllib
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
FICHIER = Path(os.environ.get("IA_REGLAGES", RACINE / "services.toml"))


class Fournisseur(dict):
    """Réglages d'un fournisseur ; « {compte} » des adresses remplacé à la lecture (coffre d'identifiants)."""
    ADRESSES = ("adresse", "adresse_run")

    def __getitem__(self, cle_):
        valeur = super().__getitem__(cle_)
        if cle_ in self.ADRESSES and isinstance(valeur, str) and "{compte}" in valeur:
            from .cles import cle
            nom = super().get("compte", "")
            if not nom:
                raise RuntimeError("adresse avec {compte} mais aucun nom « compte » dans services.toml")
            valeur = valeur.replace("{compte}", cle(nom))
        return valeur

    def get(self, cle_, defaut=None):
        return self[cle_] if cle_ in self else defaut


class Reglages:
    def __init__(self, donnees: dict):
        self.d = donnees
        g = donnees.get("general", {})
        self.classe_B_ouverte = bool(g.get("classe_B_ouverte", False))
        self.sortie_max = int(g.get("sortie_max", 2000))
        self.dossier_prive = Path(os.path.expanduser(os.environ.get("IA_PRIVE") or g.get("dossier_prive", "~/.ia-prive")))
        self.fraicheur_jours = int(g.get("fraicheur_jours", 90))
        self.seuil_detection = float(g.get("seuil_detection", 0.3))
        # appels en classe B qui tournent en même temps (mémoire : environ 2,9 Go chacun) ; les suivants attendent
        self.classe_B_simultanes = max(1, int(g.get("classe_B_simultanes", 3)))
        self.fournisseurs = {n: Fournisseur(f) for n, f in donnees.get("fournisseurs", {}).items()}
        self.modeles = donnees.get("modeles", {})
        self.taches = donnees.get("taches", {})
        self.retires = donnees.get("retires", {})   # nom -> raison du retrait
        # plafond de classe par dossier d'appel (ia/plafond.py) : éteint, la décision est seulement notée au journal
        p = donnees.get("plafond", {})
        self.plafond_actif = p.get("actif", False) is True
        # sections qui n'envoient jamais rien, quel que soit le bloc (noms de dossier, casse ignorée)
        self.sections_refusees = [str(s) for s in p.get("sections_refusees", [])]

    def modele(self, nom: str) -> dict:
        m = dict(self.modeles[nom])
        m["nom"] = nom
        m["f"] = self.fournisseurs[m["fournisseur"]]
        return m

    def ordre(self, tache: str) -> list[str]:
        return list(self.taches.get(tache, []))

    def admet(self, nom: str, classe: str, aujourd_hui: dt.date | None = None) -> bool:
        """Le service admet-il cette classe ? Classe B : verrou ouvert et politique relue depuis moins de N jours."""
        f = self.fournisseurs[self.modeles[nom]["fournisseur"]]
        if classe not in f.get("classes", []):
            return False
        if classe == "B":
            if not self.classe_B_ouverte:
                return False
            try:   # vide ou absente : politique jamais lue, classe B fermée pour ce service
                date = dt.date.fromisoformat(f.get("politique_verifiee") or "")
            except ValueError:
                return False
            jour = aujourd_hui or dt.date.today()
            if (jour - date).days > self.fraicheur_jours:
                return False
        return True


def charger(chemin: Path | None = None) -> Reglages:
    chemin = chemin or Path(os.environ.get("IA_REGLAGES", FICHIER))
    with open(chemin, "rb") as fh:
        return Reglages(tomllib.load(fh))
