"""Plafond de classe par dossier d'appel.

Source unique : la ligne `Clients :` du bloc `ia.md` tenu par la gardienne (`<gardienne>/modele/blocs/ia.md`), lue à
chaque appel (aucune copie). Le dossier de travail du processus appelant (`ia.cmd` ne le change pas) est rapproché,
sans tenir compte de la casse et sous-dossiers compris, d'une section `<racine>/<section>/`.

Emplacements : lus dans le fichier d'installation `~/.la-gardienne/installation.json` (clés `racine` et `gardienne`),
ou dans le fichier désigné par la variable d'environnement LA_GARDIENNE_CONFIG (tests). Fichier absent, illisible ou
incomplet : refus (code 3), jamais un envoi.

Refus (code 3) : classe au-delà du plafond, section toujours refusée (`[plafond] sections_refusees` de services.toml),
dossier inconnu ou hors des sections clientes, dossier temporaire, installation non trouvée, bloc absent ou ligne mal
formée. L'interrupteur `[plafond] actif` de services.toml décide si la décision bloque ou est seulement notée au
journal.

BLOC et RACINE valent None (lecture du fichier d'installation) ; les tests peuvent les remplacer par monkeypatch.
"""
import json
import os
import re
from dataclasses import dataclass
from pathlib import Path

BLOC = None     # Path du bloc ia.md ; None : lu dans le fichier d'installation
RACINE = None   # Path du dossier des sections ; None : lu dans le fichier d'installation
ORDRE = {"A": 1, "B": 2}

_ELEMENT = re.compile(r"^(?P<nom>[^()]+?)\s*\((?P<classe>[AB])\)$")


class BlocInvalide(Exception):
    pass


class InstallationInvalide(Exception):
    pass


@dataclass
class Decision:
    section: str            # nom de la section, ou « inconnu », « temporaire »
    plafond: str = ""       # A ou B ; vide si refus avant de le connaître
    refus: str = ""         # message de refus ; vide si l'appel est admis
    seconde_passe_A: bool = False   # plafond au-delà de A : seconde passe du nettoyeur bloquante même en classe A

    def journal(self) -> str:
        """Résumé court, sans chemin : section, plafond, décision."""
        if self.refus:
            return f"refus ({self.section}{', plafond ' + self.plafond if self.plafond else ''})"
        return f"admis ({self.section}, plafond {self.plafond})" + (" ; seconde passe en A" if self.seconde_passe_A else "")


def fichier_installation() -> Path:
    """LA_GARDIENNE_CONFIG si elle est donnée, sinon ~/.la-gardienne/installation.json."""
    v = os.environ.get("LA_GARDIENNE_CONFIG")
    return Path(v).expanduser() if v else Path.home() / ".la-gardienne" / "installation.json"


def lire_installation() -> dict:
    """{'racine': Path, 'bloc': Path} depuis le fichier d'installation. InstallationInvalide sinon."""
    f = fichier_installation()
    try:
        donnees = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, ValueError) as e:
        raise InstallationInvalide(f"fichier d'installation illisible ou absent ({type(e).__name__})")
    if not isinstance(donnees, dict):
        raise InstallationInvalide("fichier d'installation mal formé")
    manque = [c for c in ("racine", "gardienne") if not isinstance(donnees.get(c), str) or not donnees.get(c).strip()]
    if manque:
        raise InstallationInvalide("fichier d'installation : clé(s) absente(s) : " + ", ".join(manque))
    return {"racine": Path(donnees["racine"]).expanduser(),
            "bloc": Path(donnees["gardienne"]).expanduser() / "modele" / "blocs" / "ia.md"}


def lire_plafonds(bloc: Path | None = None) -> dict:
    """{nom en minuscules : (nom, classe)} depuis la ligne `Clients :`. BlocInvalide si absent ou mal formé."""
    if bloc is None:
        bloc = BLOC or lire_installation()["bloc"]
    try:
        lignes = Path(bloc).read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError) as e:
        raise BlocInvalide(f"bloc des plafonds illisible ou absent ({type(e).__name__})")
    trouvees = [l for l in lignes if re.match(r"^\s*Clients\s*:", l)]
    if len(trouvees) != 1:
        raise BlocInvalide(f"bloc des plafonds : {len(trouvees)} ligne(s) « Clients : » au lieu d'une")
    contenu = trouvees[0].split(":", 1)[1].strip()
    plafonds = {}
    for element in contenu.split(","):
        m = _ELEMENT.match(element.strip())
        if not m:
            raise BlocInvalide("bloc des plafonds : ligne « Clients : » mal formée (attendu « Section (A), Section (B) »)")
        nom = m["nom"].strip()
        if nom.casefold() in plafonds:
            raise BlocInvalide(f"bloc des plafonds : section en double ({nom})")
        plafonds[nom.casefold()] = (nom, m["classe"])
    return plafonds


def _norm(p) -> str:
    return os.path.normcase(os.path.abspath(str(p))).rstrip("\\/").casefold()


def _sous(dossier: str, parent: str) -> bool:
    return dossier == parent or dossier.startswith(parent + os.sep)


def est_temporaire(dossier: str) -> bool:
    d = _norm(dossier)
    for var in ("TEMP", "TMP", "TMPDIR"):
        v = os.environ.get(var)
        if v and _sous(d, _norm(v)):
            return True
    return (os.sep + "appdata" + os.sep + "local" + os.sep + "temp" + os.sep) in (d + os.sep)


def dossier_appel() -> str:
    """Dossier de travail du processus appelant (remplacé dans les tests)."""
    return os.getcwd()


def decider(classe: str, dossier=None, bloc: Path | None = None, racine: Path | None = None,
            refusees=()) -> Decision:
    """Décision pour un appel de cette classe depuis ce dossier. refusees : sections toujours refusées."""
    brut = os.path.abspath(str(dossier or dossier_appel()))
    dossier = _norm(brut)
    if est_temporaire(dossier):
        return Decision("temporaire", refus="appel refusé : lancé depuis un dossier temporaire. Lancer `ia` depuis le "
                                            "dossier de sa section.")
    try:
        if racine is None:
            racine = RACINE or lire_installation()["racine"]
        if bloc is None and BLOC is None:
            bloc = lire_installation()["bloc"]
    except InstallationInvalide as e:
        return Decision("inconnu", refus=f"appel refusé : {e}. Lancer l'outil d'accueil ou prévenir la gardienne.")
    racine_n = _norm(racine)
    if not dossier.startswith(racine_n + os.sep):
        return Decision("inconnu", refus="appel refusé : dossier hors des sections clientes. Lancer `ia` depuis le "
                                         "dossier de sa section.")
    nom_dossier = Path(brut).parts[len(Path(os.path.abspath(str(racine))).parts)]
    if nom_dossier.casefold() in {s.casefold() for s in refusees}:
        return Decision(nom_dossier, refus=f"appel refusé : la section {nom_dossier} n'envoie jamais rien vers une "
                                           "IA gratuite.")
    try:
        plafonds = lire_plafonds(bloc)
    except (BlocInvalide, InstallationInvalide) as e:
        return Decision(nom_dossier, refus=f"appel refusé : {e}. Prévenir la gardienne.")
    if nom_dossier.casefold() not in plafonds:
        return Decision("inconnu", refus=f"appel refusé : la section « {nom_dossier} » n'est pas cliente de `ia` "
                                         "(ligne « Clients : » du bloc tenu par la gardienne).")
    nom, plafond = plafonds[nom_dossier.casefold()]
    if classe not in ORDRE or ORDRE[classe] > ORDRE[plafond]:
        return Decision(nom, plafond, refus=f"appel refusé : section {nom}, plafond {plafond}, classe demandée "
                                            f"{classe}.")
    return Decision(nom, plafond, seconde_passe_A=(plafond != "A" and classe == "A"))
