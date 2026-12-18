"""Installe La gardienne (Windows) : chemins des règles, fichiers de règles et skills, CLAUDE.md et CLAUDE.local.md de
la gardienne, réglage de lecture, dépendances, tâches planifiées, état des sections (REGISTRE.md), commit.

Usage, depuis le dossier du dépôt cloné :
  python installer.py            installation guidée : une confirmation avant chaque écriture ou installation
  python installer.py --essai    montre tout ce qui serait fait, sans rien écrire ni installer
  python installer.py --oui      accepte toutes les actions sans question (après accord de l'utilisateur sur la
                                 sortie de --essai ; c'est ainsi que Claude le lance pendant l'accueil)
Options : --racine DIR (dossier des sections)  --gardienne DIR (dossier de la gardienne, dans la racine)
          --atelier DIR (atelier de l'outil ia, facultatif : remplace <ATELIER>)
          --sans ETAPE (répétable : refuse cette action ; ETAPE parmi copie, chemins, regles, ancien, gardienne,
          lecture, context7, git, taches, mesure, ajout, registre, commit ; refus montré aussi en essai)
          --seulement taches (ne fait que les tâches planifiées de l'évaluation des règles)
          --seulement mesure (ne fait que la tâche planifiée du contrôle quotidien de l'outil de mesure,
          verifier_mesurer.py --quotidien, chaque jour à 9 h ; recommandée)
          --seulement ajout (ne fait que l'étape « ajout », facultative : programme d'ajout automatique de règles,
          branché dans ~/.claude/settings.json, clé hooks, et son contrôle quotidien, verifier_ajout.py --quotidien)
Lecture (étape « lecture ») : règles à la demande, adaptations de /clearprob, et estimer.py (lecture du script et
lancement par python "<chemin>" depuis toutes les sections).
          --garder-ancien (environnement déjà utilisé : l'ancien global et l'ancien <racine>/CLAUDE.md restent
          actifs, recopiés dans les dossiers de règles que Claude Code charge au démarrage de toute session :
          ~/.claude/rules/anciennes-regles-globales.md et <racine>/.claude/rules/anciennes-regles-communes.md ;
          implicite si la configuration dit mode « existant »)
          --home DIR (dossier personnel ; pour les tests. Autre que le vrai : generer_registre.py reçoit le fichier
          d'approbations de ce dossier, et le contrôle proposé ses options d'essai : rien n'est lu du vrai poste)
Chemins : options, sinon configuration de l'accueil (~/.la-gardienne/installation.json, ou le fichier nommé par la
variable LA_GARDIENNE_CONFIG), sinon demandés (défaut : tiré de l'emplacement du dépôt) ; avec --racine seule, la
gardienne est <racine>/gardienne (ou le nom du dossier parent du dépôt s'il s'appelle modele).
Tout fichier existant remplacé est d'abord sauvegardé dans <gardienne>/sauvegardes/<date-heure>/.
Sans terminal pour répondre (lancé par Claude) et sans --oui, chaque question vaut refus.
Code de sortie : 0 si l'installation (ou l'essai) va jusqu'au bout, 1 si elle s'arrête. Tests : python test_installer.py
"""
import argparse
import datetime
import fnmatch
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ICI = Path(__file__).resolve().parent
PYTHON_MIN = (3, 10)
LECTURE = "~/.claude/regles-a-la-demande.md"
CONTEXT7 = ["claude", "mcp", "add", "--scope", "user", "--transport", "http", "context7",
            "https://mcp.context7.com/mcp"]
# (fichier du dépôt, base de la destination : "home" ou "racine", chemin relatif de la destination)
COPIES = [
    ("comportement-general/CLAUDE-global.md", "home", ".claude/CLAUDE.md"),
    ("comportement-general/regles-a-la-demande.md", "home", ".claude/regles-a-la-demande.md"),
    ("clearprob/SKILL.md", "home", ".claude/skills/clearprob/SKILL.md"),
    ("skiller/SKILL.md", "home", ".claude/skills/skiller/SKILL.md"),
    ("commun/CLAUDE-commun.md", "racine", "CLAUDE.md"),
]
NON_REMPLACES = {"README.md", "ARCHITECTURE.md"}  # ils expliquent les noms <RACINE> et <GARDIENNE>
NON_REMPLACES_DOSSIERS = ("accueil/",)  # modèles remplis par accueil.py ; ACCUEIL.md explique les noms génériques
# Environnement déjà utilisé : ancien global et ancien commun gardés actifs pendant la régularisation, recopiés dans
# les dossiers de règles que Claude Code charge au démarrage de toute session (~/.claude/rules/*.md, et
# .claude/rules/*.md des dossiers parents du dossier de travail). Le global et le commun restent identiques à leur
# source : publier_module.py et controle.py n'ont aucun écart à attendre.
# (fichier remplacé) → (base, fichier des anciennes règles, intitulé)
ANCIENS = {("home", ".claude/CLAUDE.md"): ("home", ".claude/rules/anciennes-regles-globales.md", "globales"),
           ("racine", "CLAUDE.md"): ("racine", ".claude/rules/anciennes-regles-communes.md", "communes")}
ENTETE_ANCIEN = "temporaire, retiré par la gardienne à la fin de la régularisation"
APPROBATIONS = ".claude.json"  # approbations des imports : fichier de Claude Code, dans le dossier personnel
ETAPES_SANS = ("copie", "chemins", "regles", "ancien", "gardienne", "lecture", "context7", "git", "taches", "mesure",
               "ajout", "registre", "commit")
CONFIG_DEFAUT = ".la-gardienne/installation.json"


# --- configuration de l'accueil (partagée avec accueil/accueil.py) ------------------------------------
def chemin_config(home, env=None):
    """Fichier de configuration : variable LA_GARDIENNE_CONFIG si elle est posée, sinon <home>/.la-gardienne/…"""
    v = (env or os.environ.get)("LA_GARDIENNE_CONFIG")
    return Path(v) if v else Path(home) / CONFIG_DEFAUT


def lire_config(chemin):
    try:
        cfg = json.loads(Path(chemin).read_text(encoding="utf-8"))
        return cfg if isinstance(cfg, dict) else {}
    except (OSError, ValueError):
        return {}


def ecrire_config(chemin, cfg):
    chemin = Path(chemin)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_bytes((json.dumps(cfg, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))


def marquer_etape(cfg, etape, statut="fait", note=""):
    cfg.setdefault("etapes", {})[etape] = {"statut": statut, "date": datetime.date.today().strftime("%d/%m/%Y"),
                                           "note": note}


# --- dossier personnel d'essai ---------------------------------------------------------------------------
def home_simule(home):
    """Vrai si home n'est pas le vrai dossier personnel (essai, tests)."""
    try:
        return Path(home).resolve() != Path.home().resolve()
    except OSError:
        return True


def args_registre(home):
    """Options de generer_registre.py : fichier d'approbations du dossier personnel simulé (sinon le vrai serait lu)."""
    return ["--claude-json", str(Path(home) / APPROBATIONS)] if home_simule(home) else []


def args_controle(home):
    """Options de controle.py : dossier personnel, approbations et fiches de sessions du dossier simulé."""
    if not home_simule(home):
        return []
    return args_registre(home) + ["--home", str(home),
                                  "--sessions-dir", str(Path(home) / "AppData" / "Local" / "Claude-Data")]


# --- anciennes règles (environnement déjà utilisé) --------------------------------------------------------
def ligne_import(chemin):
    """Ligne @ comme la lit controle.py : chemin absolu à barres obliques (/), chaque espace précédé de \\.
    Des barres obliques inverses (C:\\...) rendent l'espace échappé ambigu : Claude Code ne charge pas le fichier."""
    return "@" + Path(chemin).as_posix().replace(" ", "\\ ")


IMPORT = re.compile(r"(?:(?<=\s)|^)@((?:\\ |[^\s`])+)")


def imports_absolus(texte, dossier):
    """Imports @ relatifs réécrits en chemins absolus, résolus depuis dossier (celui de l'ancien fichier) : le texte
    change de dossier, un import relatif ne résoudrait plus. Hors blocs et extraits de code ; mentions (@nom),
    chemins absolus et ~/ inchangés ; ponctuation finale gardée hors du chemin."""
    def absolu(m):
        brut = m.group(1)
        chemin = brut.rstrip(".,;:)")
        fin = brut[len(chemin):]
        nu = chemin.replace("\\ ", " ")
        if (not any(c in chemin for c in "/\\.") or nu.startswith(("~", "/", "\\"))
                or re.match(r"[A-Za-z]:", nu)):
            return m.group(0)
        return ligne_import(Path(os.path.normpath(Path(dossier) / nu))) + fin
    res, en_code = [], False
    for ligne in texte.split("\n"):
        s = ligne.strip()
        if s.startswith("```") or s.startswith("~~~"):
            en_code = not en_code
        if en_code or s.startswith("```") or s.startswith("~~~"):
            res.append(ligne)
            continue
        morceaux = ligne.split("`")  # morceaux impairs : extraits de code
        res.append("`".join(IMPORT.sub(absolu, x) if i % 2 == 0 else x for i, x in enumerate(morceaux)))
    return "\n".join(res)


def texte_ancien(actuel, origine, intitule):
    """Fichier des anciennes règles : en-tête, puis l'ancien contenu, imports relatifs rendus absolus."""
    return (f"# Anciennes règles {intitule} : {ENTETE_ANCIEN} (ancien {Path(origine).as_posix()})\n\n"
            + imports_absolus(actuel, Path(origine).parent))
FICHES = ["comportement-general/MODULE.md", "clearprob/MODULE.md"]
# (nom de la tâche, fichier .cmd, script et arguments, fichier de sortie, planification schtasks)
# schtasks n'accepte qu'un jour par tâche mensuelle (/d 1,16 est refusé) : une tâche par jour de relevé.
TACHES = [
    ("La gardienne - releve 1", "releve.cmd", ["releve_observations.py"], "releve.txt",
     ["/sc", "monthly", "/d", "1", "/st", "09:00"]),
    ("La gardienne - releve 16", "releve.cmd", ["releve_observations.py"], "releve.txt",
     ["/sc", "monthly", "/d", "16", "/st", "09:00"]),
    ("La gardienne - controle", "controle.cmd", ["client/controle.py", "--toutes"], "controle.txt",
     ["/sc", "weekly", "/d", "MON", "/st", "09:00"]),
]
# Contrôle quotidien de l'outil de mesure (étape « mesure », recommandée) : verifier_mesurer.py --quotidien vérifie
# que mesurer.py n'a pas été modifié et ne lit que les compteurs des historiques de sessions ; résultat dans
# modele/verification-mesurer.md, fenêtre d'alerte (msg.exe) en cas d'échec.
TACHE_MESURE = ("La gardienne - controle mesurer", "controle-mesurer.cmd", ["verifier_mesurer.py", "--quotidien"],
                "controle-mesurer.txt", ["/sc", "daily", "/st", "09:00"])
# Programme d'ajout automatique de règles (étape « ajout », facultative) : ajout_contexte.py, branché par la clé hooks
# de ~/.claude/settings.json (seul réglage de ce type permis : verifier_ajout.py le contrôle), et son contrôle
# quotidien, verifier_ajout.py --quotidien (résultat dans modele/verification-ajout.md, fenêtre d'alerte en cas d'échec).
TACHE_AJOUT = ("La gardienne - controle ajout", "controle-ajout.cmd", ["verifier_ajout.py", "--quotidien"],
               "controle-ajout.txt", ["/sc", "daily", "/st", "09:00"])
EXPLICATION_AJOUT = (
    "programme d'ajout automatique de règles (facultatif) : à chaque message envoyé, Claude Code passe le texte à "
    "ajout_contexte.py ; s'il contient un mot clé (installation, navigateur…), le programme ajoute au message la "
    "partie correspondante des règles lues au besoin (~/.claude/regles-a-la-demande.md), pour que Claude l'applique "
    "sans avoir à la chercher. Ce qu'il ne fait jamais : écrire un fichier, lire un autre fichier que ces règles, "
    "utiliser le réseau, lancer un programme, recopier le message, bloquer le message. Contrôle : verifier_ajout.py, "
    "chaque jour à 9 h (tâche planifiée) et à chaque contrôle des sections. Arrêt : retirer la clé \"hooks\" de "
    "~/.claude/settings.json.")
# --source winget : évite la source msstore, qui échoue sur une machine neuve (erreur de certificat 0x8a15005e).
# --accept-*-agreements : winget lancé par ce script n'affiche pas ses questions ; sur une machine neuve, il
# attendrait sans fin l'acceptation de ses conditions. L'accord de l'utilisateur est demandé juste avant.
WINGET_GIT = ["winget", "install", "--id", "Git.Git", "-e", "--source", "winget",
              "--accept-source-agreements", "--accept-package-agreements"]
WINGET_PYTHON = "winget install --id Python.Python.3.13 -e --source winget"
WINGET_CLAUDE = "winget install --id Anthropic.ClaudeCode -e --source winget"
AIDE_CLAUDE = ("Commande `claude` introuvable. Elle sert à approuver les imports externes, à ajouter Context7 et aux "
               "tests en session neuve. Pour l'ajouter, dans PowerShell : `irm https://claude.ai/install.ps1 | iex` "
               f"(ou `{WINGET_CLAUDE}`), puis rouvrir le terminal (ou quitter complètement l'application Claude, y compris son icône près de l'horloge, et la rouvrir) et relancer ce script.")
BLOC_GARDIENNE = "conception-regles.md"  # bloc importé par la gardienne si elle figure sur sa ligne « Clients : »
AIDE_CONTEXT7 = ("Context7 (facultatif, gratuit) : `claude mcp add --scope user --transport http context7 "
                 "https://mcp.context7.com/mcp`, ou dans Claude Code : `/plugin marketplace add upstash/context7` "
                 "puis `/plugin install context7@context7-marketplace`.")


class Arret(Exception):
    pass


class Systeme:
    """Tout ce qui touche à l'extérieur (questions, programmes, commandes), remplacé par une simulation dans les tests."""

    version = sys.version_info[:2]

    def demander(self, question, defaut):
        try:
            r = input(f"{question} [{defaut}] : ").strip().strip('"')
        except EOFError:  # pas de terminal pour répondre (lancé par Claude) : valeur par défaut
            print()
            r = ""
        return r or defaut

    def confirmer(self, question):
        try:
            return input(f"{question} (o/N) : ").strip().lower() in ("o", "oui", "y", "yes")
        except EOFError:  # pas de terminal : refus ; relancer avec --oui après l'accord de l'utilisateur
            print("(pas de réponse possible ici : refusé ; relancer avec --oui après accord)")
            return False

    def trouver(self, programme):
        return shutil.which(programme)

    def lancer(self, cmd):
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
        except OSError as e:
            return 1, str(e)
        return r.returncode, (r.stdout or "") + (r.stderr or "")

    def windows(self):
        return os.name == "nt"

    def env(self, nom):
        return os.environ.get(nom, "")

    def python(self):
        return sys.executable


class Installateur:
    def __init__(self, depot, racine, gardienne, home, essai, sys_, atelier=None, oui=False, sans=(),
                 garder_ancien=False, config=None, seulement=None):
        self.depot, self.racine, self.gardienne, self.home = Path(depot), Path(racine), Path(gardienne), Path(home)
        self.modele = self.gardienne / "modele"
        self.essai, self.s = essai, sys_
        self.atelier = Path(atelier) if atelier else None
        self.oui, self.sans, self.garder_ancien, self.seulement = oui, set(sans), garder_ancien, seulement
        self.config = Path(config) if config else None  # configuration de l'accueil (étapes marquées)
        self.anciens = []  # (fichier remplacé, fichier des anciennes règles) : anciennes règles gardées actives
        self.taches_ok = False
        self.mesure_ok = False
        self.ajout_etat = None  # (statut, note) de l'étape « ajout », noté dans la configuration de l'accueil
        self.horodatage = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        self.textes = {}  # fichier du dépôt -> texte après remplacement des chemins (sert aux copies)
        self.manuel = []  # étapes laissées à l'utilisateur, rappelées à la fin
        self.claude = None
        self.a_changer = False  # chemins remplacés dans le dépôt (commit à proposer)

    # --- sorties et actions -------------------------------------------------------------------------
    def dire(self, statut, texte):
        print(f"{statut:<6} {texte}")

    def refuse(self, etape):
        """Action refusée : l'étape va une fois à la liste « À faire à la main » (pas en essai)."""
        if not self.essai and etape not in self.manuel:
            self.manuel.append(etape)

    def accord(self, action, etape=None):
        """--sans ETAPE : refus, montré aussi en essai. En essai : montre l'action et répond non. --oui : accord.
        Sinon : question."""
        if etape in self.sans:
            self.dire("REFUS", f"{action} (--sans {etape})")
            return False
        if self.essai:
            self.dire("ESSAI", f"{action} (rien n'est fait)")
            return False
        if self.oui:
            self.dire("ACCORD", action)
            return True
        return self.s.confirmer(action + " ?")

    def ecrire(self, cible, texte):
        cible.parent.mkdir(parents=True, exist_ok=True)
        cible.write_bytes(texte.encode("utf-8"))

    def fichier_ancien(self, base, rel):
        """Fichier des anciennes règles qui remplace (base, rel) pendant la régularisation."""
        b, r, _ = ANCIENS[(base, rel)]
        return (self.home if b == "home" else self.racine) / r

    def sauvegarder(self, cible, base, rel):
        dest = self.gardienne / "sauvegardes" / self.horodatage / base / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(cible, dest)
        return dest

    # --- étapes -------------------------------------------------------------------------------------
    def verifier_python(self):
        v = self.s.version
        if tuple(v) < PYTHON_MIN:
            raise Arret(f"Python {v[0]}.{v[1]} : il faut Python {PYTHON_MIN[0]}.{PYTHON_MIN[1]} ou plus récent "
                        f"(`{WINGET_PYTHON}`).")
        self.dire("OK", f"Python {v[0]}.{v[1]}")

    def verifier_dossiers(self):
        if self.gardienne.parent != self.racine:
            raise Arret(f"le dossier de la gardienne ({self.gardienne}) doit être directement dans la racine "
                        f"({self.racine}) : les scripts calculent la racine depuis son emplacement.")
        if self.depot == self.modele:
            self.dire("OK", f"dépôt déjà en place : {self.modele}")
            return
        if self.modele.exists() and any(self.modele.iterdir()):
            raise Arret(f"{self.modele} existe déjà et n'est pas vide : lancez installer.py depuis ce dossier, "
                        "ou videz-le.")
        if self.accord(f"Copier le dépôt dans {self.modele}", "copie"):
            shutil.copytree(self.depot, self.modele, dirs_exist_ok=True,
                            ignore=shutil.ignore_patterns("__pycache__"))
            self.dire("FAIT", f"dépôt copié dans {self.modele}")
            self.depot = self.modele
        elif not self.essai:
            raise Arret("copie refusée : le dépôt doit être dans <gardienne>/modele/.")

    def verifier_logiciels(self):
        if self.s.trouver("git"):
            self.dire("OK", "git : " + self.s.lancer(["git", "--version"])[1].strip())
        elif self.s.windows() and self.s.trouver("winget"):
            self.dire("MANQUE", "git (obligatoire : historique des règles, publication)")
            if self.accord("Installer git avec `" + " ".join(WINGET_GIT) + "`", "git"):
                code, sortie = self.s.lancer(WINGET_GIT)
                self.dire("FAIT" if code == 0 else "ÉCHEC", "installation de git" + ("" if code == 0 else " : " + sortie.strip()[-200:]))
                if code == 0:
                    self.manuel.append("Rouvrir le terminal (ou quitter complètement l'application Claude, y compris son icône près de l'horloge) pour que git soit trouvé.")
            else:
                self.refuse("Installer git : https://git-scm.com/download/win")
        else:
            self.dire("MANQUE", "git (obligatoire)")
            self.manuel.append("Installer git : https://git-scm.com/downloads")
        self.claude = self.s.trouver("claude")
        if self.claude:
            self.dire("OK", "commande claude : " + self.s.lancer(["claude", "--version"])[1].strip())
        else:
            self.dire("MANQUE", AIDE_CLAUDE)
            self.manuel.append(AIDE_CLAUDE)
        # dossier personnel simulé : données de l'application cherchées dans ce dossier, jamais sur le vrai poste
        donnees = str(self.home / "AppData" / "Local") if home_simule(self.home) else self.s.env("LOCALAPPDATA")
        if donnees and (Path(donnees) / "Claude-Data").is_dir():
            self.dire("OK", "application de bureau Claude : données trouvées")
        else:
            self.dire("INFO", "application de bureau Claude non trouvée : elle sert aux sessions qui s'écrivent "
                              "entre elles et au contrôle des sessions (`controle.py --toutes`).")

    def remplacer_chemins(self):
        racine, gardienne = self.racine.as_posix(), self.gardienne.as_posix()
        aujourdhui = datetime.date.today().strftime("%d/%m/%Y")
        changes = {}
        for f in sorted(self.depot.rglob("*")):
            rel = f.relative_to(self.depot).as_posix()
            if (not f.is_file() or f.suffix not in (".md", ".txt") or rel in NON_REMPLACES or rel.startswith(".git/")
                    or rel.startswith(NON_REMPLACES_DOSSIERS)):
                continue
            texte = f.read_bytes().decode("utf-8")
            nouveau = texte.replace("<RACINE>", racine).replace("<GARDIENNE>", gardienne)
            if self.atelier:
                nouveau = nouveau.replace("<ATELIER>", self.atelier.as_posix())
            if rel in FICHES:
                nouveau = nouveau.replace("(déployée le JJ/MM/AAAA)", f"(déployée le {aujourdhui})")
            self.textes[rel] = nouveau
            if nouveau != texte:
                changes[rel] = nouveau
        self.a_changer = bool(changes)
        if not changes:
            self.dire("OK", "chemins des règles déjà remplacés")
            return
        atelier = f" ; <ATELIER> → {self.atelier.as_posix()}" if self.atelier else ""
        self.dire("INFO", f"<RACINE> → {racine} ; <GARDIENNE> → {gardienne}{atelier} ; date des fiches → {aujourdhui}")
        for rel in changes:
            self.dire("", f"  {rel}")
        if self.accord(f"Remplacer les chemins dans ces {len(changes)} fichier(s) du dépôt", "chemins"):
            for rel, texte in changes.items():
                self.ecrire(self.depot / rel, texte)
            self.dire("FAIT", f"{len(changes)} fichier(s) mis à jour")
        elif not self.essai:
            raise Arret("remplacement refusé : les règles copiées garderaient des chemins génériques.")

    def copier_regles(self):
        a_faire = []
        for src, base, rel in COPIES:
            texte = self.textes.get(src)
            if texte is None:
                texte = (self.depot / src).read_bytes().decode("utf-8")
            cible = (self.home if base == "home" else self.racine) / rel
            actuel = cible.read_bytes().decode("utf-8", errors="replace") if cible.exists() else None
            if actuel is not None and actuel == texte:
                self.dire("OK", f"{cible} déjà à jour")
                continue
            etat = "remplacé, après sauvegarde" if cible.exists() else "créé"
            self.dire("", f"  {src} → {cible} ({etat})")
            a_faire.append((cible, base, rel, texte, actuel))
        if not a_faire:
            return
        # Ancien fichier à garder actif : seulement s'il n'y a pas déjà de fichier d'anciennes règles (sinon le
        # fichier remplacé est une version précédente de la gardienne, pas une règle d'avant).
        anciens = [x for x in a_faire if x[4] is not None and (x[1], x[2]) in ANCIENS
                   and not self.fichier_ancien(x[1], x[2]).exists()]
        if anciens and self.garder_ancien:
            self.dire("INFO", "anciennes règles gardées actives : l'ancien contenu est recopié dans un dossier de "
                              "règles que Claude Code charge au démarrage de toute session (imports relatifs rendus "
                              "absolus) ; le nouveau fichier reste identique à sa source. Fichier temporaire, retiré "
                              "par la gardienne à la fin de la régularisation :")
            for x in anciens:
                self.dire("", f"  {x[0]} → {self.fichier_ancien(x[1], x[2])}")
        if self.accord(f"Copier ces {len(a_faire)} fichier(s) de règles et de skills", "regles"):
            garder = bool(anciens) and self.garder_ancien and self.accord(
                f"Garder actives les anciennes règles de {len(anciens)} fichier(s) (dossiers de règles)", "ancien")
            for cible, base, rel, texte, actuel in a_faire:
                if cible.exists():
                    self.dire("SAUVE", f"{cible} → {self.sauvegarder(cible, base, rel)}")
                if garder and any(x[0] == cible for x in anciens):
                    copie = self.fichier_ancien(base, rel)
                    self.ecrire(copie, texte_ancien(actuel, cible, ANCIENS[(base, rel)][2]))
                    self.anciens.append((cible, copie))
                    self.dire("FAIT", f"anciennes règles de {cible} gardées actives : {copie}")
                self.ecrire(cible, texte)
            self.dire("FAIT", f"{len(a_faire)} fichier(s) copiés ; /clearprob et /skiller disponibles dans les "
                              "nouvelles sessions")
            if anciens and not garder:
                self.manuel.append("Anciennes règles remplacées (copies dans <gardienne>/sauvegardes/) : reprendre "
                                   "ce qui vous est propre dans les règles locales ou chez la gardienne.")
        elif not self.essai:
            raise Arret("copie des règles refusée.")

    def fichiers_gardienne(self):
        """Textes du CLAUDE.md (rôle, renvoi au protocole) et du CLAUDE.local.md (règles locales, import du bloc
        de conception des règles si la gardienne figure sur sa ligne « Clients : ») de la gardienne."""
        role = ("# La gardienne\n## Rôle\n"
                "- Tenir les règles partagées de toutes les sections : sources dans modele/, procédures dans "
                "modele/PROTOCOLE.md (à lire avant toute modification d'une règle).\n"
                "- Seule session à modifier ~/.claude/CLAUDE.md, ~/.claude/regles-a-la-demande.md, "
                f"~/.claude/skills/clearprob/ et {self.racine.as_posix()}/CLAUDE.md, toujours par "
                "modele/publier_module.py, après mon accord sur le texte.\n")
        local = ("# Règles de comportement propres à la gardienne (le global : ~/.claude/CLAUDE.md)\n"
                 "- Règles de comportement propres à la gardienne : ici ; rôle et procédures : CLAUDE.md.\n")
        bloc = self.depot / "blocs" / BLOC_GARDIENNE
        texte_bloc = bloc.read_bytes().decode("utf-8") if bloc.exists() else ""
        clients = next((l[len("Clients :"):] for l in texte_bloc.splitlines() if l.startswith("Clients :")), "")
        noms = {re.sub(r"\s*\(.*?\)", "", n).strip() for n in clients.split(",")}
        if self.gardienne.name in noms:
            local += ligne_import(self.modele / "blocs" / BLOC_GARDIENNE) + "\n"
        else:
            self.dire("INFO", f"bloc {BLOC_GARDIENNE} non importé : « {self.gardienne.name} » n'est pas sur sa "
                              "ligne « Clients : »")
        return {"CLAUDE.md": role, "CLAUDE.local.md": local}

    def creer_gardienne(self):
        if (self.depot / "accueil" / "modeles" / "gardienne").is_dir():
            self.dire("INFO", "CLAUDE.md et CLAUDE.local.md de la gardienne : créés par l'accueil, à partir de ses "
                              "modèles (python accueil/accueil.py sections)")
            if not (self.gardienne / "CLAUDE.md").exists():
                self.manuel.append(f"Créer la gardienne : python \"{self.modele / 'accueil' / 'accueil.py'}\" "
                                   "sections --essai, puis avec --oui.")
            return
        a_faire = {}
        for nom, texte in self.fichiers_gardienne().items():
            cible = self.gardienne / nom
            if not cible.exists():
                a_faire[cible] = texte
                self.dire("", f"  {cible} (créé)")
            elif cible.read_bytes() == texte.encode("utf-8"):
                self.dire("OK", f"{cible} déjà à jour")
            else:
                self.dire("OK", f"{cible} existe déjà : laissé tel quel")
        if not a_faire:
            return
        if self.accord(f"Créer le CLAUDE.md et le CLAUDE.local.md de la gardienne ({len(a_faire)} fichier(s))", "gardienne"):
            for cible, texte in a_faire.items():
                self.ecrire(cible, texte)
            self.dire("FAIT", f"{len(a_faire)} fichier(s) de la gardienne créés")
        else:
            self.refuse(f"Créer le CLAUDE.md et le CLAUDE.local.md de la gardienne dans {self.gardienne} "
                        "(README, Installation à la main, étape 8).")

    def motif_lecture(self, chemin):
        """Chemin sous la forme des règles Read de Claude Code (~/ s'il est dans le dossier personnel, sinon // suivi
        du chemin POSIX, lettre de lecteur en minuscule : C:/x devient //c/x)."""
        try:
            rel = Path(chemin).relative_to(self.home).as_posix()
            return "~/" + rel if rel != "." else "~"
        except ValueError:
            p = Path(chemin).as_posix()
            return "//" + (p[0].lower() + p[2:] if re.match(r"[A-Za-z]:/", p) else p.lstrip("/"))

    def motif_clearprob(self):
        """Motif de lecture des adaptations de /clearprob de chaque section : <RACINE>/*/.claude/clearprob-local.md."""
        return self.motif_lecture(self.racine).rstrip("/") + "/*/.claude/clearprob-local.md"

    def regles_estimer(self):
        """Autorisations d'estimer.py depuis toutes les sections : lecture du script et lancement par
        python "<chemin>" (Bash et PowerShell). Vide si le dépôt n'a pas estimer.py."""
        if not (self.depot / "estimer.py").exists():
            return []
        script = self.modele / "estimer.py"
        lancement = f'python "{script}":*'
        return [f"Read({self.motif_lecture(script)})", f"Bash({lancement})", f"PowerShell({lancement})"]

    def regler_lecture(self):
        f = self.home / ".claude" / "settings.json"
        voulus = [(f"Read({LECTURE})", "lecture des règles à la demande", "sans cela, les renvois « À la demande » "
                   "du global sont refusés"),
                  (f"Read({self.motif_clearprob()})", "lecture des adaptations de /clearprob des sections",
                   "sans cela, /clearprob demande une autorisation pour lire celle d'un dossier parent")]
        # estimer.py : lancé depuis toutes les sections (partie Estimation des règles à la demande) ; lecture du script
        # et lancement par python "<chemin>", sous Bash et sous PowerShell.
        for regle in self.regles_estimer():
            voulus.append((regle, "estimer.py depuis les sections (" + regle.split("(")[0] + ")",
                           "sans cela, chaque estimation demande une autorisation"))
        try:
            reglages = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
            if not isinstance(reglages, dict):
                raise ValueError("pas un objet JSON")
        except (OSError, ValueError) as e:
            self.dire("ÉCART", f"{f} illisible ({e}) : non modifié")
            for regle, _, _ in voulus:
                self.manuel.append(f"Ajouter \"{regle}\" à permissions.allow dans {f}.")
            return
        allow = reglages.get("permissions", {}).get("allow", [])
        manquants = []
        for regle, quoi, raison in voulus:
            couvert = None
            lu = re.fullmatch(r"Read\((.+)\)", regle)
            for r in allow if isinstance(allow, list) else []:
                if not isinstance(r, str):
                    continue
                m = re.fullmatch(r"Read\((.+)\)", r)
                if r == regle or (lu and (r == "Read" or (m and fnmatch.fnmatch(lu.group(1),
                                                                               m.group(1).replace("\\", "/"))))):
                    couvert = r
                    break
            if couvert:
                self.dire("OK", f"{quoi} autorisée ({couvert})")
            else:
                manquants.append((regle, quoi, raison))
        if not manquants:
            return
        regles = ", ".join(f'"{r}"' for r, _, _ in manquants)
        if self.accord(f"Ajouter {regles} à permissions.allow de {f}", "lecture"):
            if f.exists():
                self.dire("SAUVE", f"{f} → {self.sauvegarder(f, 'home', '.claude/settings.json')}")
            for regle, quoi, _ in manquants:
                reglages.setdefault("permissions", {}).setdefault("allow", []).append(regle)
            self.ecrire(f, json.dumps(reglages, ensure_ascii=False, indent=2) + "\n")
            self.dire("FAIT", " ; ".join(q for _, q, _ in manquants) + " : autorisée")
        else:
            for regle, _, raison in manquants:
                self.refuse(f"Ajouter \"{regle}\" à permissions.allow dans {f} : {raison}.")

    def installer_context7(self):
        f = self.home / ".claude" / "settings.json"
        try:
            plugins = json.loads(f.read_text(encoding="utf-8")).get("enabledPlugins", {})
        except (OSError, ValueError, AttributeError):
            plugins = {}
        if any("context7" in str(k).lower() for k in (plugins or {})):
            self.dire("OK", "Context7 : plugin activé")
            return
        if not self.claude:
            self.dire("INFO", "Context7 non vérifiable sans la commande claude. " + AIDE_CONTEXT7)
            self.manuel.append(AIDE_CONTEXT7)
            return
        code, sortie = self.s.lancer(["claude", "mcp", "list"])
        if code == 0 and "context7" in sortie.lower():
            self.dire("OK", "Context7 : serveur MCP déjà ajouté")
            return
        self.dire("INFO", "Context7 (facultatif, gratuit, sans clé) : documentation à jour des bibliothèques.")
        if self.accord("Ajouter Context7 : `" + " ".join(CONTEXT7) + "`", "context7"):
            code, sortie = self.s.lancer(CONTEXT7)
            self.dire("FAIT" if code == 0 else "ÉCHEC", "Context7" + ("" if code == 0 else " : " + sortie.strip()[-200:]))
        else:
            self.refuse(AIDE_CONTEXT7)

    def planifier(self):
        if not self.s.windows():
            self.dire("INFO", "tâches planifiées : Windows seulement ; à faire à la main ailleurs (cron).")
            return
        if not self.s.trouver("schtasks"):
            self.dire("INFO", "tâches planifiées : schtasks introuvable ; relevé et contrôle à lancer à la main.")
            return
        self.dire("INFO", "évaluation des règles : relevé des observations le 1er et le 16 (bilan tous les 15 jours, "
                          "lu par la gardienne : règles gardées, retirées ou changées, sur vos décisions), contrôle "
                          "des sections le lundi")
        en_place = sum(self.creer_tache(*t, etape="taches") for t in TACHES)
        self.taches_ok = en_place == len(TACHES)

    def planifier_mesure(self):
        """Étape « mesure » (recommandée) : contrôle quotidien de l'outil de mesure par tâche planifiée."""
        if not (self.depot / "verifier_mesurer.py").exists():
            return
        script = self.modele / "verifier_mesurer.py"
        self.dire("INFO", "contrôle de l'outil de mesure (recommandé) : chaque jour à 9 h, verifier_mesurer.py "
                          "vérifie que mesurer.py n'a pas été modifié et ne lit que les compteurs de tokens des "
                          "historiques de sessions ; résultat dans modele/verification-mesurer.md, fenêtre d'alerte "
                          "en cas d'échec. Sans lui, estimer.py avertit à chaque mesure (contrôle de plus de 2 jours).")
        if not self.s.windows():
            self.dire("INFO", "tâche planifiée : Windows seulement ; ailleurs, lancer chaque jour : "
                              f"python \"{script}\" --quotidien (cron).")
            self.refuse(f"Lancer chaque jour : python \"{script}\" --quotidien")
            return
        if not self.s.trouver("schtasks"):
            self.dire("INFO", "tâche planifiée : schtasks introuvable.")
            self.refuse(f"Lancer chaque jour : python \"{script}\" --quotidien")
            return
        self.mesure_ok = bool(self.creer_tache(*TACHE_MESURE, etape="mesure",
                                               refus=f"Lancer chaque jour : python \"{script}\" --quotidien"))

    def commande_ajout(self):
        """Commande du réglage, exactement celle que verifier_ajout.py attend (python "<modele>/ajout_contexte.py")."""
        return f'python "{(self.modele / "ajout_contexte.py").as_posix()}"'

    def installer_ajout(self):
        """Étape « ajout » (facultative) : branche ajout_contexte.py (clé hooks de ~/.claude/settings.json), puis son
        contrôle quotidien. Rien n'est ajouté si un réglage hooks existe déjà (le contrôle exige ce programme seul)."""
        if not all((self.depot / f).exists() for f in ("ajout_contexte.py", "verifier_ajout.py")):
            return
        self.dire("INFO", EXPLICATION_AJOUT)
        f = self.home / ".claude" / "settings.json"
        attendu = {"UserPromptSubmit": [{"hooks": [{"type": "command", "command": self.commande_ajout()}]}]}
        arret = f"Arrêt : retirer la clé \"hooks\" de {f}."
        try:
            reglages = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
            if not isinstance(reglages, dict):
                raise ValueError("pas un objet JSON")
        except (OSError, ValueError) as e:
            self.dire("ÉCART", f"{f} illisible ({e}) : non modifié ; programme d'ajout non branché")
            self.refuse(f"Programme d'ajout automatique : réparer {f}, puis relancer installer.py --seulement ajout.")
            self.ajout_etat = ("refuse", "réglages illisibles")
            return
        local = f.with_name("settings.local.json")
        try:
            hooks_local = local.exists() and "hooks" in json.loads(local.read_text(encoding="utf-8"))
        except (OSError, ValueError, TypeError):
            hooks_local = True  # illisible : prudence, comme le contrôle
        hooks = reglages.get("hooks")
        if hooks == attendu and not hooks_local:
            self.dire("OK", f"programme d'ajout automatique déjà branché ({f})")
        elif hooks is not None or hooks_local:
            ou = local if hooks_local else f
            self.dire("INFO", f"programme d'ajout automatique non branché : {ou} a déjà une clé \"hooks\" (autres "
                              "réglages de ce type, ou ancienne entrée du programme). Rien n'est ajouté : son contrôle "
                              "exige qu'il soit le seul réglage de ce type, et ces réglages ne sont pas les nôtres.")
            self.refuse(f"Programme d'ajout automatique (facultatif) : non branché, parce que {ou} a déjà une clé "
                        "\"hooks\". Pour l'avoir, voir avec la gardienne si ces réglages peuvent partir, puis "
                        "relancer installer.py --seulement ajout.")
            self.ajout_etat = ("refuse", "autres réglages hooks déjà présents : rien ajouté")
            return
        elif self.accord(f"Ajouter à {f} la clé \"hooks\" qui lance le programme d'ajout automatique "
                         f"({self.commande_ajout()})", "ajout"):
            if f.exists():
                self.dire("SAUVE", f"{f} → {self.sauvegarder(f, 'home', '.claude/settings.json')}")
            reglages["hooks"] = attendu
            self.ecrire(f, json.dumps(reglages, ensure_ascii=False, indent=2) + "\n")
            self.dire("FAIT", f"programme d'ajout automatique branché ; il sert dès la prochaine session (ou après "
                              f"/clear). {arret}")
        else:
            self.refuse(f"Programme d'ajout automatique (facultatif) : non branché. Pour l'avoir : python "
                        f"\"{self.modele / 'installer.py'}\" --seulement ajout.")
            if not self.essai:
                self.ajout_etat = ("refuse", "refusé à l'installation")
            if not self.essai or "ajout" in self.sans:
                return  # essai : la tâche quotidienne est montrée aussi
        # contrôle quotidien (programme branché)
        script = self.modele / "verifier_ajout.py"
        refus = f"Lancer chaque jour : python \"{script}\" --quotidien ; en cas d'échec : {arret}"
        if not self.s.windows():
            self.dire("INFO", "tâche planifiée : Windows seulement ; ailleurs, lancer chaque jour : "
                              f"python \"{script}\" --quotidien (cron).")
            self.refuse(refus)
            tache = False
        elif not self.s.trouver("schtasks"):
            self.dire("INFO", "tâche planifiée : schtasks introuvable.")
            self.refuse(refus)
            tache = False
        else:
            tache = bool(self.creer_tache(*TACHE_AJOUT, etape="ajout", refus=refus))
        if not self.essai:
            self.ajout_etat = ("fait", "programme branché ; contrôle quotidien "
                                       + ("en place" if tache else "à lancer à la main"))

    def creer_tache(self, nom, fichier, args, sortie, planif, etape, refus=None):
        """Crée une tâche planifiée (script .cmd dans <gardienne>/taches/) après accord. → 1 si en place, sinon 0."""
        if self.s.lancer(["schtasks", "/query", "/tn", nom])[0] == 0:
            self.dire("OK", f"tâche planifiée « {nom} » déjà présente")
            return 1
        cmd = self.gardienne / "taches" / fichier
        script = self.modele / Path(*args[0].split("/"))
        py, fichier_sortie = f'"{self.s.python()}"', f'"{self.gardienne / sortie}"'
        ligne = " ".join([py, f'"{script}"', *args[1:]])
        # Sortie en UTF-8 avec BOM : sans BOM, Get-Content de Windows PowerShell 5.1 la lit en ANSI (« Ã© »).
        # Le BOM est écrit à part, puis la sortie ajoutée : les scripts fixent eux-mêmes leur encodage (utf-8).
        contenu = ("@echo off\r\nchcp 65001 >nul\r\nset PYTHONUTF8=1\r\nset PYTHONUNBUFFERED=1\r\n"
                   f"{py} -c \"import sys; open(sys.argv[1], 'wb').write(b'\\xef\\xbb\\xbf')\" {fichier_sortie}\r\n"
                   f"{ligne} >> {fichier_sortie} 2>&1\r\n")
        self.dire("INFO", f"« {nom} » ({' '.join(planif)}) : {args[0]} → sortie dans {self.gardienne / sortie}")
        if self.accord(f"Créer la tâche planifiée « {nom} » (script {cmd})", etape):
            self.ecrire(cmd, contenu)
            code, out = self.s.lancer(["schtasks", "/create", "/tn", nom, "/tr", f'"{cmd}"', *planif])
            self.dire("FAIT" if code == 0 else "ÉCHEC", f"tâche « {nom} »" + ("" if code == 0 else " : " + out.strip()[-200:]))
            return int(code == 0)
        else:
            self.refuse(refus or f"Lancer de temps en temps : python \"{script}\" {' '.join(args[1:])}".rstrip())
        return 0

    def registre(self):
        """État des sections (REGISTRE.md), cité par le fichier commun : généré dès l'installation."""
        if not (self.depot / "generer_registre.py").exists():
            return
        sortie = self.modele / "REGISTRE.md"
        if self.accord(f"Générer l'état des sections ({sortie}, par generer_registre.py)", "registre"):
            # approbations des imports : celles du dossier personnel donné (simulé en essai, jamais le vrai)
            code, out = self.s.lancer([self.s.python(), str(self.modele / "generer_registre.py"),
                                       *args_registre(self.home)])
            self.dire("FAIT" if code == 0 else "ÉCHEC", "REGISTRE.md" + ("" if code == 0 else " : " + out.strip()[-200:]))
            self.a_changer = self.a_changer or code == 0
        else:
            self.refuse(f"Générer l'état des sections : python \"{self.modele / 'generer_registre.py'}\"")

    def committer(self):
        if not ((self.depot / ".git").exists() and self.s.trouver("git")):  # depot = modele, sauf en essai avant copie
            self.manuel.append(f"Dans {self.modele} : `git init`, puis un premier commit (publier_module.py commite "
                               "à chaque publication) ; ou `python accueil/accueil.py placer --oui`, qui le fait.")
            return
        registre = self.modele / "REGISTRE.md"
        if not self.essai:
            code, sortie = self.s.lancer(["git", "-C", str(self.modele), "status", "--porcelain",
                                          "--untracked-files=no"])
            code2, sortie2 = self.s.lancer(["git", "-C", str(self.modele), "status", "--porcelain", "--",
                                            "REGISTRE.md"]) if registre.exists() else (0, "")
            if code != 0 or not (sortie.strip() or sortie2.strip()):
                return
        elif not self.a_changer:
            return
        if self.accord("Enregistrer les chemins remplacés et le registre dans l'historique git de la gardienne "
                       "(commit)", "commit"):
            if registre.exists():
                self.s.lancer(["git", "-C", str(self.modele), "add", "--", "REGISTRE.md"])
            code, out = self.s.lancer(["git", "-C", str(self.modele), "-c", "user.name=La gardienne",
                                       "-c", "user.email=gardienne@local", "commit", "-a", "-m",
                                       "Installation : chemins, date des fiches, registre"])
            self.dire("FAIT" if code == 0 else "ÉCHEC", "commit" + ("" if code == 0 else " : " + out.strip()[-200:]))

    def lancer(self):
        print(f"Installation de La gardienne{' — ESSAI : rien ne sera écrit ni installé' if self.essai else ''}")
        print(f"Racine : {self.racine}\nGardienne : {self.gardienne}\nDossier personnel : {self.home}\n")
        if not self.s.windows():
            self.dire("INFO", "système autre que Windows : non pris en charge ; winget et tâches planifiées ignorés.")
        self.verifier_python()
        if self.seulement in ("taches", "mesure", "ajout"):
            {"taches": self.planifier, "mesure": self.planifier_mesure, "ajout": self.installer_ajout}[self.seulement]()
            self.noter_config(taches_seules=True)
            print("\nÀ faire à la main :")
            for i, m in enumerate(self.manuel, 1):
                print(f"{i}. {m}")
            print("\nEssai terminé : rien n'a été écrit ni installé." if self.essai else "\nTâches traitées.")
            return 0
        self.verifier_dossiers()
        self.verifier_logiciels()
        self.remplacer_chemins()
        self.copier_regles()
        self.creer_gardienne()
        self.regler_lecture()
        self.installer_context7()
        self.planifier()
        self.planifier_mesure()
        self.installer_ajout()
        self.registre()
        self.committer()
        self.manuel += [
            f"Ouvrir une session Claude Code dans {self.gardienne} : c'est la gardienne (ses droits d'écriture : "
            ".claude/settings.local.json de ce dossier).",
            "Remplir client/sessions.txt avec l'id de chaque session de section.",
            "Pour chaque section dont un import sort de son dossier (bloc rangé chez la gardienne ; pas la gardienne "
            "elle-même, dont les blocs sont dans son dossier) : dans un terminal, `claude` dans ce dossier (la première "
            "fois, configuration de Claude Code et connexion d'abord), « Yes, allow external imports », `/exit`.",
            f"Vérifier : python \"{self.modele / 'client' / 'controle.py'}\" --toutes"
            + "".join(f' "{x}"' if " " in x else f" {x}" for x in args_controle(self.home)),
        ]
        self.noter_config()
        print("\nÀ faire à la main :")
        for i, m in enumerate(self.manuel, 1):
            print(f"{i}. {m}")
        print("\nEssai terminé : rien n'a été écrit ni installé." if self.essai else "\nInstallation terminée.")
        return 0

    def noter_config(self, taches_seules=False):
        """Marque les étapes de l'accueil dans sa configuration, si elle existe (jamais en essai)."""
        if self.essai or not self.config or not self.config.exists():
            return
        cfg = lire_config(self.config)
        if not taches_seules:
            marquer_etape(cfg, "regles", note="installer.py")
            for cible, copie in self.anciens:
                anc = cfg.setdefault("anciennes_regles", [])
                anc[:] = [x for x in anc if x.get("fichier") != str(copie)] + [{"fichier": str(copie),
                                                                                "remplace": str(cible)}]
        if self.taches_ok:
            marquer_etape(cfg, "evaluation", note="tâches planifiées en place")
        if self.mesure_ok:
            marquer_etape(cfg, "mesure", note="contrôle quotidien de l'outil de mesure en place")
        if self.ajout_etat:
            marquer_etape(cfg, "ajout", *self.ajout_etat)
        ecrire_config(self.config, cfg)
        self.dire("INFO", f"configuration de l'accueil mise à jour : {self.config}")


def main(argv=None, sys_=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(description="Installe La gardienne (Windows).")
    p.add_argument("--essai", action="store_true", help="montre tout sans rien écrire ni installer")
    p.add_argument("--racine", help="dossier qui contient toutes les sections")
    p.add_argument("--gardienne", help="dossier de la gardienne, directement dans la racine")
    p.add_argument("--atelier", help="atelier de l'outil ia (facultatif), directement dans la racine")
    p.add_argument("--oui", action="store_true", help="accepte toutes les actions sans question")
    p.add_argument("--sans", action="append", default=[], choices=ETAPES_SANS, help="refuse cette action")
    p.add_argument("--seulement", choices=["taches", "mesure", "ajout"],
                   help="ne fait que les tâches planifiées (taches : évaluation des règles ; mesure : contrôle "
                        "quotidien de l'outil de mesure) ou l'étape ajout (programme d'ajout automatique de règles "
                        "et son contrôle quotidien)")
    p.add_argument("--garder-ancien", action="store_true",
                   help="anciennes règles gardées actives dans les dossiers de règles (rules)")
    p.add_argument("--home", default=str(Path.home()), help="dossier personnel (tests)")
    p.add_argument("--depot", default=str(ICI), help=argparse.SUPPRESS)
    a = p.parse_args(argv)
    s = sys_ or Systeme()
    depot = Path(a.depot).resolve()
    config = chemin_config(a.home, s.env)
    cfg = lire_config(config)
    if not (a.racine or a.gardienne) and cfg.get("racine") and cfg.get("gardienne"):
        a.racine, a.gardienne = cfg["racine"], cfg["gardienne"]
        print(f"Chemins lus dans la configuration de l'accueil : {config}")
    if not a.atelier and cfg.get("atelier"):
        a.atelier = cfg["atelier"]
    gardienne_def = depot.parent if depot.name == "modele" else depot.parent / "gardienne"
    racine = Path(a.racine or (a.gardienne and Path(a.gardienne).parent)
                  or s.demander("Dossier qui contient vos sections (racine)", str(gardienne_def.parent)))
    racine = racine.expanduser().resolve()
    if a.gardienne:
        gardienne = Path(a.gardienne)
    elif a.racine:  # racine donnée en option : gardienne par défaut, sans question
        gardienne = racine / gardienne_def.name
    else:
        gardienne = Path(s.demander("Dossier de la gardienne", str(racine / gardienne_def.name)))
    gardienne = gardienne.expanduser().resolve()
    atelier = Path(a.atelier).expanduser().resolve() if a.atelier else None
    garder = a.garder_ancien or cfg.get("mode") == "existant"
    try:
        return Installateur(depot, racine, gardienne, Path(a.home), a.essai, s, atelier=atelier, oui=a.oui,
                            sans=a.sans, garder_ancien=garder, config=config, seulement=a.seulement).lancer()
    except Arret as e:
        print(f"ARRÊT  {e}\nL'installation s'arrête ici ; les étapes marquées FAIT plus haut restent faites.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
