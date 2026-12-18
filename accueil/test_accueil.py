"""Cas construits pour accueil.py. Usage : python accueil/test_accueil.py  (sortie : « OK » ou la liste des échecs)

Tout se passe dans un dossier temporaire supprimé à la fin : dossier personnel, racine et dépôt simulés ; coffre
d'identifiants, réseau, saisie masquée et commandes (venv, pip, ia) simulés. Rien n'est écrit dans le vrai
~/.claude ni dans le vrai coffre ; aucun appel réseau.
"""
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
sys.path.insert(0, str(ICI.parent))
import accueil  # noqa: E402
import installer  # noqa: E402

# Fichiers minimaux du dépôt pour installer.py (comme test_installer.py) et pour l'accueil.
FICHIERS = {
    "README.md": "# lisez-moi <RACINE>\n",
    "ARCHITECTURE.md": "<RACINE> = racine\n",
    "comportement-general/CLAUDE-global.md": "# global\n",
    "comportement-general/regles-a-la-demande.md": "# à la demande <GARDIENNE>\n",
    "comportement-general/MODULE.md": "- Version : v1.0 (déployée le JJ/MM/AAAA)\n",
    "clearprob/MODULE.md": "- Version : v1.0 (déployée le JJ/MM/AAAA)\n",
    "clearprob/SKILL.md": "---\nname: clearprob\n---\n",
    "skiller/SKILL.md": "---\nname: skiller\n---\n",
    "commun/CLAUDE-commun.md": "# commun <GARDIENNE>\n",
    "client/sessions.txt": "# Session à joindre par section\n# gardienne · local_<id> · gardienne\n",
    "blocs/conception-regles.md": "# Bloc B-REG\nClients : gardienne, section-a\n- r [B-REG-01]\n",
    "blocs/ia.md": "# Bloc IA\nClients : section-a (A), atelier (B)\n- r [B-IA-01]\n",
    "outils/ia/ia.cmd": "@echo off\r\n",
    "outils/ia/requirements.txt": "keyring\n",
    "outils/ia/ia/__init__.py": "",
    "outils/ia/MODE-EMPLOI.md": "# Mode d'emploi\n## Installation\n- Installation de base : environ 80 Mo.\n",
    ".git/HEAD": "ref: refs/heads/main\n",
    "sauvegardes/restaurer.py": "# faux restaurer.py (lancement simulé)\n",
}
CLE_GEMINI = "AIzaFAUSSE-CLE-de-test-abcdefghij"


class Coffre:
    def __init__(self, valeurs=None):
        self.v = dict(valeurs or {})

    def get_password(self, service, nom):
        return self.v.get((service, nom))

    def set_password(self, service, nom, valeur):
        self.v[(service, nom)] = valeur

    def delete_password(self, service, nom):
        del self.v[(service, nom)]


class Simu:
    def __init__(self, oui=True, terminal=False, coffre=None, http=None, saisies=(), windows=True, echec=None,
                 absents=()):
        self.oui, self.term, self.c, self.reponse, self.win = oui, terminal, coffre, http, windows
        self.saisies, self.echec, self.absents = list(saisies), echec, set(absents)
        self.questions, self.commandes, self.appels = [], [], []

    def trouver(self, programme):
        return None if programme in self.absents else f"C:/simu/{programme}.exe"

    def confirmer(self, q):
        self.questions.append(q)
        return self.oui

    def terminal(self):
        return self.term

    def saisie_masquee(self, invite):
        return self.saisies.pop(0) if self.saisies else ""

    def coffre(self):
        return self.c

    def http(self, url, entetes):
        self.appels.append((url, entetes))
        if isinstance(self.reponse, Exception):
            raise self.reponse
        return self.reponse

    def lancer(self, cmd, cwd=None):
        self.commandes.append(cmd)
        if cmd[1:3] == ["-m", "venv"]:  # crée un faux Python dans l'environnement
            py = Path(cmd[3]) / ("Scripts/python.exe" if self.win else "bin/python")
            py.parent.mkdir(parents=True, exist_ok=True)
            py.write_text("", encoding="utf-8")
        if self.echec and self.echec in " ".join(cmd):
            return 1, "échec simulé"
        if "init" in cmd and "-C" in cmd:  # git init simulé : dossier .git créé
            (Path(cmd[cmd.index("-C") + 1]) / ".git").mkdir(parents=True, exist_ok=True)
            (Path(cmd[cmd.index("-C") + 1]) / ".git" / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")
        if "--verify" in cmd:  # aucun marqueur git existant
            return 1, ""
        return 0, "ia etat : quotas du jour simulés" if "etat" in cmd else "simulé"

    def python(self):
        return "C:/simu/python.exe"

    def windows(self):
        return self.win

    def env(self, nom):
        return ""


def monter(t, avec_accueil=True):
    """Dépôt téléchargé simulé (avec les vrais fichiers de l'accueil et le vrai installer.py) et dossier personnel."""
    depot = t / "telechargement" / "la-gardienne"
    for rel, texte in FICHIERS.items():
        (depot / rel).parent.mkdir(parents=True, exist_ok=True)
        (depot / rel).write_bytes(texte.encode("utf-8"))
    shutil.copy2(ICI.parent / "installer.py", depot / "installer.py")
    if avec_accueil:
        (depot / "accueil").mkdir()
        for f in ("accueil.py", "sections.toml", "comptes.toml"):
            shutil.copy2(ICI / f, depot / "accueil" / f)
        shutil.copytree(ICI / "modeles", depot / "accueil" / "modeles")
    home = t / "home"
    home.mkdir()
    return depot, home


def lancer(depot, home, simu, *args):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = accueil.main([*args, "--home", str(home), "--depot", str(depot)], simu)
    return code, out.getvalue()


class SimuInstaller:
    """Système simulé pour installer.py : tout présent, tâches absentes, commandes enregistrées."""

    version = (3, 12)

    def __init__(self):
        self.commandes = []

    def demander(self, q, d):
        return d

    def confirmer(self, q):
        return True

    def trouver(self, p):
        return f"C:/simu/{p}.exe"

    def lancer(self, cmd):
        self.commandes.append(cmd)
        if cmd[:2] == ["schtasks", "/query"]:
            return 1, "introuvable"
        if cmd[:1] == ["git"] and "status" in cmd:
            return 0, ""
        return 0, "simulé"

    def windows(self):
        return True

    def env(self, nom):
        return ""

    def python(self):
        return "C:/simu/python.exe"


def installer_lance(modele, home, *args):
    out = io.StringIO()
    simu = SimuInstaller()
    with contextlib.redirect_stdout(out):
        code = installer.main(["--depot", str(modele), "--home", str(home), *args], simu)
    return code, out.getvalue(), simu


def instantane(dossier):
    return {p.relative_to(dossier).as_posix(): p.read_bytes() for p in sorted(Path(dossier).rglob("*")) if p.is_file()}


echecs, total = [], [0]


def verifie(nom, ok, detail=""):
    total[0] += 1
    if not ok:
        echecs.append(nom)
        print(f"ÉCHEC : {nom}")
        if detail:
            print("   " + str(detail)[-1800:].replace("\n", "\n   "))


def cfg_de(home):
    return json.loads((home / ".la-gardienne" / "installation.json").read_text(encoding="utf-8"))


def cas_toml():
    for f in ("sections.toml", "comptes.toml"):
        texte = (ICI / f).read_text(encoding="utf-8")
        simple = accueil.lire_toml_simple(texte)
        try:
            import tomllib
            verifie(f"TOML {f} : lecteur simple identique à tomllib", simple == tomllib.loads(texte), simple)
        except ImportError:
            verifie(f"TOML {f} : lu", bool(simple))
    s = accueil.lire_toml_simple('[[a]]\nx = "un # pas un commentaire" # commentaire\ny = [\n "p",\n "q\\"r",\n]\nz = true\n')
    verifie("TOML : commentaire, liste sur plusieurs lignes, guillemet échappé",
            s == {"a": [{"x": "un # pas un commentaire", "y": ["p", 'q"r'], "z": True}]}, s)
    services = accueil.lire_toml(ICI / "comptes.toml")["service"]
    noms = sorted(n for s in services for n in s["noms_coffre"])
    verifie("comptes.toml : les quatre noms du coffre, interface fixe", noms == sorted(accueil.NOMS_COFFRE), noms)
    verifie("comptes.toml : coût écrit comme hypothèse", all("hypothèse" in s["cout"] for s in services))


def cas_parcours_neuf(T):
    """Installation simulée complète, environnement neuf : essai puis réel, d'étape en étape."""
    t = T / "neuf"
    depot, home = monter(t)
    racine = home / "Claude Code"
    # La session d'accueil elle-même laisse un historique : il ne rend pas l'environnement « déjà utilisé ».
    (home / ".claude" / "projects" / accueil.Accueil.code_projet(depot)).mkdir(parents=True)
    code, out = lancer(depot, home, Simu(), "detecter")
    verifie("detecter : neuf malgré l'historique de la session d'accueil", code == 0 and "NEUF" in out, out)

    code, out = lancer(depot, home, Simu(), "etat")
    verifie("etat : prochaine étape chemins", code == 0 and "Prochaine étape : Chemins" in out, out)

    avant = instantane(t)
    simu = Simu()
    code, out = lancer(depot, home, simu, "chemins", "--auto", "--avec-atelier", "--essai")
    verifie("chemins --essai : rien d'écrit, chemins montrés", code == 0 and instantane(t) == avant
            and not simu.questions and "Gardienne : " + str(racine / "gardienne") in out
            and "Atelier : " + str(racine / accueil.NOM_ATELIER) in out and "ESSAI" in out, out)
    code, out = lancer(depot, home, Simu(oui=False), "chemins", "--auto", "--avec-atelier")
    verifie("chemins sans accord : refus, rien d'écrit", code == 1 and instantane(t) == avant, out)
    code, out = lancer(depot, home, Simu(oui=False), "chemins", "--auto", "--avec-atelier", "--oui")
    cfg = cfg_de(home)
    verifie("chemins --oui : dossiers et configuration", code == 0 and (racine / "gardienne").is_dir()
            and (racine / accueil.NOM_ATELIER).is_dir() and cfg["mode"] == "neuf"
            and cfg["gardienne"] == str(racine / "gardienne") and cfg["etapes"]["chemins"]["statut"] == "fait", out)

    code, out = lancer(depot, home, Simu(), "placer", "--oui")
    modele = racine / "gardienne" / "modele"
    verifie("placer : dépôt copié avec son historique git", code == 0 and (modele / ".git" / "HEAD").exists()
            and (modele / "accueil" / "accueil.py").exists() and "la suite se lance depuis la copie" in out.lower(), out)
    code, out = lancer(depot, home, Simu(), "placer", "--oui")
    verifie("placer relancé : rien de refait", code == 0 and "déjà placé" in out, out)

    # Règles : installer.py depuis la copie, chemins lus dans la configuration, essai puis réel.
    avant = instantane(home), instantane(racine)
    code, out, _ = installer_lance(modele, home, "--essai")
    verifie("installer --essai : rien d'écrit", code == 0 and (instantane(home), instantane(racine)) == avant
            and "lus dans la configuration" in out, out)
    code, out, simu_i = installer_lance(modele, home, "--oui", "--sans", "taches")
    cfg = cfg_de(home)
    verifie("installer --oui : règles copiées, étape marquée", code == 0
            and (home / ".claude" / "CLAUDE.md").read_text(encoding="utf-8") == "# global\n"
            and (racine / "CLAUDE.md").exists() and cfg["etapes"]["regles"]["statut"] == "fait"
            and "evaluation" not in cfg["etapes"], out)

    code, out = lancer(modele, home, Simu(), "sections", "--essai")
    verifie("sections --essai : rien créé", code == 0 and not (racine / "gardienne" / "CLAUDE.md").exists()
            and "non importé : « " + accueil.NOM_ATELIER + " »" in out, out)
    code, out = lancer(modele, home, Simu(), "sections", "--oui")
    g_local = (racine / "gardienne" / "CLAUDE.local.md").read_text(encoding="utf-8")
    g_role = (racine / "gardienne" / "CLAUDE.md").read_text(encoding="utf-8")
    a_role = (racine / accueil.NOM_ATELIER / "CLAUDE.md").read_text(encoding="utf-8")
    verifie("sections : gardienne et atelier créés, chemins remplis", code == 0
            and g_local.endswith(installer.ligne_import(modele / "blocs" / "conception-regles.md") + "\n")
            and "<" not in g_role and (racine.as_posix() + "/CLAUDE.md") in g_role and "accueil.py etat" in g_role
            and "PROTOCOLE.md" in g_role and "releve" in g_role
            and (racine / "gardienne" / "modele").as_posix() in a_role
            and "@" not in (racine / accueil.NOM_ATELIER / "CLAUDE.local.md").read_text(encoding="utf-8")
            and (racine / accueil.NOM_ATELIER / ".claude" / "clearprob-local.md").exists(), out)
    verifie("sections : import lisible par le contrôle (espace échappé)", "Claude\\ Code" in g_local)

    code, out = lancer(modele, home, Simu(), "etat")
    verifie("etat : sessions à faire, commande donnée", "Prochaine étape : Sessions" in out
            and "session <dossier> <id> --essai" in out, out)
    code, out = lancer(modele, home, Simu(), "session", "gardienne", "local_xyz-gardienne", "--oui")
    code2, out2 = lancer(modele, home, Simu(), "session", accueil.NOM_ATELIER, "local_xyz-atelier", "--nom", "atelier", "--oui")
    sess = (modele / "client" / "sessions.txt").read_text(encoding="utf-8")
    verifie("session : lignes écrites au format, en-tête gardé", code == code2 == 0
            and "gardienne · local_xyz-gardienne · gardienne\n" in sess and accueil.NOM_ATELIER + " · local_xyz-atelier · atelier" in sess
            and sess.startswith("# Session à joindre") and cfg_de(home)["etapes"]["sessions"]["statut"] == "fait"
            and list((racine / "gardienne" / "sauvegardes").rglob("sessions.txt")), out + out2)

    code, out = lancer(modele, home, Simu(), "marquer", "imports", "fait", "--note", "controle.py : 0 écart")
    code, out, simu_i = installer_lance(modele, home, "--oui", "--seulement", "taches")
    verifie("évaluation : seules les tâches, étape marquée", code == 0
            and len([c for c in simu_i.commandes if c[:2] == ["schtasks", "/create"]]) == 3
            and cfg_de(home)["etapes"]["evaluation"]["statut"] == "fait", out)
    code, out = lancer(modele, home, Simu(), "etat")
    verifie("etat : contrôle de l'outil de mesure proposé ensuite (--seulement mesure --essai)",
            "--seulement mesure --essai" in out, out)
    if not (modele / "verifier_mesurer.py").exists():  # dépôt de test réduit : outil factice
        (modele / "verifier_mesurer.py").write_text("# factice\n", encoding="utf-8")
    code, out, simu_i = installer_lance(modele, home, "--oui", "--seulement", "mesure")
    verifie("mesure : seule la tâche quotidienne, étape marquée", code == 0
            and [c[3] for c in simu_i.commandes if c[:2] == ["schtasks", "/create"]]
            == ["La gardienne - controle mesurer"]
            and cfg_de(home)["etapes"]["mesure"]["statut"] == "fait", out)
    # programme d'ajout automatique (étape « ajout », facultative) : proposé ensuite, essai, puis branché
    code, out = lancer(modele, home, Simu(), "etat")
    verifie("etat : programme d'ajout automatique proposé ensuite (--seulement ajout --essai)",
            "Prochaine étape : Programme d'ajout automatique" in out and "--seulement ajout --essai" in out, out)
    for f in ("ajout_contexte.py", "verifier_ajout.py"):
        if not (modele / f).exists():  # dépôt de test réduit : programme factice
            (modele / f).write_text("# factice\n", encoding="utf-8")
    reglages = home / ".claude" / "settings.json"
    avant = reglages.read_bytes() if reglages.exists() else None
    code, out, simu_i = installer_lance(modele, home, "--essai", "--seulement", "ajout")
    verifie("ajout --essai : réglages inchangés, rien créé", code == 0
            and (reglages.read_bytes() if reglages.exists() else None) == avant
            and not [c for c in simu_i.commandes if c[:2] == ["schtasks", "/create"]], out)
    code, out, simu_i = installer_lance(modele, home, "--oui", "--seulement", "ajout")
    hooks = json.loads(reglages.read_text(encoding="utf-8")).get("hooks")
    verifie("ajout : réglage exact, tâche quotidienne, étape marquée", code == 0
            and hooks == {"UserPromptSubmit": [{"hooks": [{"type": "command", "command":
                          f'python "{(modele / "ajout_contexte.py").as_posix()}"'}]}]}
            and [c[3] for c in simu_i.commandes if c[:2] == ["schtasks", "/create"]] == ["La gardienne - controle ajout"]
            and cfg_de(home)["etapes"]["ajout"]["statut"] == "fait", out)
    acc = accueil.Accueil(home, sys_=Simu(), depot=modele)
    acc.cfg.get("etapes", {}).pop("ajout", None)
    verifie("etat : programme branché constaté sans marque (réglage présent)", acc.statut("ajout")[0] == "fait",
            acc.statut("ajout"))

    coffre = Coffre()
    code, out = lancer(modele, home, Simu(coffre=coffre), "comptes")
    verifie("comptes : quatre clés absentes", code == 0 and out.count(": absente") == 4 and "4 clé(s) absente(s)" in out, out)
    code, out = lancer(modele, home, Simu(coffre=coffre, terminal=True, saisies=[CLE_GEMINI]), "cle", "gemini")
    verifie("cle : saisie masquée vers le coffre, valeur jamais affichée", code == 0
            and coffre.v[("ia-gratuites", "gemini")] == CLE_GEMINI and CLE_GEMINI not in out, out)
    code, out = lancer(modele, home, Simu(coffre=coffre), "marquer", "comptes", "fait", "--note", "gemini seul")

    avant = instantane(racine / accueil.NOM_ATELIER)
    code, out = lancer(modele, home, Simu(), "ia", "--essai")
    verifie("ia --essai : rien fait, taille annoncée", code == 0 and instantane(racine / accueil.NOM_ATELIER) == avant
            and "environ 80 Mo" in out, out)
    simu = Simu()
    code, out = lancer(modele, home, simu, "ia", "--oui")
    dest = racine / accueil.NOM_ATELIER / "aiguilleur"
    verifie("ia : copie, environnement, paquets, « ia etat »", code == 0 and (dest / "ia.cmd").exists()
            and any(c[1:3] == ["-m", "venv"] for c in simu.commandes)
            and any("pip" in c and "install" in c for c in simu.commandes)
            and simu.commandes[-1] == [str(dest / "ia.cmd"), "etat"] and cfg_de(home)["etapes"]["ia"]["statut"] == "fait"
            and len(cfg_de(home)["ia_debut"]) == 10, out)

    code, out = lancer(modele, home, Simu(), "fin", "--essai")
    verifie("fin --essai : récapitulatif, rien marqué", code == 0 and "Fait :" in out and "fin" not in cfg_de(home)["etapes"], out)
    code, out = lancer(modele, home, Simu(), "fin", "--oui")
    code2, out2 = lancer(modele, home, Simu(), "etat")
    verifie("fin : accueil fini, régularisation et point de retour sans objet", code == 0
            and "Installation finie." in out2 and "[sans objet] Régularisation" in out2
            and "[sans objet] Point de retour" in out2, out + out2)
    return out


def cas_existant(T):
    t = T / "existant"
    depot, home = monter(t)
    racine = home / "Claude Code"
    (home / ".claude").mkdir()
    (home / ".claude" / "CLAUDE.md").write_text("# mes règles\n", encoding="utf-8")
    (racine / "projet-x").mkdir(parents=True)
    (racine / "projet-x" / "CLAUDE.md").write_text("# projet\n", encoding="utf-8")
    (racine / "CLAUDE.md").write_text("# commun perso\n", encoding="utf-8")
    code, out = lancer(depot, home, Simu(), "detecter")
    verifie("detecter : déjà utilisé, constats listés", code == 0 and "DÉJÀ UTILISÉ" in out
            and "règles globales présentes" in out and "dossiers avec des règles" in out, out)
    code, out = lancer(depot, home, Simu(), "chemins", "--auto", "--oui")
    verifie("chemins : mode existant, pas d'atelier", code == 0 and cfg_de(home)["mode"] == "existant"
            and "atelier" not in cfg_de(home), out)
    code, out = lancer(depot, home, Simu(), "placer", "--oui")
    modele = racine / "gardienne" / "modele"
    code, out = lancer(modele, home, Simu(), "etat")
    verifie("etat existant : point de retour avant les règles", "Prochaine étape : Point de retour" in out, out)
    code, out = lancer(modele, home, Simu(echec="rev-parse"), "point-de-retour", "--oui")
    verifie("point de retour sans historique git : arrêt expliqué", code == 1 and "historique git" in out, out)
    avant = instantane(racine)
    simu = Simu()
    code, out = lancer(modele, home, simu, "point-de-retour", "--essai")
    verifie("point de retour --essai : rien fait", code == 0 and instantane(racine) == avant
            and not any("tag" in c for c in simu.commandes), out)
    simu = Simu()
    code, out = lancer(modele, home, simu, "point-de-retour", "--oui")
    liste = racine / "gardienne" / "sauvegardes" / "sources-avant-accueil.txt"
    verifie("point de retour : marqueur git, liste, restaurer.py creer", code == 0
            and ["git", "-C", str(modele), "tag", "avant-accueil"] in simu.commandes
            and any(c[1:3] == [str(modele / "sauvegardes" / "restaurer.py"), "creer"] and "--tag" in c
                    and "sauvegardes" in c[c.index("--sources") + 1] for c in simu.commandes)
            and str(home / ".claude" / "CLAUDE.md") in liste.read_text(encoding="utf-8")
            and str(racine / "CLAUDE.md") in liste.read_text(encoding="utf-8")
            and cfg_de(home)["etapes"]["retour"]["statut"] == "fait", out)
    ancien_g = home / ".claude" / "rules" / "anciennes-regles-globales.md"
    ancien_c = racine / ".claude" / "rules" / "anciennes-regles-communes.md"
    verifie("point de retour : fichiers des anciennes règles notés (absents), pour être mis de côté au retour",
            str(ancien_g) in liste.read_text(encoding="utf-8") and str(ancien_c) in liste.read_text(encoding="utf-8"))
    verifie("point de retour : réglages absents notés (écrits ensuite par l'installateur, mis de côté au retour)",
            str(home / ".claude" / "settings.json") in liste.read_text(encoding="utf-8"))
    code, out, _ = installer_lance(modele, home, "--oui", "--sans", "taches")
    g = (home / ".claude" / "CLAUDE.md").read_text(encoding="utf-8")
    verifie("existant : ancien global gardé actif dans ~/.claude/rules, global identique à sa source", code == 0
            and g == "# global\n" and ancien_g.read_text(encoding="utf-8").endswith("\n\n# mes règles\n")
            and ancien_c.exists() and len(cfg_de(home)["anciennes_regles"]) == 2, out)
    code, out = lancer(modele, home, Simu(), "etat")
    verifie("etat : comptes et ia sans objet, anciennes règles signalées", "[sans objet] Comptes" in out
            and "[sans objet] Outil ia" in out and f"Anciennes règles gardées actives : {ancien_g}" in out
            and "ABSENTES" not in out, out)
    # Publication du global pendant la régularisation : le global change, les anciennes règles restent chargées.
    (home / ".claude" / "CLAUDE.md").write_text("# global publié\n", encoding="utf-8")
    code, out = lancer(modele, home, Simu(), "etat")
    verifie("etat : publication du global sans effet sur les anciennes règles", code == 0 and "ABSENTES" not in out
            and ancien_g.exists(), out)
    # Fichier des anciennes règles disparu pendant la régularisation : signalé.
    ancien_c.rename(ancien_c.with_suffix(".bak"))
    code, out = lancer(modele, home, Simu(), "etat")
    verifie("etat : fichier d'anciennes règles absent signalé", code == 0
            and f"ABSENTES : {ancien_c}" in out and out.count("ABSENTES") == 1, out)
    ancien_c.with_suffix(".bak").rename(ancien_c)
    code, out = lancer(modele, home, Simu(), "anciennes")
    verifie("anciennes : liste des deux fichiers", code == 0 and out.count("présent (chargé par Claude Code)") == 2, out)
    avant = instantane(home / ".claude")
    code, out = lancer(modele, home, Simu(), "anciennes", "--retirer", "--essai")
    verifie("anciennes --retirer --essai : rien fait", code == 0 and instantane(home / ".claude") == avant, out)
    code, out = lancer(modele, home, Simu(), "anciennes", "--retirer", "--oui")
    mis = list((racine / "gardienne" / "sauvegardes").rglob("anciennes-regles-*.md"))
    verifie("anciennes --retirer : fichiers déplacés dans les sauvegardes, régularisation marquée", code == 0
            and not ancien_g.exists() and not ancien_c.exists() and len(mis) == 2
            and (home / ".claude" / "CLAUDE.md").read_text(encoding="utf-8") == "# global publié\n"
            and cfg_de(home)["etapes"]["regularisation"]["statut"] == "fait", out)
    code, out = lancer(modele, home, Simu(), "etat")
    verifie("etat : régularisation finie, sans alerte", "ABSENTES" not in out
            and "Anciennes règles gardées actives" not in out, out)


def cas_refus_et_erreurs(T):
    t = T / "erreurs"
    depot, home = monter(t)
    racine = home / "R"
    code, out = lancer(depot, home, Simu(), "chemins", "--racine", str(racine), "--gardienne", str(T / "ailleurs" / "g"), "--oui")
    verifie("chemins : gardienne hors racine refusée", code == 1 and "directement dans la racine" in out, out)
    (racine / "maison").mkdir(parents=True)
    (racine / "maison" / "CLAUDE.md").write_text("# autre section\n", encoding="utf-8")
    code, out = lancer(depot, home, Simu(), "chemins", "--racine", str(racine), "--gardienne", "maison", "--oui")
    verifie("chemins : dossier d'une autre section refusé", code == 1 and "un dossier, un rôle" in out
            and not (home / ".la-gardienne").exists(), out)
    code, out = lancer(depot, home, Simu(), "chemins", "--racine", str(racine), "--atelier", "outils", "--oui")
    verifie("chemins manuels : noms relatifs à la racine", code == 0 and cfg_de(home)["atelier"] == str(racine / "outils")
            and cfg_de(home)["gardienne"] == str(racine / "gardienne"), out)
    code, out = lancer(depot, home, Simu(), "session", "gardienne", "local_xyz-gardienne", "--oui")
    verifie("session avant placement : arrêt", code == 1 and "placer" in out, out)
    (racine / "gardienne" / "modele").mkdir()
    (racine / "gardienne" / "modele" / "autre.txt").write_text("x", encoding="utf-8")
    code, out = lancer(depot, home, Simu(), "placer", "--oui")
    verifie("placer : modele/ déjà rempli d'autre chose, arrêt", code == 1 and "n'est pas vide" in out, out)
    (racine / "gardienne" / "modele" / "autre.txt").unlink()
    code, out = lancer(depot, home, Simu(), "placer", "--oui")
    modele = racine / "gardienne" / "modele"
    code, out = lancer(modele, home, Simu(), "session", "inconnue", "local_xyz-gardienne", "--oui")
    verifie("session : dossier inconnu refusé", code == 1 and "n'est pas un dossier de section" in out, out)
    code, out = lancer(modele, home, Simu(), "session", "gardienne", "pas un id", "--oui")
    verifie("session : identifiant invalide refusé", code == 1 and "invalide" in out, out)
    lancer(modele, home, Simu(), "session", "gardienne", "local_xyz-gardienne", "--oui")
    code, out = lancer(modele, home, Simu(), "session", "outils", "local_xyz-gardienne", "--oui")
    verifie("session : même id pour deux sections refusé", code == 1 and "autre section" in out, out)
    code, out = lancer(modele, home, Simu(), "session", "gardienne", "local_xyz-autre", "--oui")
    sess = (modele / "client" / "sessions.txt").read_text(encoding="utf-8")
    verifie("session : ligne remplacée, pas doublée", code == 0 and sess.count("gardienne · local_") == 2
            and "local_xyz-gardienne" not in sess.replace("# gardienne · local_<id>", ""), sess)
    code, out = lancer(modele, home, Simu(oui=False), "session", "outils", "local_xyz-outils")
    verifie("session sans accord : rien écrit", code == 1 and "local_xyz-outils" not in
            (modele / "client" / "sessions.txt").read_text(encoding="utf-8"), out)

    # Fichier existant jamais remplacé.
    (racine / "gardienne" / "CLAUDE.md").write_text("# ma gardienne\n", encoding="utf-8")
    code, out = lancer(modele, home, Simu(), "sections", "--oui")
    verifie("sections : CLAUDE.md existant laissé tel quel", code == 0
            and (racine / "gardienne" / "CLAUDE.md").read_text(encoding="utf-8") == "# ma gardienne\n"
            and "laissé tel quel" in out and (racine / "gardienne" / "CLAUDE.local.md").exists(), out)

    # Clés : sans terminal, sans keyring, nom inconnu.
    code, out = lancer(modele, home, Simu(coffre=Coffre()), "cle", "gemini")
    verifie("cle sans terminal : commande à lancer dans PowerShell", code == 1 and "PowerShell" in out
            and "cle gemini" in out, out)
    code, out = lancer(modele, home, Simu(coffre=None, terminal=True), "cle", "groq")
    verifie("cle sans keyring : explication", code == 1 and "keyring" in out and "partie 9" in out, out)
    code, out = lancer(modele, home, Simu(coffre=Coffre()), "cle", "openai")
    verifie("cle : nom inconnu refusé", code == 1 and "nom inconnu" in out, out)
    py = racine / "outils" / "aiguilleur" / ".venv" / "Scripts" / "python.exe"
    py.parent.mkdir(parents=True)
    py.write_text("", encoding="utf-8")
    code, out = lancer(modele, home, Simu(coffre=None), "comptes")
    verifie("comptes sans keyring : Python de l'outil ia proposé", code == 1 and str(py) in out, out)
    coffre = Coffre({("ia-gratuites", "cloudflare-compte"): "ancien"})
    code, out = lancer(modele, home, Simu(coffre=coffre, terminal=True, oui=False, saisies=["jeton-xyz"]),
                       "cle", "cloudflare")
    verifie("cle cloudflare : valeur existante gardée sans accord, jeton saisi", code == 0
            and coffre.v[("ia-gratuites", "cloudflare-compte")] == "ancien"
            and coffre.v[("ia-gratuites", "cloudflare-jeton")] == "jeton-xyz" and "jeton-xyz" not in out, out)

    # Tests de clé : réseau simulé.
    coffre = Coffre({("ia-gratuites", "gemini"): CLE_GEMINI, ("ia-gratuites", "groq"): "gsk_faux",
                     ("ia-gratuites", "cloudflare-compte"): "compte123", ("ia-gratuites", "cloudflare-jeton"): "jeton"})
    simu = Simu(coffre=coffre, http=(200, '{"models": []}'))
    code, out = lancer(modele, home, simu, "tester", "gemini")
    verifie("tester gemini : liste des modèles, clé en en-tête, jamais affichée", code == 0
            and simu.appels[0][0].startswith("https://generativelanguage.googleapis.com/v1beta/models")
            and CLE_GEMINI not in simu.appels[0][0] and simu.appels[0][1]["x-goog-api-key"] == CLE_GEMINI
            and CLE_GEMINI not in out, out)
    simu = Simu(coffre=coffre, http=(401, f'{{"error": "bad key {CLE_GEMINI}"}}'))
    code, out = lancer(modele, home, simu, "tester", "gemini")
    verifie("tester : refus expliqué, clé masquée dans le détail", code == 2 and "clé refusée" in out
            and CLE_GEMINI not in out and "<masqué>" in out, out)
    simu = Simu(coffre=coffre, http=(200, "{}"))
    code, out = lancer(modele, home, simu, "tester", "cloudflare")
    verifie("tester cloudflare : compte dans l'adresse, jeton en en-tête", code == 0
            and "/accounts/compte123/ai/models/search" in simu.appels[0][0]
            and simu.appels[0][1]["Authorization"] == "Bearer jeton", out)
    simu = Simu(coffre=coffre, http=OSError("pas de réseau"))
    code, out = lancer(modele, home, simu, "tester", "groq")
    verifie("tester : réseau absent expliqué", code == 2 and "connexion" in out
            and simu.appels[0][0] == "https://api.groq.com/openai/v1/models", out)
    simu = Simu(coffre=Coffre(), http=(200, "{}"))
    code, out = lancer(modele, home, simu, "tester", "groq")
    verifie("tester : clé absente, aucun appel", code == 2 and not simu.appels and "cle groq" in out, out)
    simu = Simu(coffre=coffre, http=(200, "{}"))
    code, out = lancer(modele, home, simu, "tester", "groq", "--essai")
    verifie("tester --essai : aucun appel", code == 0 and not simu.appels, out)

    # Outil ia : dossier étranger jamais remplacé ; échec de pip arrête.
    (racine / "outils" / "aiguilleur" / "autre.txt").write_text("x", encoding="utf-8")
    code, out = lancer(modele, home, Simu(), "ia", "--oui")
    verifie("ia : dossier occupé par autre chose, arrêt", code == 1 and "rien n'est remplacé" in out, out)
    shutil.rmtree(racine / "outils" / "aiguilleur")
    code, out = lancer(modele, home, Simu(echec="pip"), "ia", "--oui")
    verifie("ia : échec de l'installation des paquets, arrêt", code == 1 and "requirements.txt" in out
            and "ia" not in cfg_de(home).get("etapes", {}), out)
    code, out = lancer(modele, home, Simu(), "ia", "--classe-b", "--oui")
    verifie("ia --classe-b sans fichier dédié : signalé, base installée", code == 0
            and "requirements-classe-b.txt absent" in out, out)

    # marquer, fin incomplète.
    code, out = lancer(modele, home, Simu(), "marquer", "inconnue", "fait")
    verifie("marquer : étape inconnue refusée", code == 1, out)
    code, out = lancer(modele, home, Simu(), "fin", "--oui")
    verifie("fin : refusée tant qu'une étape est à faire", code == 1 and "À faire :" in out
            and "fin" not in cfg_de(home)["etapes"], out)
    lancer(modele, home, Simu(), "marquer", "regles", "refuse", "--note", "refus de l'utilisateur")
    code, out = lancer(modele, home, Simu(), "etat")
    verifie("marquer refusé : visible dans l'état", "[refusé" in out and "refus de l'utilisateur" in out, out)
    lancer(modele, home, Simu(), "marquer", "regles", "a-faire")
    verifie("marquer à faire : marque retirée", "regles" not in cfg_de(home)["etapes"])


def cas_corrections(T):
    """Constats de la revue indépendante : fins de ligne Windows, ZIP sans git, ordre des étapes, PyTorch,
    commit des sessions, coffre d'essai."""
    # Modèles en fins de ligne Windows (clone CRLF) : import du bloc posé, aucun \r dans la sortie.
    t = T / "crlf"
    depot, home = monter(t)
    for f in (depot / "accueil" / "modeles").rglob("*"):
        if f.is_file():
            f.write_bytes(f.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
    lancer(depot, home, Simu(), "chemins", "--auto", "--oui")
    lancer(depot, home, Simu(), "placer", "--oui")
    modele = home / "Claude Code" / "gardienne" / "modele"
    code, out = lancer(modele, home, Simu(), "sections", "--oui")
    g_local = (home / "Claude Code" / "gardienne" / "CLAUDE.local.md").read_bytes().decode("utf-8")
    verifie("CRLF : ligne <IMPORTS> remplacée par l'import du bloc, sortie en LF", code == 0
            and g_local.endswith(installer.ligne_import(modele / "blocs" / "conception-regles.md") + "\n")
            and "<IMPORTS>" not in g_local and "\r" not in g_local, g_local)
    # Session donnée par son chemin complet (sous la racine), ou refusée hors racine.
    code, out = lancer(modele, home, Simu(), "session", str(home / "Claude Code" / "gardienne"), "local_abc-chemin",
                       "--oui")
    verifie("session : chemin complet sous la racine accepté", code == 0
            and "gardienne · local_abc-chemin · gardienne" in (modele / "client" / "sessions.txt").read_text(
                encoding="utf-8"), out)
    code, out = lancer(modele, home, Simu(), "session", str(t / "ailleurs"), "local_abc-ailleurs", "--oui")
    verifie("session : chemin hors racine refusé", code == 1 and "n'est pas sous la racine" in out, out)
    # Terminal : entrée et sortie de console exigées (entrée seule : périphérique nul de Windows, sous Claude).
    class Faux:
        def __init__(self, tty):
            self.tty = tty

        def isatty(self):
            return self.tty
    vrais = sys.stdin, sys.stdout
    try:
        sys.stdin, sys.stdout = Faux(True), Faux(False)
        seule_entree = accueil.Systeme().terminal()
        sys.stdin, sys.stdout = Faux(True), Faux(True)
        les_deux = accueil.Systeme().terminal()
    finally:
        sys.stdin, sys.stdout = vrais
    verifie("terminal : entrée seule refusée, entrée et sortie acceptées", seule_entree is False and les_deux is True)

    # Téléchargement en ZIP (sans .git) : essai montré, puis git init et premier commit.
    t = T / "zip"
    depot, home = monter(t)
    shutil.rmtree(depot / ".git")
    lancer(depot, home, Simu(), "chemins", "--auto", "--oui")
    modele = home / "Claude Code" / "gardienne" / "modele"
    simu = Simu()
    code, out = lancer(depot, home, simu, "placer", "--essai")
    verifie("ZIP : placer --essai montre la copie et l'historique à créer, rien fait", code == 0
            and not modele.exists() and "ESSAI  Copier le dépôt" in out and "ESSAI  Créer l'historique git" in out
            and "Dépôt téléchargé" in out and not simu.commandes, out)
    simu = Simu()
    code, out = lancer(depot, home, simu, "placer", "--oui")
    verifie("ZIP : placer crée l'historique (init, add, commit) et marque l'étape", code == 0
            and [c[3:] for c in simu.commandes if c[0].endswith("git.exe")][:2] == [["init", "-q"], ["add", "-A"]]
            and any("commit" in c and "Dépôt téléchargé" in c for c in simu.commandes)
            and cfg_de(home)["etapes"]["placer"]["statut"] == "fait", out)
    # ZIP déjà placé avant la correction (copie sans .git) : placer relancé crée l'historique, sans recopier.
    t = T / "zip2"
    depot, home = monter(t)
    shutil.rmtree(depot / ".git")
    lancer(depot, home, Simu(), "chemins", "--auto", "--oui")
    modele = home / "Claude Code" / "gardienne" / "modele"
    shutil.copytree(depot, modele)
    code, out = lancer(modele, home, Simu(), "etat")
    verifie("ZIP déjà copié sans .git : etat redonne placer", "Prochaine étape : Dépôt placé" in out, out)
    simu = Simu(absents={"git"})
    code, out = lancer(modele, home, simu, "placer", "--oui")
    verifie("ZIP, git absent : installation de git proposée (winget), puis relance demandée", code == 1
            and any(c[:2] == ["winget", "install"] and "Git.Git" in c for c in simu.commandes)
            and "rouvrir le terminal" in out and "placer" not in cfg_de(home).get("etapes", {}), out)
    simu = Simu()
    code, out = lancer(modele, home, simu, "placer", "--oui")
    verifie("ZIP déjà copié : placer relancé crée l'historique sans recopier", code == 0 and "déjà placé" in out
            and any("init" in c for c in simu.commandes) and (modele / ".git").exists(), out)
    code, out = lancer(modele, home, Simu(echec="rev-parse"), "point-de-retour", "--oui")
    verifie("point de retour sans git : la commande placer est donnée", code == 1 and "placer --essai" in out, out)

    # Ordre des étapes : outil ia (qui apporte keyring) avant les comptes ; commande des règles sans les tâches.
    verifie("étapes : outil ia avant les comptes", accueil.NOMS_ETAPES.index("ia") < accueil.NOMS_ETAPES.index("comptes"))
    lancer(modele, home, Simu(), "marquer", "retour", "fait")
    code, out = lancer(modele, home, Simu(), "etat")
    verifie("etat : installer.py proposé avec --sans taches", "installer.py\" --essai --sans taches" in out, out)

    # Session : sessions.txt et REGISTRE.md commités.
    (modele / "generer_registre.py").write_text("# faux\n", encoding="utf-8")
    simu = Simu()
    code, out = lancer(modele, home, simu, "session", "gardienne", "local_abc-gardienne", "--oui")
    verifie("session : registre régénéré et commit de sessions.txt et REGISTRE.md", code == 0
            and any(c[1].endswith("generer_registre.py") for c in simu.commandes if len(c) > 1)
            and any("commit" in c and "client/sessions.txt" in c and "REGISTRE.md" in c for c in simu.commandes), out)

    # Classe B : PyTorch 2.7.1 processeur installé avant requirements-classe-b.txt, montré dans l'essai.
    lancer(modele, home, Simu(), "chemins", "--auto", "--avec-atelier", "--oui")
    (modele / "outils" / "ia" / "requirements-classe-b.txt").write_text("presidio-analyzer\n", encoding="utf-8")
    code, out = lancer(modele, home, Simu(), "ia", "--classe-b", "--essai")
    verifie("ia --classe-b --essai : PyTorch processeur annoncé", code == 0 and "torch==2.7.1" in out
            and "download.pytorch.org/whl/cpu" in out, out)
    simu = Simu()
    code, out = lancer(modele, home, simu, "ia", "--classe-b", "--oui")
    pips = [c for c in simu.commandes if "pip" in c]
    verifie("ia --classe-b : torch==2.7.1 (cpu) puis requirements-classe-b.txt", code == 0 and len(pips) == 3
            and pips[1][-3:] == list(accueil.TORCH) and pips[2][-1].endswith("requirements-classe-b.txt"), pips)
    code, out = lancer(modele, home, Simu(), "retirer-atelier", "--oui")
    verifie("retirer-atelier : refusé quand l'outil ia est installé", code == 1 and "en service" in out
            and "atelier" in cfg_de(home), out)
    code, out = lancer(modele, home, Simu(echec="pip"), "ia", "--oui")
    verifie("ia en échec : retrait de l'atelier proposé", code == 1 and "retirer-atelier --essai" in out, out)

    # Coffre d'essai : --home autre que le vrai dossier personnel → jamais le vrai coffre (keyring jamais importé).
    class Interdit:
        def __getattr__(self, nom):
            raise AssertionError("vrai coffre ouvert")
    vrai = sys.modules.get("keyring")
    sys.modules["keyring"] = Interdit()
    ancien = {k: os.environ.pop(k, None) for k in ("LA_GARDIENNE_COFFRE", "LA_GARDIENNE_CONFIG")}
    try:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = accueil.main(["comptes", "--home", str(home), "--depot", str(modele)])
            code2 = accueil.main(["tester", "groq", "--home", str(home), "--depot", str(modele)])
        out = out.getvalue()
        f = installer.chemin_config(home).parent / "coffre-essai.json"
        accueil.CoffreEssai(f).set_password("ia-gratuites", "groq", "fausse")
        out2 = io.StringIO()
        with contextlib.redirect_stdout(out2):
            code3 = accueil.main(["tester", "groq", "--home", str(home), "--depot", str(modele)])
        os.environ["LA_GARDIENNE_COFFRE"] = "faux"
        choix_faux = accueil.fichier_coffre_essai(Path.home())
        os.environ["LA_GARDIENNE_COFFRE"] = "vrai"
        choix_vrai = accueil.fichier_coffre_essai(home)
        del os.environ["LA_GARDIENNE_COFFRE"]
        os.environ["LA_GARDIENNE_CONFIG"] = str(T / "conf.json")
        choix_config = accueil.fichier_coffre_essai(Path.home())
        del os.environ["LA_GARDIENNE_CONFIG"]
        choix_reel = accueil.fichier_coffre_essai(Path.home())
    finally:
        for k, v in ancien.items():
            if v is not None:
                os.environ[k] = v
        if vrai is None:
            del sys.modules["keyring"]
        else:
            sys.modules["keyring"] = vrai
    verifie("coffre d'essai : comptes et tester sans le vrai coffre, aucun appel", code == 0 and code2 == 2
            and "Coffre d'essai" in out and "4 clé(s) absente(s)" in out and code3 == 0
            and "aucun appel" in out2.getvalue(), out + out2.getvalue())
    verifie("coffre d'essai : LA_GARDIENNE_COFFRE=faux, =vrai, LA_GARDIENNE_CONFIG, poste réel",
            choix_faux is not None and choix_vrai is None and choix_config == T / "coffre-essai.json"
            and choix_reel is None, (choix_faux, choix_vrai, choix_config, choix_reel))


def cas_essai_vm(T):
    """Corrections après l'essai réel en machine virtuelle : skills rangés par l'application, imports
    à approuver seulement hors du dossier, titre des sessions, retrait d'une clé du coffre."""
    t = T / "essai-vm"
    depot, home = monter(t)
    racine = home / "Claude Code"
    claude = home / ".claude"
    # Poste presque neuf : seuls les skills de l'application (skills/synced, des centaines de fichiers) et un skill perso.
    for n in ("docx", "pdf", "xlsx", "pptx"):
        f = claude / "skills" / "synced" / "compte_1" / n / "SKILL.md"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("---\nname: " + n + "\n---\n", encoding="utf-8")
    (claude / "skills" / "synced" / "compte_1" / "manifest.json").write_text("{}", encoding="utf-8")
    code, out = lancer(depot, home, Simu(), "detecter")
    verifie("essai VM : skills de l'application seuls → environnement neuf", code == 0 and "NEUF" in out
            and "synced" not in out, out)
    (claude / "skills" / "perso").mkdir(parents=True)
    (claude / "skills" / "perso" / "SKILL.md").write_text("---\nname: perso\n---\n", encoding="utf-8")
    (claude / "CLAUDE.md").write_text("# mes règles\n", encoding="utf-8")
    code, out = lancer(depot, home, Simu(), "detecter")
    verifie("essai VM : skills personnels sans « synced »", code == 0 and "skills personnels : perso" in out
            and "synced" not in out, out)
    code, out = lancer(depot, home, Simu(), "chemins", "--auto", "--avec-atelier", "--oui")
    code, out = lancer(depot, home, Simu(), "placer", "--oui")
    modele = racine / "gardienne" / "modele"
    code, out = lancer(modele, home, Simu(), "point-de-retour", "--oui")
    liste = (racine / "gardienne" / "sauvegardes" / "sources-avant-accueil.txt").read_text(encoding="utf-8").splitlines()
    verifie("essai VM : point de retour sans les skills de l'application", code == 0
            and str(claude / "skills" / "perso") in liste and str(claude / "skills") not in liste
            and not any("synced" in l for l in liste), liste)
    verifie("essai VM : skills de la gardienne notés absents (mis de côté en cas de retour)",
            str(home / ".claude/skills/clearprob/SKILL.md") in liste
            and str(home / ".claude/skills/skiller/SKILL.md") in liste, liste)
    # Sections : la gardienne importe un bloc rangé dans son propre dossier (modele/blocs) : pas d'approbation.
    code, out, _ = installer_lance(modele, home, "--oui", "--sans", "taches")
    code, out = lancer(modele, home, Simu(), "sections", "--oui")
    acc = accueil.Accueil(home, sys_=Simu(), depot=modele)
    verifie("essai VM : import de la gardienne interne, atelier sans import → approbation sans objet",
            acc.sections_a_approuver() == [] and acc.statut("imports")[0] == "sans-objet", acc.sections_a_approuver())
    a_local = racine / accueil.NOM_ATELIER / "CLAUDE.local.md"
    a_local.write_text(a_local.read_text(encoding="utf-8") + installer.ligne_import(modele / "blocs" / "ia.md") + "\n"
                       "```\n@C:/dans/un/bloc/de/code.md\n```\nÉcrire à @quelquun.\n", encoding="utf-8")
    acc = accueil.Accueil(home, sys_=Simu(), depot=modele)
    ap = acc.sections_a_approuver()
    verifie("essai VM : atelier qui importe depuis la gardienne → approbation demandée pour lui seul",
            [d.name for _, d, _ in ap] == [accueil.NOM_ATELIER] and len(ap[0][2]) == 1
            and acc.statut("imports")[0] == "a-faire", ap)
    # Sessions : titre à donner, puis état de l'étape des imports.
    code, out = lancer(modele, home, Simu(), "session", "gardienne", "local_vm-gardienne", "--oui")
    code2, out2 = lancer(modele, home, Simu(), "session", accueil.NOM_ATELIER, "local_vm-atelier", "--oui")
    verifie("essai VM : titre des sessions (La gardienne, nom de l'atelier), renommage expliqué", code == code2 == 0
            and "Titre de la session : « La gardienne »" in out and f"Titre de la session : « {accueil.NOM_ATELIER} »" in out2
            and "outil pour changer le titre" in out and "menu « … »" in out and "si l'option apparaît" in out, out + out2)
    code, out = lancer(modele, home, Simu(), "session", "gardienne", "local_vm-gardienne", "--essai")
    verifie("essai VM : pas de consigne de titre en essai", "Titre de la session" not in out, out)
    code, out = lancer(modele, home, Simu(), "etat")
    verifie("essai VM : etat liste les dossiers à approuver, la gardienne sans objet",
            "Prochaine étape : Imports" in out and str(racine / accueil.NOM_ATELIER) + " — import hors du dossier" in out
            and "(sans objet : " + str(racine / "gardienne") in out, out)
    # Retrait d'une clé du coffre.
    coffre = Coffre({("ia-gratuites", "gemini"): CLE_GEMINI, ("ia-gratuites", "cloudflare-compte"): "c",
                     ("ia-gratuites", "cloudflare-jeton"): "j"})
    code, out = lancer(modele, home, Simu(coffre=coffre), "oublier", "gemini", "--essai")
    verifie("oublier --essai : rien retiré", code == 0 and ("ia-gratuites", "gemini") in coffre.v and "ESSAI" in out, out)
    code, out = lancer(modele, home, Simu(coffre=coffre, oui=False), "oublier", "gemini")
    verifie("oublier sans accord : rien retiré", code == 1 and ("ia-gratuites", "gemini") in coffre.v, out)
    code, out = lancer(modele, home, Simu(coffre=coffre), "oublier", "gemini", "--oui")
    verifie("oublier --oui : clé retirée, valeur jamais affichée", code == 0 and ("ia-gratuites", "gemini") not in coffre.v
            and CLE_GEMINI not in out and "cle gemini" in out, out)
    code, out = lancer(modele, home, Simu(coffre=coffre), "oublier", "gemini", "--oui")
    verifie("oublier : clé absente, rien à retirer", code == 0 and "rien à retirer" in out, out)
    code, out = lancer(modele, home, Simu(coffre=coffre), "oublier", "cloudflare", "--oui")
    verifie("oublier cloudflare : compte et jeton retirés", code == 0 and not coffre.v, out)
    code, out = lancer(modele, home, Simu(coffre=None), "oublier", "groq", "--oui")
    verifie("oublier sans keyring : Python de l'outil ia indiqué", code == 1 and "keyring" in out, out)
    # Faux coffre (fichier), jamais le vrai : keyring interdit.
    class Interdit:
        def __getattr__(self, nom):
            raise AssertionError("vrai coffre ouvert")
    vrai = sys.modules.get("keyring")
    sys.modules["keyring"] = Interdit()
    try:
        f = installer.chemin_config(home).parent / "coffre-essai.json"
        accueil.CoffreEssai(f).set_password("ia-gratuites", "groq", "fausse")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = accueil.main(["oublier", "groq", "--oui", "--home", str(home), "--depot", str(modele)])
        reste = json.loads(f.read_text(encoding="utf-8"))
    finally:
        if vrai is None:
            del sys.modules["keyring"]
        else:
            sys.modules["keyring"] = vrai
    verifie("oublier : faux coffre d'essai, vrai coffre jamais ouvert", code == 0 and reste == {}
            and "Coffre d'essai" in out.getvalue(), out.getvalue())


class SimuReel(Simu):
    """git et scripts Python lancés pour de vrai (dossier temporaire, dossier personnel simulé) ; le reste simulé."""

    def __init__(self, home, **k):
        super().__init__(**k)
        # dossier personnel et données d'application simulés : aucun script ne lit le vrai poste
        self.env_reel = dict(os.environ, USERPROFILE=str(home), HOME=str(home), PYTHONUTF8="1",
                             LOCALAPPDATA=str(Path(home) / "AppData" / "Local"))
        self.env_reel.pop("LA_GARDIENNE_CONFIG", None)

    def trouver(self, programme):
        return shutil.which("git") if programme == "git" else super().trouver(programme)

    def reel(self, cmd):
        return (Path(cmd[0]).stem.lower() == "git" or cmd[0] == sys.executable and len(cmd) > 1
                and cmd[1].endswith(".py"))

    def lancer(self, cmd, cwd=None):
        if not self.reel(cmd):
            return super().lancer(cmd, cwd)
        self.commandes.append(cmd)
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=cwd,
                           env=self.env_reel)
        return r.returncode, (r.stdout or "") + (r.stderr or "")

    def python(self):
        return sys.executable


class SimuInstallerReel(SimuInstaller):
    def __init__(self, home):
        super().__init__()
        self.r = SimuReel(home)

    def trouver(self, p):
        return self.r.trouver(p)

    def lancer(self, cmd):
        if cmd[:1] == ["git"]:
            cmd = [shutil.which("git"), *cmd[1:]]
        if self.r.reel(cmd):
            self.commandes.append(cmd)
            return self.r.lancer(cmd)
        return super().lancer(cmd)

    def python(self):
        return sys.executable


def cas_installation_reelle(T):
    """Installation neuve depuis un téléchargement en ZIP du dépôt complet, git et scripts réels :
    restes.py ne trouve rien (critère de fin de la régularisation atteignable). Sauté hors du dépôt complet."""
    if not (ICI.parent / "restes.py").exists() or not shutil.which("git"):
        print("(installation réelle sautée : restes.py absent, dépôt incomplet, ou git absent)")
        return
    t = T / "reelle"
    depot = t / "telechargement" / "la-gardienne"
    shutil.copytree(ICI.parent, depot, ignore=shutil.ignore_patterns(".git", "__pycache__", ".pytest_cache", ".venv"))
    home = t / "home"
    home.mkdir()
    racine = home / "Claude Code"
    g = racine / "gardienne"
    modele = g / "modele"
    etapes = []
    A = lambda d, *a: etapes.append((" ".join(a), *lancer(d, home, SimuReel(home), *a)))  # noqa: E731

    def I(*a):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = installer.main(["--depot", str(modele), "--home", str(home), *a], SimuInstallerReel(home))
        etapes.append(("installer " + " ".join(a), code, out.getvalue()))
    A(depot, "chemins", "--auto", "--avec-atelier", "--oui")
    A(depot, "placer", "--oui")
    I("--oui", "--sans", "taches")
    A(modele, "sections", "--oui")
    A(modele, "session", "gardienne", "local_essai-gardienne", "--oui")
    A(modele, "session", accueil.NOM_ATELIER, "local_essai-atelier", "--nom", "atelier", "--oui")
    A(modele, "ia", "--oui")
    rates = [(n, c, o[-600:]) for n, c, o in etapes if c != 0]
    verifie("installation réelle (ZIP) : chaque étape à code 0", not rates, rates)
    a_local = (racine / accueil.NOM_ATELIER / "CLAUDE.local.md").read_text(encoding="utf-8")
    verifie("bloc ia livré : importé par l'atelier au nom par défaut (ligne « Clients »)",
            installer.ligne_import(modele / "blocs" / "ia.md") in a_local, a_local)
    r = subprocess.run([sys.executable, str(modele / "restes.py"), "--gardienne", str(g)], capture_output=True,
                       text=True, encoding="utf-8", errors="replace", env=SimuReel(home).env_reel)
    verifie("installation neuve → 0 reste (restes.py)", r.returncode == 0 and "Résultat : 0 reste(s)" in r.stdout,
            r.stdout + r.stderr)
    log = subprocess.run(["git", "-C", str(modele), "log", "--format=%s"], capture_output=True, text=True,
                         encoding="utf-8").stdout
    verifie("installation réelle : historique créé et commits d'installation", "Dépôt téléchargé" in log
            and "Installation : chemins" in log and "Session enregistrée" in log, log)


def script_reel(home, *cmd):
    r = subprocess.run([sys.executable, *map(str, cmd)], capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env=SimuReel(home).env_reel)
    return r.returncode, r.stdout + r.stderr


def parcours_reel(T, nom, home_prepare=None, avec_atelier=True):
    """Téléchargement en ZIP du dépôt complet placé et installé (git et scripts réels, dossier personnel simulé).
    → (home, racine, gardienne, modele, etapes) ; etapes : [(commande, code, sortie)]."""
    t = T / nom
    depot = t / "telechargement" / "la-gardienne"
    shutil.copytree(ICI.parent, depot, ignore=shutil.ignore_patterns(".git", "__pycache__", ".pytest_cache", ".venv"))
    home = t / "home"
    home.mkdir()
    racine = home / "Claude Code"
    if home_prepare:
        home_prepare(home, racine)
    g = racine / "gardienne"
    modele = g / "modele"
    etapes = []
    A = lambda d, *a: etapes.append((" ".join(a), *lancer(d, home, SimuReel(home), *a)))  # noqa: E731

    def I(*a):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = installer.main(["--depot", str(modele), "--home", str(home), *a], SimuInstallerReel(home))
        etapes.append(("installer " + " ".join(a), code, out.getvalue()))
    A(depot, "chemins", "--auto", *(["--avec-atelier"] if avec_atelier else []), "--oui")
    A(depot, "placer", "--oui")
    if home_prepare:
        A(modele, "point-de-retour", "--oui")
    I("--oui", "--sans", "taches")
    A(modele, "sections", "--oui")
    A(modele, "session", "gardienne", "local_essai-gardienne", "--oui")
    if avec_atelier:
        A(modele, "session", accueil.NOM_ATELIER, "local_essai-atelier", "--nom", "atelier", "--oui")
    return home, racine, g, modele, etapes


def cas_atelier_sans_outil(T):
    """Atelier prévu, outil ia refusé : retirer-atelier → 0 reste (restes.py), 0 écart (controle.py --toutes)."""
    if not (ICI.parent / "restes.py").exists() or not shutil.which("git"):
        print("(atelier sans outil, réel : sauté hors du dépôt complet)")
        return
    home, racine, g, modele, etapes = parcours_reel(T, "atelier-sans-outil")
    etapes.append(("marquer ia refuse", *lancer(modele, home, SimuReel(home), "marquer", "ia", "refuse", "--oui")))
    verifie("marquer ia refuse : retrait de l'atelier proposé", "retirer-atelier --essai" in etapes[-1][2], etapes[-1][2])
    avant = instantane(racine)
    code, out = lancer(modele, home, SimuReel(home), "retirer-atelier", "--essai")
    verifie("retirer-atelier --essai : rien fait", code == 0 and instantane(racine) == avant
            and "atelier" in cfg_de(home), out)
    etapes.append(("retirer-atelier", *lancer(modele, home, SimuReel(home), "retirer-atelier", "--oui")))
    rates = [(n, c, o[-600:]) for n, c, o in etapes if c != 0]
    verifie("atelier sans outil : chaque étape à code 0", not rates, rates)
    bloc = (modele / "blocs" / "ia.md").read_text(encoding="utf-8")
    a_local = (racine / accueil.NOM_ATELIER / "CLAUDE.local.md").read_text(encoding="utf-8")
    verifie("atelier retiré : configuration, ligne Clients et import ; dossier gardé",
            "atelier" not in cfg_de(home) and accueil.NOM_ATELIER not in bloc.split("Clients :")[1].split("\n")[0]
            and installer.ligne_import(modele / "blocs" / "ia.md") not in a_local
            and (racine / accueil.NOM_ATELIER / "CLAUDE.md").exists(), bloc + a_local)
    code, out = script_reel(home, modele / "restes.py", "--gardienne", g)
    verifie("atelier sans outil → 0 reste (restes.py)", code == 0 and "Résultat : 0 reste(s)" in out, out)
    code, out = script_reel(home, modele / "client" / "controle.py", "--toutes")
    verifie("atelier sans outil → 0 écart (controle.py --toutes)", code == 0 and "Résultat : 0 écart(s)" in out, out)
    code, out = lancer(modele, home, SimuReel(home), "etat")
    verifie("etat : outil ia et comptes sans objet après le retrait", "[sans objet] Outil ia" in out
            and "[sans objet] Comptes" in out, out)


def cas_existant_publication(T):
    """Environnement déjà utilisé : publication du global pendant la régularisation → commit fait, anciennes règles
    toujours chargées (fichiers présents dans les dossiers de règles), 0 écart du contrôle."""
    if not (ICI.parent / "publier_module.py").exists() or not shutil.which("git"):
        print("(environnement existant, publication réelle : sautée hors du dépôt complet)")
        return

    def preparer(home, racine):
        (home / ".claude" / "notes").mkdir(parents=True)
        (home / ".claude" / "CLAUDE.md").write_text("# mes règles\n- Toujours répondre en français.\n"
                                                    "@notes/perso.md\n", encoding="utf-8")
        (home / ".claude" / "notes" / "perso.md").write_text("- Note perso.\n", encoding="utf-8")
        (racine / "projet-x").mkdir(parents=True)
        (racine / "projet-x" / "CLAUDE.md").write_text("# projet\n", encoding="utf-8")
        (racine / "CLAUDE.md").write_text("# commun perso\n- Règle commune d'avant.\n", encoding="utf-8")
    home, racine, g, modele, etapes = parcours_reel(T, "existant-publication", preparer, avec_atelier=False)
    ancien_g = home / ".claude" / "rules" / "anciennes-regles-globales.md"
    ancien_c = racine / ".claude" / "rules" / "anciennes-regles-communes.md"
    # Changement à publier (le global est au plafond de mots : ajout dans les règles à la demande, publiées avec lui)
    ad = modele / "comportement-general" / "regles-a-la-demande.md"
    ad.write_bytes(ad.read_bytes() + "\n- Ajout publié pendant la régularisation.\n".encode("utf-8"))
    code, out = script_reel(home, modele / "publier_module.py", "global", "-m", "Essai de publication")
    etapes.append(("publier_module.py global", code, out))
    rates = [(n, c, o[-900:]) for n, c, o in etapes if c != 0]
    verifie("existant : chaque étape à code 0, publication du global comprise", not rates, rates)
    log = subprocess.run(["git", "-C", str(modele), "log", "--format=%s"], capture_output=True, text=True,
                         encoding="utf-8").stdout
    publie = (home / ".claude" / "CLAUDE.md").read_bytes()
    verifie("environnement existant → publication du global : commit fait, anciennes règles toujours chargées "
            "(fichiers présents)", "Essai de publication" in log.splitlines()[0]
            and publie == (modele / "comportement-general" / "CLAUDE-global.md").read_bytes()
            and (home / ".claude" / "regles-a-la-demande.md").read_bytes() == ad.read_bytes()
            and ancien_g.exists() and ancien_c.exists()
            and installer.ligne_import(home / ".claude" / "notes" / "perso.md") in ancien_g.read_text(encoding="utf-8"),
            log)
    code, out = script_reel(home, modele / "client" / "controle.py", "--toutes")
    verifie("existant : 0 écart du contrôle pendant la régularisation", code == 0 and "Résultat : 0 écart(s)" in out,
            out)
    code, out = script_reel(home, modele / "accueil" / "inventaire.py", "--sortie", T / "inv-existant", "--oui",
                            "--home", home)
    tsv = (T / "inv-existant" / "regles-existantes.tsv").read_text(encoding="utf-8") if code == 0 else out
    verifie("inventaire : ancien global et ancien commun lus à leur nouvel emplacement",
            "Toujours répondre en français." in tsv and "Règle commune d'avant." in tsv
            and "anciennes-regles-communes.md" in tsv, tsv)
    code, out = script_reel(home, modele / "restes.py", "--gardienne", g)
    verifie("existant : 0 reste (restes.py)", code == 0 and "Résultat : 0 reste(s)" in out, out)


def cas_config_variable(T):
    t = T / "variable"
    depot, home = monter(t)
    f = t / "ailleurs" / "conf.json"
    ancien = os.environ.get("LA_GARDIENNE_CONFIG")
    os.environ["LA_GARDIENNE_CONFIG"] = str(f)
    try:
        class S(Simu):
            def env(self, nom):
                return os.environ.get(nom, "")
        code, out = lancer(depot, home, S(), "chemins", "--auto", "--oui")
    finally:
        if ancien is None:
            del os.environ["LA_GARDIENNE_CONFIG"]
        else:
            os.environ["LA_GARDIENNE_CONFIG"] = ancien
    verifie("LA_GARDIENNE_CONFIG : configuration écrite à l'endroit nommé", code == 0 and f.exists()
            and not (home / ".la-gardienne").exists(), out)


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    cas_toml()
    with tempfile.TemporaryDirectory() as tmp:
        T = Path(tmp)
        cas_parcours_neuf(T)
        cas_existant(T)
        cas_refus_et_erreurs(T)
        cas_config_variable(T)
        cas_corrections(T)
        cas_essai_vm(T)
        cas_installation_reelle(T)
        cas_atelier_sans_outil(T)
        cas_existant_publication(T)
    print("OK" if not echecs else f"{len(echecs)} échec(s) sur {total[0]} cas")
    return 0 if not echecs else 1


if __name__ == "__main__":
    sys.exit(main())
