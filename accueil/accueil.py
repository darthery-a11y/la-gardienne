"""Accueil de La gardienne au premier démarrage : partie déterministe de la procédure accueil/ACCUEIL.md.

Claude lit ACCUEIL.md et lance ces commandes ; chaque commande qui écrit montre d'abord ce qu'elle ferait avec
--essai, puis demande une confirmation (sans terminal pour répondre, comme sous Claude : relancer avec --oui après
l'accord de l'utilisateur). Tout fichier existant remplacé est d'abord sauvegardé.

Usage (depuis le dossier du dépôt, ou <gardienne>/modele une fois le dépôt placé) :
  python accueil/accueil.py etat                     où en est l'installation, prochaine étape et sa commande
  python accueil/accueil.py detecter                 environnement neuf ou déjà utilisé (lecture seule)
  python accueil/accueil.py chemins --auto [--avec-atelier]
  python accueil/accueil.py chemins --racine DIR [--gardienne NOM|DIR] [--atelier NOM|DIR]
                                                     crée les dossiers et écrit la configuration
  python accueil/accueil.py placer                   copie le dépôt (historique git compris) dans <gardienne>/modele ;
                                                     dépôt sans historique (ZIP) : git init et premier commit
                                                     (git absent : son installation est proposée)
  python accueil/accueil.py point-de-retour          environnement déjà utilisé : point de retour avant les règles
  python accueil/accueil.py sections                 crée la gardienne (et l'atelier s'il est prévu) depuis modeles/
  python accueil/accueil.py session SECTION ID [--nom NOM]
                                                     enregistre l'id de session dans client/sessions.txt, régénère
                                                     REGISTRE.md et les enregistre dans l'historique git
  python accueil/accueil.py ia [--classe-b]          installe l'outil ia dans <atelier>/aiguilleur, puis « ia etat »
  python accueil/accueil.py comptes                 clés présentes ou absentes (jamais leur valeur)
  python accueil/accueil.py cle NOM                  saisie masquée d'une clé dans le coffre d'identifiants
                                                     (NOM : gemini, groq, cloudflare-compte, cloudflare-jeton,
                                                     ou cloudflare pour les deux) ; à lancer dans un vrai terminal
  python accueil/accueil.py tester SERVICE           appel de vérification sans dépense (gemini, groq, cloudflare)
  python accueil/accueil.py oublier SERVICE          retire du coffre la clé d'un service (gemini, groq, cloudflare :
                                                     identifiant de compte et jeton) ; essai, puis accord
  python accueil/accueil.py anciennes [--retirer]     anciennes règles gardées actives pendant la régularisation
                                                     (environnement existant) ; --retirer : fin de la régularisation
  python accueil/accueil.py retirer-atelier          atelier sans outil ia : retiré de la configuration et du bloc ia
                                                     (dossier gardé, rien supprimé)
  python accueil/accueil.py marquer ETAPE fait|refuse|a-faire [--note TEXTE]
  python accueil/accueil.py fin                      récapitulatif ; marque l'accueil fini
Options communes : --essai (montre sans rien faire), --oui (accord déjà donné), --home DIR (dossier personnel,
pour les tests ; autre que le vrai : generer_registre.py et les commandes de contrôle données
reçoivent les fichiers de ce dossier, jamais ceux du vrai poste). Configuration : ~/.la-gardienne/installation.json (ou fichier nommé par LA_GARDIENNE_CONFIG).
Coffre d'essai : avec --home (autre que le vrai dossier personnel), LA_GARDIENNE_CONFIG ou LA_GARDIENNE_COFFRE=faux,
comptes, cle, tester et oublier n'ouvrent jamais le vrai coffre d'identifiants : ils utilisent un faux coffre (fichier
coffre-essai.json à côté de la configuration) et tester n'appelle aucun service. LA_GARDIENNE_COFFRE=vrai rend le
vrai coffre (essai délibéré).
Code de sortie : 0 si la commande va au bout, 1 si elle s'arrête ou refuse, 2 si un test de clé échoue.
Tests : python accueil/test_accueil.py
"""
import argparse
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

ICI = Path(__file__).resolve().parent
DEPOT = ICI.parent
sys.path.insert(0, str(DEPOT))
import installer  # noqa: E402  (configuration, anciennes règles et options d'essai partagées)

SERVICE_COFFRE = "ia-gratuites"  # interface fixe avec l'outil ia
NOMS_COFFRE = ("gemini", "groq", "cloudflare-compte", "cloudflare-jeton")
NOM_ATELIER = "Better Claude"
NOM_GARDIENNE = "gardienne"
DOSSIER_IA = "aiguilleur"
# PyTorch de la classe B : version testée, en version processeur (outils/ia/MODE-EMPLOI.md, installation)
TORCH = ("torch==2.7.1", "--index-url", "https://download.pytorch.org/whl/cpu")
# (étape, intitulé, partie d'ACCUEIL.md)
ETAPES = [
    ("chemins", "Chemins et configuration", "2"),
    ("placer", "Dépôt placé dans <gardienne>/modele", "3"),
    ("retour", "Point de retour avant l'installation (environnement déjà utilisé)", "4"),
    ("regles", "Règles installées (installer.py)", "4"),
    ("sections", "Sections créées", "5"),
    ("sessions", "Sessions créées et enregistrées", "6"),
    ("imports", "Imports externes approuvés", "7"),
    ("evaluation", "Évaluation des règles (tâches planifiées)", "8"),
    ("mesure", "Contrôle quotidien de l'outil de mesure (tâche planifiée, recommandé)", "8"),
    ("ajout", "Programme d'ajout automatique de règles et son contrôle quotidien (facultatif)", "8"),
    # outil ia avant les comptes : son environnement apporte keyring, absent du Python du système
    ("ia", "Outil ia installé", "9"),
    ("comptes", "Comptes des IA gratuites", "10"),
    ("fin", "Fin de l'accueil", "11"),
    ("regularisation", "Régularisation des anciennes règles", "12"),
]
NOMS_ETAPES = [e[0] for e in ETAPES]
REGLE_FIN = "fin"


class Arret(Exception):
    pass


# Dossiers que l'application Claude range elle-même dans ~/.claude/skills (skills fournis par l'application,
# synchronisés depuis le compte) : ni skills personnels, ni à copier dans un point de retour.
DOSSIERS_SKILLS_APPLICATION = {"synced"}


def skills_personnels(dossier_skills):
    """Sous-dossiers de ~/.claude/skills écrits par l'utilisateur ; sans les dossiers de l'application (« synced »,
    sauf s'il contient un SKILL.md : c'est alors un vrai skill de ce nom)."""
    d = Path(dossier_skills)
    if not d.is_dir():
        return []
    return sorted((p for p in d.iterdir() if p.is_dir() and not (p.name in DOSSIERS_SKILLS_APPLICATION
                                                                 and not (p / "SKILL.md").exists())),
                  key=lambda p: p.name)


# --- petit lecteur TOML (Python 3.10 n'a pas tomllib) -----------------------------------------------------
def _valeur(brut):
    brut = brut.strip()
    if brut in ("true", "false"):
        return brut == "true"
    if brut.startswith('"'):
        m = re.fullmatch(r'"((?:[^"\\]|\\.)*)"', brut)
        if not m:
            raise ValueError(f"texte mal formé : {brut[:60]}")
        return m.group(1).replace('\\"', '"').replace("\\\\", "\\")
    if brut.startswith("["):
        corps, elems = brut[1:-1], []
        for m in re.finditer(r'"((?:[^"\\]|\\.)*)"', corps):
            elems.append(m.group(1).replace('\\"', '"').replace("\\\\", "\\"))
        return elems
    if re.fullmatch(r"-?\d+", brut):
        return int(brut)
    raise ValueError(f"valeur non prise en charge : {brut[:60]}")


def _sans_commentaire(ligne):
    dans, i = False, 0
    while i < len(ligne):
        c = ligne[i]
        if c == "\\" and dans:
            i += 2
            continue
        if c == '"':
            dans = not dans
        elif c == "#" and not dans:
            return ligne[:i]
        i += 1
    return ligne


def lire_toml_simple(texte):
    """Sous-ensemble utilisé ici : [[tableaux]], [table], clé = texte, booléen, entier, liste de textes."""
    racine, courant, tampon = {}, None, ""
    courant = racine
    for ligne in texte.splitlines():
        ligne = _sans_commentaire(ligne).strip()
        if tampon:
            tampon += " " + ligne
            if tampon.count("[") > tampon.count("]"):
                continue
            ligne, tampon = tampon, ""
        if not ligne:
            continue
        m = re.fullmatch(r"\[\[\s*([\w-]+)\s*\]\]", ligne)
        if m:
            courant = {}
            racine.setdefault(m.group(1), []).append(courant)
            continue
        m = re.fullmatch(r"\[\s*([\w-]+)\s*\]", ligne)
        if m:
            courant = racine.setdefault(m.group(1), {})
            continue
        cle, _, val = ligne.partition("=")
        if not _:
            raise ValueError(f"ligne non comprise : {ligne[:60]}")
        if val.strip().startswith("[") and val.count("[") > val.count("]"):
            tampon = ligne
            continue
        courant[cle.strip()] = _valeur(val)
    return racine


def lire_toml(chemin):
    texte = Path(chemin).read_bytes().decode("utf-8")
    try:
        import tomllib
        return tomllib.loads(texte)
    except ImportError:
        return lire_toml_simple(texte)


# --- extérieur (remplacé par une simulation dans les tests) -----------------------------------------------
class CoffreEssai:
    """Faux coffre d'identifiants (fichier JSON) des environnements d'essai : le vrai coffre n'est jamais ouvert."""

    def __init__(self, fichier):
        self.fichier = Path(fichier)

    def _lire(self):
        try:
            return json.loads(self.fichier.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def get_password(self, service, nom):
        return self._lire().get(f"{service}/{nom}")

    def set_password(self, service, nom, valeur):
        v = self._lire()
        v[f"{service}/{nom}"] = valeur
        self._ecrire(v)

    def delete_password(self, service, nom):
        v = self._lire()
        if f"{service}/{nom}" not in v:
            raise KeyError(nom)
        del v[f"{service}/{nom}"]
        self._ecrire(v)

    def _ecrire(self, v):
        self.fichier.parent.mkdir(parents=True, exist_ok=True)
        self.fichier.write_text(json.dumps(v, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def fichier_coffre_essai(home, env=None):
    """Faux coffre à utiliser, ou None pour le vrai : LA_GARDIENNE_COFFRE=vrai → vrai ; =faux, LA_GARDIENNE_CONFIG
    posée ou dossier personnel autre que le vrai (--home) → faux coffre, à côté de la configuration."""
    env = env or os.environ.get
    choix = (env("LA_GARDIENNE_COFFRE") or "").strip().lower()
    if choix == "vrai":
        return None
    try:
        autre_home = Path(home).resolve() != Path.home().resolve()
    except OSError:
        autre_home = True
    if choix == "faux" or env("LA_GARDIENNE_CONFIG") or autre_home:
        return installer.chemin_config(home, env).parent / "coffre-essai.json"
    return None


class Systeme:
    def __init__(self, coffre_essai=None):
        self.coffre_essai = Path(coffre_essai) if coffre_essai else None

    def confirmer(self, question):
        if not self.terminal():
            print("(pas de réponse possible ici : refusé ; relancer avec --oui après l'accord de l'utilisateur)")
            return False
        try:
            return input(f"{question} (o/N) : ").strip().lower() in ("o", "oui", "y", "yes")
        except EOFError:
            return False

    def terminal(self):
        """Vrai terminal : entrée ET sortie de console. L'entrée seule ne suffit pas : le périphérique nul de Windows,
        entrée des commandes lancées par Claude, répond « terminal » à isatty() ; la sortie, elle, y est redirigée."""
        try:
            return sys.stdin.isatty() and sys.stdout.isatty()
        except (AttributeError, ValueError):
            return False

    def saisie_masquee(self, invite):
        import getpass
        return getpass.getpass(invite)

    def coffre(self):
        """Module keyring, ou None s'il est absent ; faux coffre dans un environnement d'essai."""
        if self.coffre_essai:
            return CoffreEssai(self.coffre_essai)
        try:
            import keyring
            return keyring
        except ImportError:
            return None

    def http(self, url, entetes):
        req = urllib.request.Request(url, headers=entetes)
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return r.status, r.read(20000).decode("utf-8", errors="replace")
        except urllib.error.HTTPError as e:
            return e.code, e.read(2000).decode("utf-8", errors="replace")

    def lancer(self, cmd, cwd=None):
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=cwd)
        except OSError as e:
            return 1, str(e)
        return r.returncode, (r.stdout or "") + (r.stderr or "")

    def python(self):
        return sys.executable

    def trouver(self, programme):
        return shutil.which(programme)

    def windows(self):
        return os.name == "nt"

    def env(self, nom):
        return os.environ.get(nom, "")


# --- accueil ------------------------------------------------------------------------------------------------
class Accueil:
    def __init__(self, home, essai=False, oui=False, sys_=None, depot=DEPOT):
        self.home, self.essai, self.oui = Path(home), essai, oui
        self.s = sys_ or Systeme()
        self.depot = Path(depot)
        self.config = installer.chemin_config(self.home, self.s.env)
        self.cfg = installer.lire_config(self.config)
        self.horodatage = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")

    # sorties, accord, écriture
    def dire(self, statut, texte):
        print(f"{statut:<7}{texte}")

    def accord(self, action):
        if self.essai:
            self.dire("ESSAI", f"{action} (rien n'est fait)")
            return False
        if self.oui:
            self.dire("ACCORD", action)
            return True
        return self.s.confirmer(action + " ?")

    def ecrire(self, cible, texte):
        cible = Path(cible)
        cible.parent.mkdir(parents=True, exist_ok=True)
        cible.write_bytes(texte.encode("utf-8"))

    def sauvegarder(self, cible):
        """Copie d'un fichier existant avant remplacement, dans <gardienne>/sauvegardes/<date-heure>/accueil/."""
        base = Path(self.cfg["gardienne"]) if self.cfg.get("gardienne") else self.config.parent
        dest = base / "sauvegardes" / self.horodatage / "accueil" / Path(cible).name
        n = 1
        while dest.exists():
            n += 1
            dest = dest.with_name(f"{Path(cible).stem}-{n}{Path(cible).suffix}")
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(cible, dest)
        self.dire("SAUVE", f"{cible} → {dest}")

    def enregistrer(self):
        """La configuration est l'état de l'outil : mise à jour à chaque étape (sauvegardée seulement quand les
        chemins changent, par la commande chemins)."""
        installer.ecrire_config(self.config, self.cfg)

    def marquer(self, etape, statut="fait", note=""):
        if self.essai:
            return
        installer.marquer_etape(self.cfg, etape, statut, note)
        self.enregistrer()

    # chemins utiles
    def chemin(self, cle):
        v = self.cfg.get(cle)
        return Path(v) if v else None

    def modele(self):
        g = self.chemin("gardienne")
        return g / "modele" if g else None

    def source(self):
        """Dépôt de référence : <gardienne>/modele s'il est placé, sinon ce dépôt."""
        m = self.modele()
        return m if m and (m / "accueil" / "accueil.py").exists() else self.depot

    def commande(self, reste):
        return f'python "{self.source() / "accueil" / "accueil.py"}" {reste}'

    def commande_coffre(self, reste):
        """Commande d'une étape qui lit le coffre : avec le Python de l'outil ia (qui a keyring) s'il est installé."""
        py = self.python_ia()
        if py:
            return f'& "{py}" "{self.source() / "accueil" / "accueil.py"}" {reste}'
        return self.commande(reste)

    def sections_voulues(self):
        donnees = lire_toml(self.source() / "accueil" / "sections.toml")
        return [s for s in donnees.get("section", []) if self.cfg.get(s["cle"])]

    def fichier_sessions(self):
        m = self.modele()
        return m / "client" / "sessions.txt" if m else None

    def sessions_enregistrees(self):
        f = self.fichier_sessions()
        if not f or not f.exists():
            return {}
        res = {}
        for ligne in f.read_text(encoding="utf-8").splitlines():
            if ligne.startswith("#") or "·" not in ligne:
                continue
            parties = [p.strip() for p in ligne.split("·")]
            if len(parties) >= 2:
                res[parties[0]] = parties[1]
        return res

    # --- état ------------------------------------------------------------------------------------------
    def statut(self, etape):
        """(statut, date, note) ; statut : fait, refuse, sans-objet, a-faire."""
        marque = self.cfg.get("etapes", {}).get(etape, {})
        atelier = bool(self.cfg.get("atelier"))
        if etape in ("comptes", "ia") and not atelier and self.cfg.get("racine"):
            return "sans-objet", "", "pas d'atelier : outil ia non voulu"
        if etape in ("regularisation", "retour") and self.cfg.get("mode") == "neuf":
            return "sans-objet", "", "environnement neuf"
        if marque.get("statut") in ("fait", "refuse"):
            return marque["statut"], marque.get("date", ""), marque.get("note", "")
        auto = False
        if etape == "chemins":
            auto = bool(self.cfg.get("racine") and self.cfg.get("gardienne"))
        elif etape == "placer":  # copie faite et historique git présent (sinon placer le crée)
            auto = bool(self.modele() and (self.modele() / "accueil" / "accueil.py").exists()
                        and (self.modele() / ".git").exists())
        elif etape == "sections" and self.cfg.get("gardienne"):
            try:
                auto = all((Path(self.cfg[s["cle"]]) / "CLAUDE.md").exists() for s in self.sections_voulues())
            except (OSError, ValueError):
                auto = False
        elif etape == "sessions" and self.cfg.get("gardienne"):
            ens = self.sessions_enregistrees()
            try:
                auto = all(Path(self.cfg[s["cle"]]).name in ens for s in self.sections_voulues())
            except (OSError, ValueError):
                auto = False
        elif etape == "ajout":  # programme branché : un réglage hooks de ~/.claude cite ajout_contexte.py
            auto = self.ajout_branche()
        elif etape == "ia" and atelier:
            auto = (Path(self.cfg["atelier"]) / DOSSIER_IA / ".venv").is_dir()
        elif etape == "imports" and self.statut("sections")[0] == "fait" and not self.sections_a_approuver():
            return "sans-objet", "", "aucun import hors du dossier d'une section : rien à approuver"
        return ("fait", "", "constaté") if auto else ("a-faire", "", "")

    def ajout_branche(self):
        """Vrai si la clé hooks de ~/.claude/settings.json (ou settings.local.json) cite ajout_contexte.py."""
        for nom in ("settings.json", "settings.local.json"):
            try:
                d = json.loads((self.home / ".claude" / nom).read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if isinstance(d, dict) and "ajout_contexte.py" in json.dumps(d.get("hooks"), ensure_ascii=False):
                return True
        return False

    # --- imports hors du dossier (approbation dans un terminal) ----------------------------------------
    def imports_hors_dossier(self, dossier):
        """Cibles des lignes d'import du CLAUDE.md et du CLAUDE.local.md d'une section qui sortent de son dossier.
        Seules celles-là demandent l'approbation « Allow external CLAUDE.md file imports? » de Claude Code : un
        import vers un fichier du dossier (la gardienne et ses blocs, dans modele/blocs) se charge sans question."""
        dossier = Path(dossier)
        cibles = []
        for nom in ("CLAUDE.md", "CLAUDE.local.md"):
            f = dossier / nom
            if not f.exists():
                continue
            en_code = False
            for ligne in f.read_bytes().decode("utf-8", errors="replace").splitlines():
                s = ligne.strip()
                if s.startswith("```") or s.startswith("~~~"):
                    en_code = not en_code
                    continue
                if en_code:
                    continue
                for m in installer.IMPORT.finditer(re.sub(r"`[^`]*`", " ", ligne)):
                    brut = m.group(1).rstrip(".,;:)")
                    if not any(c in brut for c in "/\\.~"):
                        continue  # mention (@nom), pas un fichier
                    chemin = brut.replace("\\ ", " ")
                    if chemin.startswith("~"):
                        cible = self.home / chemin[1:].lstrip("/\\")
                    else:
                        cible = Path(chemin) if Path(chemin).is_absolute() else dossier / chemin
                    try:
                        cible.resolve().relative_to(dossier.resolve())
                    except ValueError:
                        cibles.append(cible)
        return cibles

    def sections_a_approuver(self):
        """[(section de sections.toml, dossier, cibles hors du dossier)] des sections dont un import sort du dossier."""
        res = []
        try:
            voulues = self.sections_voulues()
        except (OSError, ValueError):
            return res
        for s in voulues:
            d = Path(self.cfg[s["cle"]])
            cibles = self.imports_hors_dossier(d)
            if cibles:
                res.append((s, d, cibles))
        return res

    def anciennes_regles(self):
        """[(fichier des anciennes règles, fichier qu'il remplaçait)] notés dans la configuration par installer.py."""
        return [(Path(x["fichier"]), x.get("remplace", "?")) for x in self.cfg.get("anciennes_regles", [])
                if x.get("fichier")]

    def regularisation_en_cours(self):
        return self.statut("regularisation")[0] not in ("fait", "refuse", "sans-objet")

    def anciennes_absentes(self):
        """Fichiers d'anciennes règles notés mais absents tant que la régularisation dure : ces règles ne sont
        plus chargées (fichier déplacé ou supprimé hors de l'accueil)."""
        if not self.regularisation_en_cours():
            return []
        return [f for f, _ in self.anciennes_regles() if not f.exists()]

    def etat(self):
        print(f"Installation de La gardienne : état (configuration : {self.config}"
              f"{'' if self.config.exists() else ', absente'})")
        print(f"Mode : {self.cfg.get('mode', 'inconnu (fixé par la commande chemins)')}")
        for cle, nom in (("racine", "Racine"), ("gardienne", "Gardienne"), ("atelier", "Atelier")):
            print(f"{nom} : {self.cfg.get(cle) or ('aucun' if cle == 'atelier' and self.cfg.get('racine') else '—')}")
        print("Étapes :")
        prochaine = None
        for etape, intitule, partie in ETAPES:
            st, date, note = self.statut(etape)
            libelle = {"fait": "fait", "refuse": "refusé", "sans-objet": "sans objet", "a-faire": "à faire"}[st]
            print(f"  [{libelle}{' ' + date if date else ''}] {intitule}{' — ' + note if note else ''}")
            if st == "a-faire" and prochaine is None:
                prochaine = (etape, intitule, partie)
        presentes = [f for f, _ in self.anciennes_regles() if f.exists()] if self.regularisation_en_cours() else []
        for f in presentes:
            print(f"Anciennes règles gardées actives : {f} (temporaire, retiré à la fin de la régularisation)")
        absentes = self.anciennes_absentes()
        for f in absentes:
            print(f"ALERTE Anciennes règles ABSENTES : {f} — elles ne sont plus chargées. Le remettre depuis "
                  f"<gardienne>/sauvegardes/ (copie de l'ancien fichier) ou le point de retour, avant de continuer "
                  "la régularisation.")
        if prochaine is None:
            print("\nInstallation finie." + (" Régularisation : anciennes règles ci-dessus." if presentes else ""))
            return 0
        etape, intitule, partie = prochaine
        print(f"\nProchaine étape : {intitule} — accueil/ACCUEIL.md, partie {partie}")
        cmd = {
            "chemins": self.commande("detecter") + "  puis  " + self.commande("chemins --auto --essai"),
            "placer": self.commande("placer --essai"),
            "retour": self.commande("point-de-retour --essai"),
            "regles": f'python "{(self.modele() or self.depot) / "installer.py"}" --essai --sans taches --sans mesure '
                      '--sans ajout',
            "sections": self.commande("sections --essai"),
            "sessions": self.commande("session <dossier> <id> --essai"),
            "imports": f'python "{(self.modele() or self.depot) / "client" / "controle.py"}" --toutes'
                       + "".join(f' "{x}"' for x in installer.args_controle(self.home)),
            "evaluation": f'python "{(self.modele() or self.depot) / "installer.py"}" --seulement taches --essai',
            "mesure": f'python "{(self.modele() or self.depot) / "installer.py"}" --seulement mesure --essai',
            "ajout": f'python "{(self.modele() or self.depot) / "installer.py"}" --seulement ajout --essai',
            "comptes": self.commande_coffre("comptes"),
            "ia": self.commande("ia --essai"),
            "fin": self.commande("fin --essai"),
            "regularisation": "accueil/REGULARISATION.md",
        }[etape]
        print(f"Commande : {cmd}")
        if etape == "imports":
            a_approuver = self.sections_a_approuver()
            dossiers = {str(d) for _, d, _ in a_approuver}
            print("Approbation dans un terminal (ACCUEIL.md, partie 7), seulement pour ces dossiers :")
            for s, d, cibles in a_approuver:
                print(f"  {d} — import hors du dossier : {', '.join(str(c) for c in cibles[:3])}")
            for s in self.sections_voulues():
                if self.cfg[s["cle"]] not in dossiers:
                    print(f"  (sans objet : {self.cfg[s['cle']]} — ses imports restent dans son dossier, chargés "
                          "sans question)")
        return 0

    # --- détection -------------------------------------------------------------------------------------
    @staticmethod
    def code_projet(chemin):
        """Nom du dossier d'historique de Claude Code pour un dossier de travail (caractères non alphanumériques → -)."""
        return re.sub(r"[^A-Za-z0-9]", "-", str(chemin))

    def detecter(self, racines=()):
        """Retourne (mode, constats) ; lecture seule."""
        constats = []
        claude = self.home / ".claude"
        g = claude / "CLAUDE.md"
        if g.exists() and g.read_bytes().strip():
            constats.append(f"règles globales présentes : {g}")
        regles = claude / "rules"
        if regles.is_dir() and any(regles.glob("*.md")):
            constats.append(f"règles globales en fichiers séparés : {regles}")
        noms = [p.name for p in skills_personnels(claude / "skills")]
        if noms:
            constats.append(f"skills personnels : {', '.join(noms)}")
        for nom in ("agents", "commands"):
            d = claude / nom
            if d.is_dir() and any(d.iterdir()):
                constats.append(f"{nom} personnels : {d}")
        projets = claude / "projects"
        exclus = {self.code_projet(p) for p in (self.depot, self.depot.resolve())}
        if projets.is_dir():
            autres = [p for p in projets.iterdir() if p.is_dir() and p.name not in exclus]
            if autres:
                constats.append(f"historiques de sessions : {len(autres)} dossier(s) de travail déjà utilisé(s) "
                                f"({projets})")
        candidats = list(racines) or [self.home / "Claude Code"]
        if self.cfg.get("racine"):
            candidats.append(Path(self.cfg["racine"]))
        vus = set()
        for r in candidats:
            r = Path(r)
            if not r.is_dir() or r in vus:
                continue
            vus.add(r)
            regles = [r / "CLAUDE.md"] if (r / "CLAUDE.md").exists() else []
            regles += [d for d in sorted(r.iterdir()) if d.is_dir() and (d / "CLAUDE.md").exists()
                       or d.is_dir() and (d / "CLAUDE.local.md").exists()]
            regles = [x for x in regles if Path(x) not in (self.chemin("gardienne"), self.chemin("atelier"))]
            if regles:
                constats.append(f"dossiers avec des règles dans {r} : {len(regles)}")
        return ("existant" if constats else "neuf"), constats

    def cmd_detecter(self, racines):
        mode, constats = self.detecter(racines)
        print("Environnement " + ("NEUF : aucune règle, aucun skill, aucun historique de session d'avant."
                                  if mode == "neuf" else "DÉJÀ UTILISÉ :"))
        for c in constats:
            print(f"  - {c}")
        if mode == "existant":
            print("Rien n'est perdu : anciennes règles sauvegardées et gardées actives (dossiers de règles chargés "
                  "par Claude Code), puis inventaire et plan de régularisation (accueil/REGULARISATION.md), après "
                  "l'accueil.")
        return 0

    # --- chemins -----------------------------------------------------------------------------------------
    def cmd_chemins(self, auto, racine, gardienne, atelier, avec_atelier):
        if not auto and not racine:
            raise Arret("donner --auto ou --racine DIR.")
        racine = Path(racine).expanduser() if racine else self.home / "Claude Code"
        racine = racine.resolve()

        def dans_racine(v, defaut):
            if not v:
                return racine / defaut
            p = Path(v).expanduser()
            return (p if p.is_absolute() else racine / p).resolve()

        g = dans_racine(gardienne, NOM_GARDIENNE)
        a = dans_racine(atelier, NOM_ATELIER) if (atelier or avec_atelier) else None
        for nom, p in (("gardienne", g), ("atelier", a)):
            if p is not None and p.parent != racine:
                raise Arret(f"le dossier {nom} ({p}) doit être directement dans la racine ({racine}) : un dossier "
                            "de section est un sous-dossier direct de la racine.")
        if a is not None and a == g:
            raise Arret("la gardienne et l'atelier doivent être deux dossiers différents (un dossier, un rôle).")
        ancien = {k: self.cfg.get(k) for k in ("racine", "gardienne", "atelier")}
        nouveau = {"racine": str(racine), "gardienne": str(g), "atelier": str(a) if a else None}
        deja = [e for e in ("placer", "regles", "sections") if self.statut(e)[0] == "fait"]
        if ancien["racine"] and deja and (ancien["racine"], ancien["gardienne"]) != (nouveau["racine"], nouveau["gardienne"]):
            raise Arret(f"chemins déjà en service (étapes faites : {', '.join(deja)}) : la racine et la gardienne "
                        "ne se changent plus ici ; un dossier de section ne se déplace pas (sa mémoire est liée "
                        "à son chemin).")
        mode, constats = self.detecter([racine])
        print(f"Environnement : {mode}")
        print("Chemins nécessaires :")
        a_creer = []
        for nom, p, role in (("Racine", racine, "dossier qui contient toutes les sections"),
                             ("Gardienne", g, "section qui tient les règles ; le dépôt ira dans modele/"),
                             ("Atelier", a, "section de l'outil ia (IA gratuites)")):
            if p is None:
                print(f"  {nom} : aucun (outil ia non voulu)")
                continue
            etat = "existe" if p.exists() else "à créer"
            print(f"  {nom} : {p} — {role} ({etat})")
            if not p.exists():
                a_creer.append(p)
            elif nom != "Racine" and ((p / "CLAUDE.md").exists() or (p / "CLAUDE.local.md").exists()) \
                    and str(p) not in (ancien["gardienne"], ancien["atelier"]):
                raise Arret(f"{p} contient déjà des règles d'une autre section : choisir un autre nom (un dossier, "
                            "un rôle).")
        print(f"  Configuration : {self.config}")
        if not self.accord(f"Créer {len(a_creer)} dossier(s) et écrire la configuration"):
            return 0 if self.essai else 1
        for p in a_creer:
            p.mkdir(parents=True, exist_ok=True)
            self.dire("FAIT", f"dossier créé : {p}")
        if self.config.exists() and any(ancien.values()) and ancien != nouveau:
            dest = self.config.parent / "sauvegardes" / self.horodatage / self.config.name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(self.config, dest)
            self.dire("SAUVE", f"{self.config} → {dest}")
        self.cfg.update(nouveau)
        if a is None:  # interface : clé absente quand l'outil ia n'est pas voulu
            self.cfg.pop("atelier", None)
        self.cfg.setdefault("version", 1)
        self.cfg["mode"] = self.cfg.get("mode") or mode  # détecté une fois, avant que l'installation n'écrive
        self.cfg["depot_telecharge"] = str(self.depot)
        installer.marquer_etape(self.cfg, "chemins")
        self.enregistrer()
        self.dire("FAIT", f"configuration écrite : {self.config}")
        return 0

    def exiger_config(self):
        if not (self.cfg.get("racine") and self.cfg.get("gardienne")):
            raise Arret("chemins non choisis : lancer d'abord la commande chemins (ACCUEIL.md, partie 2).")

    # --- placer ------------------------------------------------------------------------------------------
    COMMIT_ZIP = "Dépôt téléchargé"

    def trouver_git(self):
        """Programme git, ou None ; absent → installation proposée (winget), après accord."""
        git = self.s.trouver("git")
        if git:
            return git
        self.dire("MANQUE", "git : nécessaire à l'historique des règles (publication, point de retour, restauration)")
        if not (self.s.windows() and self.s.trouver("winget")):
            print("Installer git (https://git-scm.com/downloads), rouvrir le terminal (ou quitter complètement l'application Claude, y compris son icône près de l'horloge, et la rouvrir), puis relancer : "
                  + self.commande("placer --essai"))
            return None
        if not self.accord("Installer git avec `" + " ".join(installer.WINGET_GIT) + "`"):
            return None
        code, out = self.s.lancer(installer.WINGET_GIT)
        if code != 0:
            self.dire("ÉCHEC", "installation de git : " + out.strip()[-300:])
            return None
        self.dire("FAIT", "git installé")
        # Le terminal en cours ne voit pas encore le nouveau chemin des commandes : emplacement par défaut.
        pf = self.s.env("ProgramFiles")
        defaut = Path(pf) / "Git" / "cmd" / "git.exe" if pf else None
        git = self.s.trouver("git") or (str(defaut) if defaut and defaut.exists() else None)
        if not git:
            print("git installé mais pas encore trouvé : rouvrir le terminal (ou quitter complètement l'application Claude, y compris son icône près de l'horloge, et la rouvrir), puis relancer : "
                  + self.commande("placer --essai"))
        return git

    def creer_historique(self, git, m):
        """git init et premier commit d'un dépôt copié sans historique (téléchargement en ZIP)."""
        for args in (["init", "-q"], ["add", "-A"],
                     ["-c", "user.name=La gardienne", "-c", "user.email=gardienne@local", "commit", "-q", "-m",
                      self.COMMIT_ZIP]):
            code, out = self.s.lancer([git, "-C", str(m), *args])
            if code != 0:
                raise Arret(f"git {args[0] if args[0] != '-c' else 'commit'} : " + out.strip()[-300:])
        self.dire("FAIT", f"historique git créé dans {m} (premier commit « {self.COMMIT_ZIP} »)")

    def cmd_placer(self):
        self.exiger_config()
        m = self.modele()
        deja = self.depot.resolve() == m.resolve() or (m / "accueil" / "accueil.py").exists()
        if not deja and m.exists() and any(m.iterdir()):
            raise Arret(f"{m} existe et n'est pas vide : le vider ou choisir une autre gardienne.")
        sans_git = not ((m if deja else self.depot) / ".git").exists()
        if deja:
            self.dire("OK", f"dépôt déjà placé : {m} (la suite se lance depuis là)")
        else:
            fichiers = [p for p in self.depot.rglob("*") if p.is_file() and "__pycache__" not in p.parts]
            taille = sum(p.stat().st_size for p in fichiers)
            print(f"Copie de {self.depot}\n     vers {m}\n  {len(fichiers)} fichier(s), {taille / 1e6:.1f} Mo"
                  + ("" if sans_git else " ; historique git compris (dossier .git copié : rien n'est perdu)"))
        git = None
        if sans_git:
            print("Dépôt sans historique git (téléchargé en ZIP) : la copie reçoit un historique neuf (git init, puis "
                  f"un premier commit « {self.COMMIT_ZIP} »), dont ont besoin la publication des règles, le point "
                  "de retour et la restauration.")
            git = self.trouver_git()
        if not deja:
            if self.accord(f"Copier le dépôt dans {m}"):
                shutil.copytree(self.depot, m, dirs_exist_ok=True,
                                ignore=shutil.ignore_patterns("__pycache__", ".venv", ".pytest_cache"))
                self.dire("FAIT", f"dépôt copié dans {m}")
            elif not self.essai:
                return 1
        if sans_git and (git or self.essai):  # en essai : la deuxième action est montrée aussi
            if not self.accord(f"Créer l'historique git de {m} (git init, premier commit « {self.COMMIT_ZIP} »)"):
                return 0 if self.essai else 1
            self.creer_historique(git, m)
        if self.essai:
            return 0
        if not (m / ".git").exists():
            print("Copie sans historique git : l'étape reste « à faire » ; relancer cette commande une fois git "
                  "installé (ou `marquer placer refuse` : publication, point de retour et restauration impossibles).")
            return 1
        self.marquer("placer")
        if not deja:
            print("La suite se lance depuis la copie : " + self.commande("etat"))
            print(f"Le dossier téléchargé ({self.depot}) ne sert plus ; ne rien y supprimer sans votre accord.")
        return 0

    # --- point de retour (environnement déjà utilisé) ---------------------------------------------------
    POINT = "avant-accueil"

    def cmd_point_de_retour(self):
        """Marqueur git sur modele/ et copie des fichiers de règles hors git, par sauvegardes/restaurer.py."""
        self.exiger_config()
        g, m = Path(self.cfg["gardienne"]), self.modele()
        script = m / "sauvegardes" / "restaurer.py"
        if not script.exists():
            raise Arret(f"{script} introuvable : placer d'abord le dépôt (partie 3).")
        if (g / "sauvegardes" / self.POINT).exists():
            self.dire("OK", f"point de retour déjà créé : {g / 'sauvegardes' / self.POINT}")
            self.marquer("retour")
            return 0
        if self.s.lancer(["git", "-C", str(m), "rev-parse", "HEAD"])[0] != 0:
            raise Arret(f"{m} n'a pas d'historique git (git absent ou dépôt sans commit) : pas de marqueur possible. "
                        "Lancer d'abord " + self.commande("placer --essai") + " puis --oui : il crée l'historique "
                        "(et propose d'installer git s'il manque).")
        claude = self.home / ".claude"
        # Skills : chaque skill personnel, jamais le dossier entier (l'application Claude y range ses propres skills,
        # des centaines de fichiers : « synced »).
        candidats = [claude / "CLAUDE.md", claude / "regles-a-la-demande.md", claude / "settings.json",
                     *skills_personnels(claude / "skills"), Path(self.cfg["racine"]) / "CLAUDE.md"]
        sources = [c for c in candidats if c.exists()]
        # Fichiers des anciennes règles et des skills de la gardienne créés ensuite par installer.py : notés absents,
        # pour qu'un retour en arrière les mette de côté (sinon les anciennes règles seraient chargées deux fois).
        bases = {"home": self.home, "racine": Path(self.cfg["racine"])}
        apres = [bases[b] / rel for b, rel, _ in installer.ANCIENS.values()]
        apres += [self.home / rel for _, b, rel in installer.COPIES if b == "home" and rel.startswith(".claude/skills/")]
        # réglages de Claude Code : écrits ensuite par installer.py (autorisations, programme d'ajout) s'ils n'existent pas
        apres.append(claude / "settings.json")
        sources += [c for c in apres if not c.exists() and not any(c.is_relative_to(s) for s in sources)]
        liste = g / "sauvegardes" / f"sources-{self.POINT}.txt"
        print(f"Point de retour « {self.POINT} » : marqueur git sur {m}, copie de {len(sources)} élément(s) :")
        for c in sources:
            print(f"  {c}" + ("" if c.exists() else " (absent : noté, mis de côté en cas de retour en arrière)"))
        print(f"  liste : {liste}\n  retour en arrière : python modele/sauvegardes/restaurer.py appliquer "
              f"{self.POINT} --oui (depuis {g})")
        if not self.accord("Créer le point de retour"):
            return 0 if self.essai else 1
        self.ecrire(liste, "# Fichiers hors git couverts par le point de retour de l'accueil\n"
                    + "".join(f"{c}\n" for c in sources))
        if self.s.lancer(["git", "-C", str(m), "rev-parse", "-q", "--verify", f"refs/tags/{self.POINT}"])[0] != 0:
            code, out = self.s.lancer(["git", "-C", str(m), "tag", self.POINT])
            if code != 0:
                raise Arret("marqueur git : " + out.strip()[-300:])
        code, out = self.s.lancer([self.s.python(), str(script), "creer", self.POINT, "--sources",
                                   str(liste.relative_to(g)), "--tag", self.POINT], cwd=str(g))
        print(out.strip()[-1500:])
        if code != 0:
            raise Arret(f"restaurer.py creer : code {code}")
        self.dire("FAIT", f"point de retour créé : {g / 'sauvegardes' / self.POINT}")
        self.marquer("retour")
        return 0

    # --- sections ----------------------------------------------------------------------------------------
    def imports_blocs(self, section, dossier):
        """Lignes d'import des blocs de la section dont la ligne « Clients : » nomme son dossier."""
        lignes, infos = [], []
        for bloc in section.get("blocs", []):
            f = self.source() / "blocs" / f"{bloc}.md"
            if not f.exists():
                infos.append(f"bloc {bloc} absent du dépôt : non importé")
                continue
            texte = f.read_bytes().decode("utf-8")
            clients = next((l.split(":", 1)[1] for l in texte.splitlines() if l.startswith("Clients :")), "")
            noms = {re.sub(r"\s*\(.*?\)", "", n).strip() for n in clients.split(",")}
            if dossier.name in noms:
                lignes.append(installer.ligne_import(self.modele() / "blocs" / f"{bloc}.md"))
            else:
                infos.append(f"bloc {bloc} non importé : « {dossier.name} » n'est pas sur sa ligne « Clients : » "
                             "(à décider avec la gardienne, puis ajouter la ligne d'import)")
        return lignes, infos

    def rendre(self, section, dossier):
        """{chemin relatif : texte} des fichiers du modèle de la section, chemins remplis."""
        base = self.source() / "accueil" / "modeles" / section["modele"]
        valeurs = {"<RACINE>": Path(self.cfg["racine"]).as_posix(), "<GARDIENNE>": Path(self.cfg["gardienne"]).as_posix(),
                   "<SECTION>": dossier.name}
        if self.cfg.get("atelier"):
            valeurs["<ATELIER>"] = Path(self.cfg["atelier"]).as_posix()
        imports, infos = self.imports_blocs(section, dossier)
        res = {}
        for f in sorted(base.rglob("*")):
            if not f.is_file():
                continue
            texte = f.read_bytes().decode("utf-8")
            for k, v in valeurs.items():
                texte = texte.replace(k, v)
            # \r toléré : modèle en fins de ligne Windows (clone sans .gitattributes) ; sortie toujours en LF
            texte = "\n".join(l for x in texte.split("\n")
                              for l in ((imports or []) if x.rstrip("\r") == "<IMPORTS>" else [x.rstrip("\r")]))
            res[f.relative_to(base).as_posix()] = texte
        return res, infos

    def cmd_sections(self):
        self.exiger_config()
        a_faire, laisses = [], []
        for s in self.sections_voulues():
            dossier = Path(self.cfg[s["cle"]])
            print(f"{s['nom']} : {dossier} — {s['role']}")
            fichiers, infos = self.rendre(s, dossier)
            for i in infos:
                self.dire("INFO", i)
            for rel, texte in fichiers.items():
                cible = dossier / rel
                if cible.exists():
                    if cible.read_bytes() == texte.encode("utf-8"):
                        self.dire("OK", f"{cible} déjà à jour")
                    else:
                        self.dire("OK", f"{cible} existe déjà : laissé tel quel")
                        laisses.append(cible)
                else:
                    self.dire("", f"  {cible} (créé)")
                    a_faire.append((cible, texte))
        if laisses:
            self.dire("INFO", "fichiers existants jamais remplacés ; comparer avec accueil/modeles/ si besoin")
        if not a_faire:
            self.marquer("sections")
            return 0
        if not self.accord(f"Créer ces {len(a_faire)} fichier(s) de section"):
            return 0 if self.essai else 1
        for cible, texte in a_faire:
            self.ecrire(cible, texte)
        self.dire("FAIT", f"{len(a_faire)} fichier(s) créés")
        self.marquer("sections")
        print("Ensuite : créer la session de chaque section (ACCUEIL.md, partie 6).")
        return 0

    # --- sessions ----------------------------------------------------------------------------------------
    def cmd_session(self, section, ident, nom):
        self.exiger_config()
        racine = Path(self.cfg["racine"])
        p = Path(section).expanduser()
        if p.is_absolute():  # chemin complet accepté s'il est sous la racine
            try:
                section = p.resolve().relative_to(racine.resolve()).as_posix()
            except ValueError:
                raise Arret(f"« {p} » n'est pas sous la racine {racine} : donner le dossier d'une section.")
        section = section.replace("\\", "/").strip("/")
        if not re.fullmatch(r"[^/·]+(/[^/·]+)?", section) or not (racine / section).is_dir():
            raise Arret(f"« {section} » n'est pas un dossier de section sous {racine} (nom du dossier, ou "
                        "section/bot).")
        if not re.fullmatch(r"[A-Za-z0-9_-]{6,}", ident):
            raise Arret(f"identifiant de session invalide : « {ident} » (lettres, chiffres, _ et - ; par exemple "
                        "local_… dans l'application de bureau).")
        f = self.fichier_sessions()
        if not f or not f.exists():
            raise Arret(f"{f} introuvable : placer d'abord le dépôt (partie 3).")
        nom = (nom or section).replace("·", "-").strip()
        ligne = f"{section} · {ident} · {nom}"
        lignes = [l.rstrip("\r") for l in f.read_bytes().decode("utf-8").split("\n")]
        idx = [i for i, l in enumerate(lignes) if not l.startswith("#") and l.split("·")[0].strip() == section]
        if idx and lignes[idx[0]] == ligne:
            self.dire("OK", f"session déjà enregistrée : {ligne}")
            self.dire_titre(racine / section, nom)
            return 0
        autres = [l for l in lignes if not l.startswith("#") and l.count("·") >= 2 and l.split("·")[1].strip() == ident]
        if autres and not idx:
            raise Arret(f"cet identifiant est déjà celui d'une autre section : {autres[0]} (un dossier, une session).")
        if idx:
            self.dire("", f"  remplace : {lignes[idx[0]]}")
            lignes[idx[0]] = ligne
        else:
            if lignes and lignes[-1] == "":
                lignes.insert(len(lignes) - 1, ligne)
            else:
                lignes.append(ligne)
        self.dire("", f"  {f} : {ligne}")
        git = self.s.trouver("git") if (self.modele() / ".git").exists() else None
        if git:
            self.dire("", "  puis : REGISTRE.md régénéré (generer_registre.py) ; les deux fichiers enregistrés dans "
                          "l'historique git de la gardienne (commit)")
        if not self.accord("Enregistrer cette session"):
            return 0 if self.essai else 1
        self.sauvegarder(f)
        self.ecrire(f, "\n".join(lignes))
        self.dire("FAIT", "session enregistrée")
        if git:
            self.enregistrer_git(git, f"Session enregistrée : {section}")
        self.dire_titre(racine / section, nom)
        if self.statut("sessions")[0] == "fait":
            self.marquer("sessions")
        return 0

    def titre_session(self, dossier, nom):
        """Titre à donner à la session d'une section : « La gardienne », le nom du dossier de l'atelier, sinon nom."""
        for cle, titre in (("gardienne", "La gardienne"), ("atelier", None)):
            v = self.chemin(cle)
            try:
                if v and v.resolve() == Path(dossier).resolve():
                    return titre or v.name
            except OSError:
                pass
        return nom

    def dire_titre(self, dossier, nom):
        """L'application titre une session d'après son premier message (« démarre ») : la renommer."""
        if self.essai:
            return
        t = self.titre_session(dossier, nom)
        print(f"Titre de la session : « {t} ». L'application l'a tiré du premier message ; renommer la session : "
              "Claude le fait s'il a un outil pour changer le titre d'une session, sinon l'utilisateur, par le menu "
              "« … » de la session dans la liste, si l'option apparaît.")

    def enregistrer_git(self, git, message):
        """Régénère REGISTRE.md, puis commite sessions.txt et REGISTRE.md (sinon restes.py les signale « non
        enregistrés »). Un échec est signalé sans arrêter : la session reste enregistrée."""
        m = self.modele()
        script = m / "generer_registre.py"
        fichiers = ["client/sessions.txt"]
        if script.exists():
            # approbations des imports : celles du dossier personnel donné (simulé en essai, jamais le vrai)
            code, out = self.s.lancer([self.s.python(), str(script), *installer.args_registre(self.home)], cwd=str(m))
            if code == 0:
                fichiers.append("REGISTRE.md")
            else:
                self.dire("ÉCART", "generer_registre.py : " + out.strip()[-300:])
        code, out = self.s.lancer([git, "-C", str(m), "add", "--", *fichiers])
        if code == 0:
            code, out = self.s.lancer([git, "-C", str(m), "-c", "user.name=La gardienne", "-c",
                                       "user.email=gardienne@local", "commit", "-q", "-m", message, "--", *fichiers])
        if code == 0:
            self.dire("FAIT", f"enregistré dans l'historique git : {', '.join(fichiers)}")
        elif "nothing" in out or "rien" in out:
            self.dire("OK", "historique git déjà à jour")
        else:
            self.dire("ÉCART", "commit : " + out.strip()[-300:])

    # --- comptes et clés ---------------------------------------------------------------------------------
    def services(self):
        return lire_toml(self.source() / "accueil" / "comptes.toml").get("service", [])

    def python_ia(self):
        a = self.chemin("atelier")
        if not a:
            return None
        py = a / DOSSIER_IA / ".venv" / ("Scripts/python.exe" if self.s.windows() else "bin/python")
        return py if py.exists() else None

    def sans_coffre(self, reste):
        py = self.python_ia()
        print("Le module keyring (coffre d'identifiants) manque dans ce Python.")
        if py:
            print(f"Utiliser le Python de l'outil ia, qui l'a : & \"{py}\" \"{self.source() / 'accueil' / 'accueil.py'}\" "
                  f"{reste}")
        else:
            print("Installer d'abord l'outil ia (ACCUEIL.md, partie 9 : il apporte keyring), puis relancer avec son "
                  "Python ; ou, si vous le décidez, `python -m pip install --user keyring`.")
        return 1

    def cmd_comptes(self):
        kr = self.s.coffre()
        if kr is None:
            return self.sans_coffre("comptes")
        if getattr(self.s, "coffre_essai", None):
            print(f"Coffre d'essai : {self.s.coffre_essai} (le vrai coffre d'identifiants n'est pas ouvert)")
        manque = 0
        for sv in self.services():
            etats = []
            for n in sv["noms_coffre"]:
                try:
                    present = bool(kr.get_password(SERVICE_COFFRE, n))
                except Exception as e:  # coffre inaccessible
                    present = None
                    self.dire("ÉCART", f"coffre illisible pour {n} : {type(e).__name__}")
                etats.append(f"{n} : {'présente' if present else 'absente'}")
                manque += not present
            print(f"{sv['nom']} — {'; '.join(etats)}")
            print(f"    sert à : {sv['sert_a']}\n    coût : {sv['cout']}\n    adresse : {sv['adresse']}")
        print(f"\n{manque} clé(s) absente(s)." + (" Saisie : " + self.commande_coffre("cle <nom>") +
                                                   ", dans une fenêtre PowerShell." if manque else ""))
        return 0

    def cmd_cle(self, nom):
        noms = ["cloudflare-compte", "cloudflare-jeton"] if nom == "cloudflare" else [nom]
        if any(n not in NOMS_COFFRE for n in noms):
            raise Arret(f"nom inconnu : {nom} (gemini, groq, cloudflare-compte, cloudflare-jeton, cloudflare).")
        if self.essai:
            self.dire("ESSAI", f"saisie masquée de {', '.join(noms)} → coffre « {SERVICE_COFFRE} » (rien n'est fait)")
            return 0
        if not self.s.terminal():
            print("La saisie masquée demande un vrai terminal : ouvrir une fenêtre PowerShell et y lancer :\n  "
                  + self.commande_coffre(f"cle {nom}") + "\nLa clé ne passe jamais par la discussion.")
            return 1
        kr = self.s.coffre()
        if kr is None:
            return self.sans_coffre(f"cle {nom}")
        if getattr(self.s, "coffre_essai", None):
            print(f"Coffre d'essai : {self.s.coffre_essai} (le vrai coffre d'identifiants n'est pas ouvert)")
        for n in noms:
            if kr.get_password(SERVICE_COFFRE, n) and not self.s.confirmer(f"Une valeur existe déjà pour {n} : la remplacer"):
                self.dire("OK", f"{n} : gardée")
                continue
            valeur = self.s.saisie_masquee(f"{n} (collez, rien ne s'affiche, puis Entrée) : ").strip()
            if not valeur:
                self.dire("OK", f"{n} : rien saisi, rien changé")
                continue
            kr.set_password(SERVICE_COFFRE, n, valeur)
            self.dire("FAIT", f"{n} enregistrée dans le coffre d'identifiants (service {SERVICE_COFFRE})")
        return 0

    def cmd_oublier(self, service):
        """Retire du coffre la clé d'un service (cloudflare : identifiant de compte et jeton). Rien n'est affiché de
        la valeur ; essai, puis accord, comme les autres commandes qui écrivent."""
        noms = {"gemini": ["gemini"], "groq": ["groq"], "cloudflare": ["cloudflare-compte", "cloudflare-jeton"]}.get(service)
        if not noms:
            raise Arret("service inconnu : gemini, groq ou cloudflare.")
        kr = self.s.coffre()
        if kr is None:
            return self.sans_coffre(f"oublier {service}")
        if getattr(self.s, "coffre_essai", None):
            print(f"Coffre d'essai : {self.s.coffre_essai} (le vrai coffre d'identifiants n'est pas ouvert)")
        presents = [n for n in noms if kr.get_password(SERVICE_COFFRE, n)]
        for n in noms:
            if n not in presents:
                self.dire("OK", f"{n} : absente du coffre, rien à retirer")
        if not presents:
            return 0
        if not self.accord(f"Retirer du coffre d'identifiants (service {SERVICE_COFFRE}) : {', '.join(presents)}"):
            return 0 if self.essai else 1
        echecs = 0
        for n in presents:
            try:
                kr.delete_password(SERVICE_COFFRE, n)
                self.dire("FAIT", f"{n} retirée du coffre")
            except Exception as e:  # coffre inaccessible ou valeur déjà partie
                echecs += 1
                self.dire("ÉCHEC", f"{n} : non retirée ({type(e).__name__})")
        if not echecs:
            print(f"Le service {service} ne sert plus jusqu'à une nouvelle clé : " + self.commande_coffre(f"cle {service}"))
        return 1 if echecs else 0

    def cmd_tester(self, service):
        if service not in ("gemini", "groq", "cloudflare"):
            raise Arret("service inconnu : gemini, groq ou cloudflare.")
        kr = self.s.coffre()
        if kr is None:
            return self.sans_coffre(f"tester {service}")
        lire = lambda n: kr.get_password(SERVICE_COFFRE, n) or ""  # noqa: E731
        if service == "gemini":
            cle = lire("gemini")
            url, ent, secrets = ("https://generativelanguage.googleapis.com/v1beta/models?pageSize=1",
                                 {"x-goog-api-key": cle}, [cle])
        elif service == "groq":
            cle = lire("groq")
            url, ent, secrets = "https://api.groq.com/openai/v1/models", {"Authorization": f"Bearer {cle}"}, [cle]
        else:
            compte, jeton = lire("cloudflare-compte"), lire("cloudflare-jeton")
            cle = compte and jeton
            url = f"https://api.cloudflare.com/client/v4/accounts/{compte}/ai/models/search?per_page=1"
            ent, secrets = {"Authorization": f"Bearer {jeton}"}, [compte, jeton]
        if not cle:
            print(f"Clé absente pour {service} : " + self.commande_coffre(f"cle {service}"))
            return 2
        if self.essai:
            self.dire("ESSAI", f"appel de vérification {url.split('?')[0].replace(secrets[0], '<compte>')} "
                               "(rien n'est fait)")
            return 0
        if getattr(self.s, "coffre_essai", None):
            self.dire("ESSAI", f"coffre d'essai ({self.s.coffre_essai}) : aucun appel à {service} (clé factice)")
            return 0
        try:
            code, corps = self.s.http(url, {**ent, "User-Agent": "la-gardienne-accueil"})
        except (urllib.error.URLError, OSError) as e:
            print(f"ÉCHEC  {service} : pas de réponse ({type(e).__name__}) ; vérifier la connexion.")
            return 2
        for x in secrets:
            if x:
                corps = corps.replace(x, "<masqué>")
        if code == 200:
            self.dire("OK", f"{service} : clé acceptée (vérification sans génération)")
            return 0
        raison = {400: "requête refusée (clé mal formée ?)", 401: "clé refusée", 403: "accès refusé (droits du jeton "
                  "ou identifiant de compte ?)", 404: "introuvable (identifiant de compte ?)", 429: "trop d'appels, "
                  "réessayer plus tard"}.get(code, "réponse inattendue")
        print(f"ÉCHEC  {service} : code {code}, {raison}. Détail : {corps.strip()[:200]}")
        return 2

    # --- outil ia ----------------------------------------------------------------------------------------
    def tailles_ia(self, src):
        """Lignes du mode d'emploi qui donnent une taille d'installation (Mo, Go)."""
        f = src / "MODE-EMPLOI.md"
        if not f.exists():
            return []
        res, partie = [], ""
        for l in f.read_text(encoding="utf-8").splitlines():
            if l.startswith("#"):
                partie = l
            elif re.search(r"\d\s*(Mo|Go)\b", l) and re.search(r"(?i)install", partie + l):
                res.append(re.sub(r"\s*\|\s*", " | ", l.strip().strip("|")).strip())
        return res[:6]

    def cmd_ia(self, classe_b):
        self.exiger_config()
        if not self.cfg.get("atelier"):
            raise Arret("pas d'atelier dans la configuration : l'outil ia n'a pas été voulu (partie 2, --atelier).")
        src = self.source() / "outils" / "ia"
        dest = Path(self.cfg["atelier"]) / DOSSIER_IA
        for f in ("ia.cmd", "requirements.txt"):
            if not (src / f).exists():
                raise Arret(f"{src / f} introuvable : outil ia absent du dépôt.")
        # (fichier de paquets, ou paquet avec options) ; classe B : PyTorch d'abord, version testée en version
        # processeur (MODE-EMPLOI.md : une version plus récente peut être bloquée par le contrôle d'applications)
        reqs = [src / "requirements.txt"]
        if classe_b:
            rb = src / "requirements-classe-b.txt"
            if rb.exists():
                reqs += [TORCH, rb]
            else:
                self.dire("INFO", "requirements-classe-b.txt absent : classe B non installable séparément ; voir "
                                  "MODE-EMPLOI.md")
        venv = dest / ".venv"
        py = venv / ("Scripts/python.exe" if self.s.windows() else "bin/python")
        deja = dest.exists() and any(dest.iterdir())
        if deja and not (dest / "ia.cmd").exists():
            raise Arret(f"{dest} existe et ne contient pas l'outil ia : rien n'est remplacé.")
        fichiers = [p for p in src.rglob("*") if p.is_file() and "__pycache__" not in p.parts]
        print(f"Outil ia : {src}\n     vers {dest}" + (" (déjà copié : copie sautée)" if deja else
              f"\n  {len(fichiers)} fichier(s), {sum(p.stat().st_size for p in fichiers) / 1e6:.1f} Mo"))
        print("  Environnement Python séparé : " + str(venv) + (" (existe)" if venv.exists() else " (à créer)"))
        print("  Paquets : " + ", ".join(" ".join(r) if isinstance(r, tuple) else r.name for r in reqs))
        tailles = self.tailles_ia(src)
        for t in tailles:
            print(f"  Taille (mode d'emploi) : {t}")
        if not tailles:
            print("  Taille du téléchargement : non indiquée par le mode d'emploi ; plusieurs centaines de Mo "
                  "possibles (hypothèse), surtout avec la classe B.")
        if not self.accord("Installer l'outil ia (copie, environnement, paquets, puis « ia etat »)"):
            return 0 if self.essai else 1
        if not deja:
            shutil.copytree(src, dest, ignore=shutil.ignore_patterns("__pycache__", ".venv", ".pytest_cache"))
            self.dire("FAIT", f"outil copié dans {dest}")
        if not py.exists():
            code, out = self.s.lancer([self.s.python(), "-m", "venv", str(venv)])
            if code != 0:
                raise Arret("création de l'environnement : " + out.strip()[-300:])
            self.dire("FAIT", f"environnement créé : {venv}")
        for r in reqs:
            quoi = " ".join(r) if isinstance(r, tuple) else r.name
            args = list(r) if isinstance(r, tuple) else ["-r", str(dest / r.name)]
            code, out = self.s.lancer([str(py), "-m", "pip", "install", *args], cwd=str(dest))
            if code != 0:
                raise Arret(f"installation de {quoi} : " + out.strip()[-300:])
            self.dire("FAIT", f"paquets installés : {quoi}")
        cmd = [str(dest / "ia.cmd"), "etat"] if self.s.windows() else [str(py), "-m", "ia", "etat"]
        code, out = self.s.lancer(cmd, cwd=str(dest))
        print(out.strip()[-1500:])
        if code != 0:
            self.dire("ÉCHEC", f"« ia etat » : code {code} ; voir {dest / 'MODE-EMPLOI.md'}")
            self.proposer_retrait_atelier()
            return 1
        self.dire("OK", "« ia etat » répond")
        if not self.cfg.get("ia_debut"):  # date de mise en service, lue par le relevé
            self.cfg["ia_debut"] = datetime.date.today().strftime("%d/%m/%Y")
        self.marquer("ia", note="classe B comprise" if classe_b else "classe A")
        return 0

    # --- anciennes règles (environnement déjà utilisé) --------------------------------------------------
    def cmd_anciennes(self, retirer):
        """Liste les fichiers des anciennes règles ; --retirer (fin de la régularisation) les déplace dans
        <gardienne>/sauvegardes/<date-heure>/anciennes-regles/ : plus chargés, rien supprimé."""
        anciennes = self.anciennes_regles()
        if not anciennes:
            print("Aucune ancienne règle gardée active (environnement neuf, ou --sans ancien à l'installation).")
            return 0
        for f, remplace in anciennes:
            print(f"{f} : {'présent (chargé par Claude Code)' if f.exists() else 'absent'} ; remplaçait {remplace}")
        if not retirer:
            return 0
        cibles = [f for f, _ in anciennes if f.exists()]
        print("Retirer ces fichiers rend inactives les anciennes règles : à faire seulement quand chacune a reçu sa "
              "destination (REGULARISATION.md). Ils sont déplacés dans les sauvegardes, pas supprimés.")
        base = Path(self.cfg["gardienne"]) if self.cfg.get("gardienne") else self.config.parent
        dest = base / "sauvegardes" / self.horodatage / "anciennes-regles"
        if cibles and not self.accord(f"Déplacer {len(cibles)} fichier(s) d'anciennes règles dans {dest}"):
            return 0 if self.essai else 1
        if self.essai:
            return 0
        for f in cibles:
            dest.mkdir(parents=True, exist_ok=True)
            cible = dest / f.name
            shutil.move(str(f), str(cible))
            self.dire("FAIT", f"{f} → {cible}")
        self.marquer("regularisation", note="anciennes règles retirées des dossiers de règles")
        return 0

    # --- atelier sans outil ia --------------------------------------------------------------------------
    def proposer_retrait_atelier(self):
        if not self.cfg.get("atelier"):
            return
        print("Sans l'outil ia, l'atelier laisse des renvois vers un outil absent (contrôle, restes). Proposer à "
              "l'utilisateur de le retirer de la configuration et du bloc ia (dossier gardé, rien supprimé) : "
              + self.commande("retirer-atelier --essai") + "  puis  " + self.commande("retirer-atelier --oui"))

    def cmd_retirer_atelier(self):
        self.exiger_config()
        a = self.chemin("atelier")
        if not a:
            self.dire("OK", "pas d'atelier dans la configuration")
            return 0
        if (a / DOSSIER_IA / ".venv").is_dir():
            raise Arret(f"l'outil ia est installé ({a / DOSSIER_IA}) : l'atelier est en service, rien n'est retiré.")
        m = self.modele()
        changes = {}
        # 1. Chemin de l'atelier remis générique (<ATELIER>) là où installer.py l'avait écrit.
        pa = a.as_posix()
        for f in sorted(m.rglob("*")):
            rel = f.relative_to(m).as_posix()
            if (not f.is_file() or f.suffix not in (".md", ".txt") or rel in installer.NON_REMPLACES
                    or rel.startswith(".git/") or rel.startswith(installer.NON_REMPLACES_DOSSIERS)):
                continue
            texte = f.read_bytes().decode("utf-8")
            if pa in texte:
                changes[f] = texte.replace(pa, "<ATELIER>")
        # 2. Atelier retiré de la ligne « Clients : » du bloc ia.
        bloc = m / "blocs" / "ia.md"
        if bloc.exists():
            texte = changes.get(bloc) or bloc.read_bytes().decode("utf-8")
            lignes = texte.split("\n")
            for i, l in enumerate(lignes):
                if l.startswith("Clients :"):
                    noms = [n.strip() for n in l.rstrip("\r")[len("Clients :"):].split(",") if n.strip()]
                    gardes = [n for n in noms if re.sub(r"\s*\(.*?\)", "", n).strip() != a.name]
                    if gardes != noms:
                        lignes[i] = "Clients : " + (", ".join(gardes) or "aucun") + ("\r" if l.endswith("\r") else "")
                    break
            if "\n".join(lignes) != bloc.read_bytes().decode("utf-8"):
                changes[bloc] = "\n".join(lignes)
        # 3. Import du bloc ia retiré du CLAUDE.local.md de l'atelier (le bloc ne le nomme plus).
        local = a / "CLAUDE.local.md"
        ligne_bloc = installer.ligne_import(m / "blocs" / "ia.md")
        nouveau_local = None
        if local.exists():
            texte = local.read_bytes().decode("utf-8")
            garde = [l for l in texte.split("\n") if l.rstrip("\r") != ligne_bloc]
            if len(garde) != len(texte.split("\n")):
                nouveau_local = "\n".join(garde)
        print(f"Atelier : {a} (dossier gardé tel quel, rien supprimé)")
        print(f"  configuration : clé « atelier » retirée ({self.config})")
        for f in changes:
            print(f"  {f} : " + ("atelier retiré de la ligne « Clients : »" if f == bloc and pa not in
                                 f.read_bytes().decode("utf-8") else "chemin de l'atelier remis en <ATELIER>"))
        if nouveau_local is not None:
            print(f"  {local} : import du bloc ia retiré (après sauvegarde)")
        git = self.s.trouver("git") if (m / ".git").exists() else None
        if changes and git:
            print("  puis : ces fichiers du dépôt enregistrés dans l'historique git de la gardienne (commit)")
        if not self.accord("Retirer l'atelier de la configuration et du bloc ia"):
            return 0 if self.essai else 1
        for f, texte in changes.items():
            self.ecrire(f, texte)
        if nouveau_local is not None:
            self.sauvegarder(local)
            self.ecrire(local, nouveau_local)
        if changes and git:
            rels = [f.relative_to(m).as_posix() for f in changes]
            code, out = self.s.lancer([git, "-C", str(m), "add", "--", *rels])
            if code == 0:
                code, out = self.s.lancer([git, "-C", str(m), "-c", "user.name=La gardienne", "-c",
                                           "user.email=gardienne@local", "commit", "-q", "-m",
                                           "Atelier retiré (outil ia non installé)", "--", *rels])
            self.dire("FAIT" if code == 0 else "ÉCART", "commit" + ("" if code == 0 else " : " + out.strip()[-300:]))
        self.cfg.pop("atelier", None)
        self.cfg.pop("ia_debut", None)
        self.enregistrer()
        self.dire("FAIT", "atelier retiré de la configuration : outil ia et comptes sans objet. Pour le remettre "
                          "plus tard : commande chemins avec --atelier, installer.py, puis ia.")
        return 0

    # --- marquer, fin ------------------------------------------------------------------------------------
    def cmd_marquer(self, etape, statut, note):
        if etape not in NOMS_ETAPES:
            raise Arret(f"étape inconnue : {etape} ({', '.join(NOMS_ETAPES)}).")
        if self.essai:
            self.dire("ESSAI", f"marquer {etape} : {statut} (rien n'est fait)")
            return 0
        if statut == "a-faire":
            self.cfg.get("etapes", {}).pop(etape, None)
            self.enregistrer()
        else:
            self.marquer(etape, statut, note)
        self.dire("FAIT", f"{etape} : {statut}")
        if etape == "ia" and statut == "refuse":
            self.proposer_retrait_atelier()
        return 0

    def cmd_fin(self):
        self.exiger_config()
        groupes = {"fait": [], "refuse": [], "sans-objet": [], "a-faire": []}
        for etape, intitule, _ in ETAPES:
            if etape in (REGLE_FIN, "regularisation"):
                continue
            st, _, note = self.statut(etape)
            groupes[st].append(intitule + (f" ({note})" if note and st != "fait" else ""))
        for st, titre in (("fait", "Fait"), ("refuse", "Refusé"), ("sans-objet", "Sans objet"), ("a-faire", "À faire")):
            if groupes[st]:
                print(f"{titre} :")
                for x in groupes[st]:
                    print(f"  - {x}")
        reg = self.statut("regularisation")[0]
        if reg == "a-faire":
            print("Ensuite : régularisation des anciennes règles par la gardienne (accueil/REGULARISATION.md) ; "
                  "anciennes règles gardées actives jusque-là.")
        if groupes["a-faire"]:
            print("\nAccueil non fini : traiter ou marquer refusées les étapes « à faire » (commande marquer).")
            return 1
        if not self.accord("Marquer l'accueil fini"):
            return 0 if self.essai else 1
        self.marquer(REGLE_FIN)
        self.dire("FAIT", "accueil fini")
        return 0


def main(argv=None, sys_=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    commun = argparse.ArgumentParser(add_help=False)
    commun.add_argument("--essai", action="store_true", help="montre sans rien faire")
    commun.add_argument("--oui", action="store_true", help="accord déjà donné par l'utilisateur")
    commun.add_argument("--home", default=str(Path.home()), help="dossier personnel (tests)")
    commun.add_argument("--depot", default=str(DEPOT), help=argparse.SUPPRESS)
    p = argparse.ArgumentParser(description="Accueil de La gardienne (voir accueil/ACCUEIL.md).")
    sp = p.add_subparsers(dest="commande", required=True)
    sp.add_parser("etat", parents=[commun])
    d = sp.add_parser("detecter", parents=[commun])
    d.add_argument("--racine", action="append", default=[])
    c = sp.add_parser("chemins", parents=[commun])
    c.add_argument("--auto", action="store_true")
    c.add_argument("--racine")
    c.add_argument("--gardienne")
    c.add_argument("--atelier")
    c.add_argument("--avec-atelier", action="store_true")
    sp.add_parser("placer", parents=[commun])
    sp.add_parser("sections", parents=[commun])
    sp.add_parser("point-de-retour", parents=[commun])
    s = sp.add_parser("session", parents=[commun])
    s.add_argument("section")
    s.add_argument("id")
    s.add_argument("--nom")
    sp.add_parser("comptes", parents=[commun])
    k = sp.add_parser("cle", parents=[commun])
    k.add_argument("nom")
    o = sp.add_parser("oublier", parents=[commun])
    o.add_argument("service", choices=["gemini", "groq", "cloudflare"])
    t = sp.add_parser("tester", parents=[commun])
    t.add_argument("service")
    i = sp.add_parser("ia", parents=[commun])
    i.add_argument("--classe-b", action="store_true")
    an = sp.add_parser("anciennes", parents=[commun])
    an.add_argument("--retirer", action="store_true")
    sp.add_parser("retirer-atelier", parents=[commun])
    m = sp.add_parser("marquer", parents=[commun])
    m.add_argument("etape")
    m.add_argument("statut", choices=["fait", "refuse", "a-faire"])
    m.add_argument("--note", default="")
    sp.add_parser("fin", parents=[commun])
    a = p.parse_args(argv)
    acc = Accueil(a.home, a.essai, a.oui, sys_ or Systeme(fichier_coffre_essai(a.home)), Path(a.depot))
    if a.essai and a.commande not in ("etat", "detecter", "comptes"):
        print("ESSAI : rien ne sera écrit ni installé.")
    try:
        return {
            "etat": lambda: acc.etat(),
            "detecter": lambda: acc.cmd_detecter([Path(r) for r in a.racine]),
            "chemins": lambda: acc.cmd_chemins(a.auto, a.racine, a.gardienne, a.atelier, a.avec_atelier),
            "placer": lambda: acc.cmd_placer(),
            "sections": lambda: acc.cmd_sections(),
            "point-de-retour": lambda: acc.cmd_point_de_retour(),
            "session": lambda: acc.cmd_session(a.section, a.id, a.nom),
            "comptes": lambda: acc.cmd_comptes(),
            "cle": lambda: acc.cmd_cle(a.nom),
            "tester": lambda: acc.cmd_tester(a.service),
            "oublier": lambda: acc.cmd_oublier(a.service),
            "ia": lambda: acc.cmd_ia(a.classe_b),
            "anciennes": lambda: acc.cmd_anciennes(a.retirer),
            "retirer-atelier": lambda: acc.cmd_retirer_atelier(),
            "marquer": lambda: acc.cmd_marquer(a.etape, a.statut, a.note),
            "fin": lambda: acc.cmd_fin(),
        }[a.commande]()
    except Arret as e:
        print(f"ARRÊT  {e}")
        if a.commande == "ia" and not a.essai:  # installation de l'outil en échec
            acc.proposer_retrait_atelier()
        return 1


if __name__ == "__main__":
    sys.exit(main())
