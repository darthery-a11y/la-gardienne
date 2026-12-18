"""Cas construits pour installer.py. Usage : python test_installer.py

Tout se passe dans un dossier temporaire (supprimé à la fin) : dossier personnel simulé, programmes et commandes
simulés. Aucune installation réelle, aucune écriture dans le vrai ~/.claude, aucune tâche planifiée créée.
"""
import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import installer  # noqa: E402

FICHIERS = {
    "README.md": "# lisez-moi <RACINE>\n",
    "ARCHITECTURE.md": "<RACINE> = racine\n",
    "comportement-general/CLAUDE-global.md": "# global\n",
    "comportement-general/regles-a-la-demande.md": "# à la demande, voir <GARDIENNE>/modele/client/sessions.txt\n",
    "comportement-general/MODULE.md": "- Version : v1.0 (déployée le JJ/MM/AAAA)\n",
    "clearprob/MODULE.md": "- Version : v1.0 (déployée le JJ/MM/AAAA)\n",
    "clearprob/SKILL.md": "---\nname: clearprob\n---\nsource : <GARDIENNE>/modele/clearprob/SKILL.md\n",
    "skiller/SKILL.md": "---\nname: skiller\n---\n",
    "commun/CLAUDE-commun.md": "# commun <GARDIENNE>\n",
    "client/sessions.txt": "# ids : <RACINE>\n",
    "publier_module.py": "# <RACINE>/<gardienne>/modele/\n",
    "blocs/conception-regles.md": "# Bloc B-REG\nClients : gardienne, section-a\n- r [B-REG-01]\n",
}
TOUTES_TACHES = ("La gardienne - releve 1", "La gardienne - releve 16", "La gardienne - controle")


class Simu:
    """Système simulé : réponses fixées, programmes présents ou non, commandes enregistrées."""

    def __init__(self, oui=True, programmes=("git", "claude", "winget", "schtasks"), version=(3, 12),
                 mcp="", taches=(), localappdata="", windows=True, statut_git=" M clearprob/MODULE.md\n"):
        self.oui, self.programmes, self.version, self.statut_git = oui, set(programmes), version, statut_git
        self.mcp, self.taches, self.localappdata, self.win = mcp, set(taches), localappdata, windows
        self.commandes, self.questions = [], []

    def demander(self, question, defaut):
        self.questions.append(question)
        return defaut

    def confirmer(self, question):
        self.questions.append(question)
        return self.oui(question) if callable(self.oui) else self.oui

    def trouver(self, p):
        return f"C:/simu/{p}.exe" if p in self.programmes else None

    def lancer(self, cmd):
        self.commandes.append(cmd)
        if cmd[:2] == ["schtasks", "/query"]:
            return (0, "") if cmd[3] in self.taches else (1, "introuvable")
        if cmd[:3] == ["claude", "mcp", "list"]:
            return 0, self.mcp
        if cmd[:1] == ["git"] and "status" in cmd:
            return 0, self.statut_git
        return 0, "simulé"

    def windows(self):
        return self.win

    def env(self, nom):
        return self.localappdata if nom == "LOCALAPPDATA" else ""

    def python(self):
        return "C:/simu/python.exe"


def monter(t, dans_gardienne=True):
    racine = t / "racine"
    depot = racine / "gardienne" / "modele" if dans_gardienne else t / "clone" / "la-gardienne"
    for rel, texte in FICHIERS.items():
        (depot / rel).parent.mkdir(parents=True, exist_ok=True)
        (depot / rel).write_text(texte, encoding="utf-8")
    (depot / ".git").mkdir()
    home = t / "home"
    home.mkdir()
    return racine, depot, home


def lancer(depot, racine, home, simu, *extra, gardienne=None):
    args = ["--depot", str(depot), "--racine", str(racine), "--home", str(home), *extra]
    if gardienne:
        args += ["--gardienne", str(gardienne)]
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = installer.main(args, simu)
    return code, out.getvalue()


def instantane(dossier):
    return {p.relative_to(dossier).as_posix(): p.read_bytes() for p in sorted(Path(dossier).rglob("*")) if p.is_file()}


def controle_imports_ok(texte):
    """L'import @ du CLAUDE.local.md est-il lu comme controle.py le lit (espaces échappés, cible existante) ?"""
    lignes = [l for l in texte.splitlines() if l.startswith("@")]
    if len(lignes) != 1:
        return False
    brut = lignes[0][1:]
    return " " not in brut.replace("\\ ", "") and Path(brut.replace("\\ ", " ")).is_file()


resultats = []


def verifie(nom, ok, detail=""):
    ok = bool(ok)
    resultats.append(ok)
    print(f"{nom} : {'RÉUSSI' if ok else 'ÉCHEC'}")
    if not ok and detail:
        print("   " + detail[-1500:].replace("\n", "\n   "))


def cas():
    with tempfile.TemporaryDirectory() as tmp:
        T = Path(tmp)

        # 1. Essai : rien n'est écrit, chaque action est montrée, aucune installation lancée.
        t = T / "essai"
        racine, depot, home = monter(t)
        avant = instantane(t)
        simu = Simu(programmes=("claude", "winget", "schtasks"))
        code, out = lancer(depot, racine, home, simu, "--essai")
        installs = [c for c in simu.commandes if c[:2] in (["winget", "install"], ["schtasks", "/create"])
                    or c[:3] == ["claude", "mcp", "add"] or "commit" in c]
        verifie("essai : rien d'écrit", code == 0 and instantane(t) == avant and not installs and not simu.questions,
                out)
        verifie("essai : actions montrées", all(m in out for m in (
            "ESSAI  Installer git", "ESSAI  Remplacer les chemins", "ESSAI  Copier ces 5 fichier(s)",
            "ESSAI  Ajouter \"Read(~/.claude/regles-a-la-demande.md)\"", "ESSAI  Ajouter Context7",
            "ESSAI  Créer le CLAUDE.md et le CLAUDE.local.md de la gardienne (2 fichier(s))",
            "ESSAI  Créer la tâche planifiée « La gardienne - releve 1 »",
            "ESSAI  Créer la tâche planifiée « La gardienne - releve 16 »", "Essai terminé")), out)
        verifie("essai : winget limité à sa source", "ESSAI  Installer git avec `winget install --id Git.Git -e "
                "--source winget --accept-source-agreements --accept-package-agreements`" in out, out)

        # 2. Installation complète, tout accepté, avec un ~/.claude/CLAUDE.md existant.
        t = T / "complet"
        racine, depot, home = monter(t)
        (home / ".claude").mkdir()
        (home / ".claude" / "CLAUDE.md").write_text("# mes anciennes règles\n", encoding="utf-8")
        (home / ".claude" / "settings.json").write_text(json.dumps({"model": "x", "permissions": {"allow": ["Bash(ls)"]}}),
                                                        encoding="utf-8")
        simu = Simu(localappdata=str(t))
        code, out = lancer(depot, racine, home, simu)
        g = racine / "gardienne"
        gp = g.as_posix()
        verifie("complet : code 0", code == 0, out)
        verifie("complet : chemins remplacés hors README et ARCHITECTURE",
                (depot / "commun/CLAUDE-commun.md").read_text(encoding="utf-8") == f"# commun {gp}\n"
                and (depot / "client/sessions.txt").read_text(encoding="utf-8") == f"# ids : {racine.as_posix()}\n"
                and "<RACINE>" in (depot / "README.md").read_text(encoding="utf-8")
                and "<RACINE>" in (depot / "ARCHITECTURE.md").read_text(encoding="utf-8")
                and "<RACINE>" in (depot / "publier_module.py").read_text(encoding="utf-8"), out)
        verifie("complet : date des fiches", "JJ/MM/AAAA" not in (depot / "clearprob/MODULE.md").read_text(encoding="utf-8"))
        copies_ok = all((home / d if b == "home" else racine / d).read_bytes() == (depot / s).read_bytes()
                        for s, b, d in installer.COPIES)
        verifie("complet : règles et deux skills copiés à l'identique", copies_ok
                and (home / ".claude/skills/skiller/SKILL.md").exists() and (racine / "CLAUDE.md").exists(), out)
        sauv = list((g / "sauvegardes").rglob("CLAUDE.md"))
        verifie("complet : ancien global sauvegardé", len(sauv) == 1
                and sauv[0].read_text(encoding="utf-8") == "# mes anciennes règles\n", out)
        reglages = json.loads((home / ".claude/settings.json").read_text(encoding="utf-8"))
        verifie("complet : lecture autorisée, réglages gardés", reglages["model"] == "x"
                and reglages["permissions"]["allow"] == ["Bash(ls)", "Read(~/.claude/regles-a-la-demande.md)",
                                                         "Read(//" + racine.as_posix()[0].lower() + racine.as_posix()[2:]
                                                         + "/*/.claude/clearprob-local.md)"]
                and list((g / "sauvegardes").rglob("settings.json")), out)
        verifie("complet : Context7 ajouté sans clé", installer.CONTEXT7 in simu.commandes
                and not any("Authorization" in " ".join(c) for c in simu.commandes), out)
        creees = [c for c in simu.commandes if c[:2] == ["schtasks", "/create"]]
        cmd = (g / "taches" / "releve.cmd").read_bytes().decode("utf-8")
        verifie("complet : trois tâches, un seul jour chacune", [c[3] for c in creees] == list(TOUTES_TACHES)
                and [c[c.index("/d") + 1] for c in creees] == ["1", "16", "MON"]
                and creees[0][5] == creees[1][5] == f'"{g / "taches" / "releve.cmd"}"', out)
        lignes = cmd.split("\r\n")
        verifie("complet : sortie en UTF-8 avec BOM, puis ajoutée", "PYTHONUTF8=1" in cmd
                and "b'\\xef\\xbb\\xbf'" in lignes[4] and lignes[4].endswith(f'"{g / "releve.txt"}"')
                and lignes[5].endswith(f'>> "{g / "releve.txt"}" 2>&1')
                and "--toutes" in (g / "taches" / "controle.cmd").read_text(encoding="utf-8"), cmd)
        role = (g / "CLAUDE.md").read_text(encoding="utf-8")
        local = (g / "CLAUDE.local.md").read_text(encoding="utf-8")
        verifie("complet : CLAUDE.md et CLAUDE.local.md de la gardienne créés", "modele/PROTOCOLE.md" in role
                and f"{racine.as_posix()}/CLAUDE.md" in role and "<RACINE>" not in role
                and local.endswith("@" + (g / "modele" / "blocs" / "conception-regles.md").as_posix().replace(" ", "\\ ") + "\n")
                and "Créer le CLAUDE.md" not in out.split("À faire à la main")[1], out)
        verifie("complet : commit proposé et fait", any("commit" in c for c in simu.commandes), out)
        verifie("complet : git non installé (déjà présent)", not any(c[:2] == ["winget", "install"] for c in simu.commandes))

        # 3. Relance : tout est déjà en place, rien de nouveau.
        simu2 = Simu(mcp="context7: https://mcp.context7.com/mcp (HTTP) - Connected",
                     taches=TOUTES_TACHES, statut_git="")
        avant = instantane(home), instantane(g)
        code, out = lancer(depot, racine, home, simu2)
        verifie("relance : rien à faire", code == 0 and (instantane(home), instantane(g)) == avant
                and not simu2.questions and f"{g / 'CLAUDE.local.md'} déjà à jour" in out
                and "Context7 : serveur MCP déjà ajouté" in out and out.count("déjà présente") == 3, out)
        # 3 bis. Relance après une seule tâche de relevé créée : seules les deux autres sont créées.
        simu3 = Simu(taches=TOUTES_TACHES[:1], statut_git="")
        code, out = lancer(depot, racine, home, simu3)
        verifie("relance partielle : tâches manquantes seulement", code == 0
                and [c[3] for c in simu3.commandes if c[:2] == ["schtasks", "/create"]] == list(TOUTES_TACHES[1:]), out)

        # 4. Commande claude absente : avertissement et explication, ni Context7 ni installation de claude.
        t = T / "sansclaude"
        racine, depot, home = monter(t)
        simu = Simu(programmes=("git", "schtasks"))
        code, out = lancer(depot, racine, home, simu)
        verifie("sans claude : expliqué, rien lancé", code == 0 and "irm https://claude.ai/install.ps1 | iex" in out
                and "winget install --id Anthropic.ClaudeCode -e --source winget" in out
                and not any(c[0] == "claude" for c in simu.commandes)
                and "/plugin install context7@context7-marketplace" in out, out)

        # 5. git absent, installation refusée : rien installé, étape manuelle rappelée.
        t = T / "sansgit"
        racine, depot, home = monter(t)
        simu = Simu(oui=lambda q: "git" not in q, programmes=("winget", "claude", "schtasks"))
        code, out = lancer(depot, racine, home, simu)
        verifie("sans git : refus respecté", code == 0 and not any(c[:2] == ["winget", "install"] for c in simu.commandes)
                and "https://git-scm.com" in out, out)
        # 5 bis. git absent, installation acceptée : winget limité à sa source (pas msstore).
        t = T / "sansgit2"
        racine, depot, home = monter(t)
        simu = Simu(programmes=("winget", "claude", "schtasks"))
        code, out = lancer(depot, racine, home, simu)
        verifie("sans git accepté : winget --source winget", code == 0
                and [c for c in simu.commandes if c[:2] == ["winget", "install"]]
                == [["winget", "install", "--id", "Git.Git", "-e", "--source", "winget",
                     "--accept-source-agreements", "--accept-package-agreements"]], out)

        # 6. Python trop ancien : arrêt avant toute écriture.
        t = T / "vieux"
        racine, depot, home = monter(t)
        avant = instantane(t)
        code, out = lancer(depot, racine, home, Simu(version=(3, 9)))
        verifie("Python 3.9 : arrêt", code == 1 and "Python 3.9" in out and instantane(t) == avant
                and "winget install --id Python.Python.3.13 -e --source winget" in out, out)

        # 7. Gardienne hors de la racine : arrêt.
        t = T / "horsracine"
        racine, depot, home = monter(t)
        avant = instantane(t)
        code, out = lancer(depot, racine, home, Simu(), gardienne=t / "ailleurs" / "g")
        verifie("gardienne hors racine : arrêt", code == 1 and "directement dans la racine" in out
                and instantane(t) == avant, out)

        # 8. Dépôt cloné ailleurs : copié dans <gardienne>/modele, puis installé depuis cette copie.
        t = T / "clone"
        racine, depot, home = monter(t, dans_gardienne=False)
        code, out = lancer(depot, racine, home, Simu())
        m = racine / "gardienne" / "modele"
        verifie("clone ailleurs : copié puis installé", code == 0 and (m / "skiller/SKILL.md").exists()
                and "<GARDIENNE>" in (depot / "commun/CLAUDE-commun.md").read_text(encoding="utf-8")
                and "<GARDIENNE>" not in (m / "commun/CLAUDE-commun.md").read_text(encoding="utf-8"), out)
        # 8 bis. Relance depuis le clone alors que modele/ est rempli : arrêt.
        code, out = lancer(depot, racine, home, Simu())
        verifie("clone ailleurs, modele/ déjà rempli : arrêt", code == 1 and "n'est pas vide" in out, out)

        # 9. Réglages illisibles : non modifiés ; motif large déjà présent : rien ajouté.
        t = T / "reglages"
        racine, depot, home = monter(t)
        (home / ".claude").mkdir()
        f = home / ".claude" / "settings.json"
        f.write_text("{ cassé", encoding="utf-8")
        code, out = lancer(depot, racine, home, Simu())
        verifie("réglages illisibles : intacts", code == 0 and f.read_text(encoding="utf-8") == "{ cassé"
                and "illisible" in out, out)
        # v2 : la règle de lecture des adaptations de /clearprob s'ajoute à celle des règles à la demande.
        f.write_text(json.dumps({"permissions": {"allow": ["Read(~/.claude/*.md)", "Read(//**/.claude/clearprob-local.md)"],
                                                 }, "enabledPlugins":
                                 {"context7@context7-marketplace": True}}), encoding="utf-8")
        avant = f.read_bytes()
        simu = Simu()
        code, out = lancer(depot, racine, home, simu)
        verifie("motif large et plugin : rien ajouté", code == 0 and f.read_bytes() == avant
                and "autorisée (Read(~/.claude/*.md))" in out and "plugin activé" in out
                and installer.CONTEXT7 not in simu.commandes, out)

        # 10. Tout refusé : arrêt au remplacement des chemins, rien d'écrit.
        t = T / "refus"
        racine, depot, home = monter(t)
        avant = instantane(t)
        code, out = lancer(depot, racine, home, Simu(oui=False))
        verifie("tout refusé : arrêt sans écriture", code == 1 and instantane(t) == avant
                and "remplacement refusé" in out, out)

        # 11. Autre système que Windows : avertissement, ni winget ni tâches planifiées.
        t = T / "autre"
        racine, depot, home = monter(t)
        simu = Simu(programmes=("claude",), windows=False)
        code, out = lancer(depot, racine, home, simu)
        verifie("autre système : averti, sans winget ni tâches", code == 0 and "non pris en charge" in out
                and not any(c[0] in ("winget", "schtasks") for c in simu.commandes), out)

        # 13. Fichiers de la gardienne : CLAUDE.md existant laissé tel quel, espace du chemin échappé dans l'import.
        t = T / "dossier avec espace"
        racine, depot, home = monter(t)
        g = racine / "gardienne"
        (g / "CLAUDE.md").write_text("# ma gardienne\n", encoding="utf-8")
        simu = Simu()
        code, out = lancer(depot, racine, home, simu)
        local = (g / "CLAUDE.local.md").read_text(encoding="utf-8")
        verifie("gardienne : CLAUDE.md existant intact, import échappé", code == 0
                and (g / "CLAUDE.md").read_text(encoding="utf-8") == "# ma gardienne\n" and "laissé tel quel" in out
                and "Créer le CLAUDE.md et le CLAUDE.local.md de la gardienne (1 fichier(s)) ?" in simu.questions
                and "dossier\\ avec\\ espace" in local and controle_imports_ok(local), out)

        # 14. Gardienne absente de la ligne « Clients : » du bloc : pas d'import ; création refusée → liste finale.
        t = T / "autrenom"
        racine, depot, home = monter(t)
        g = racine / "maison"
        shutil.move(str(racine / "gardienne"), str(g))
        depot = g / "modele"
        code, out = lancer(depot, racine, home, Simu(), gardienne=g)
        verifie("gardienne hors Clients : bloc non importé", code == 0 and "@" not in
                (g / "CLAUDE.local.md").read_text(encoding="utf-8") and "« maison » n'est pas sur sa ligne" in out, out)
        t = T / "refusgardienne"
        racine, depot, home = monter(t)
        code, out = lancer(depot, racine, home, Simu(oui=lambda q: "gardienne (" not in q))
        verifie("gardienne : création refusée, rappelée à la fin", code == 0 and not (racine / "gardienne" / "CLAUDE.md").exists()
                and "Créer le CLAUDE.md et le CLAUDE.local.md de la gardienne dans" in out.split("À faire à la main")[1], out)

        # 12. Questions : sans --racine ni --gardienne, les deux sont demandés (défauts tirés du dépôt).
        t = T / "questions"
        racine, depot, home = monter(t)
        simu = Simu()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = installer.main(["--depot", str(depot), "--home", str(home), "--essai"], simu)
        verifie("questions : racine et gardienne demandées", code == 0 and len(simu.questions) == 2
                and f"Gardienne : {racine.resolve() / 'gardienne'}" in out.getvalue(), out.getvalue())
        verifie("essai : commit montré, aucun refus dans la liste finale", "ESSAI  Enregistrer" in out.getvalue()
                and "Lancer de temps en temps" not in out.getvalue() and "Context7 (facultatif" not in
                out.getvalue().split("À faire à la main")[1], out.getvalue())


def cas_v2():
    """Ajouts de la v2 : accueil (configuration, --oui, --sans, --seulement, anciennes règles gardées actives)."""
    with tempfile.TemporaryDirectory() as tmp:
        T = Path(tmp)

        # 15. --oui : aucune question ; chemins lus dans la configuration ; <ATELIER> remplacé ; accueil/ intact ;
        # étapes marquées dans la configuration.
        t = T / "oui"
        racine, depot, home = monter(t)
        (depot / "accueil" / "modeles" / "gardienne").mkdir(parents=True)
        (depot / "accueil" / "ACCUEIL.md").write_text("<RACINE> = racine\n", encoding="utf-8")
        (depot / "outils").mkdir()
        (depot / "outils" / "MODE.md").write_text("<ATELIER>/aiguilleur\n", encoding="utf-8")
        cfgf = home / ".la-gardienne" / "installation.json"
        cfgf.parent.mkdir()
        cfgf.write_text(json.dumps({"mode": "neuf", "racine": str(racine), "gardienne": str(racine / "gardienne"),
                                    "atelier": str(racine / "atelier")}), encoding="utf-8")
        simu = Simu(oui=False)
        args = ["--depot", str(depot), "--home", str(home), "--oui"]
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = installer.main(args, simu)
        out = out.getvalue()
        cfg = json.loads(cfgf.read_text(encoding="utf-8"))
        verifie("--oui : aucune question, configuration lue", code == 0 and not simu.questions
                and "lus dans la configuration" in out and (racine / "CLAUDE.md").exists(), out)
        verifie("<ATELIER> remplacé, accueil/ laissé générique",
                (depot / "outils/MODE.md").read_text(encoding="utf-8") == f"{(racine / 'atelier').as_posix()}/aiguilleur\n"
                and (depot / "accueil/ACCUEIL.md").read_text(encoding="utf-8") == "<RACINE> = racine\n", out)
        verifie("modèles d'accueil : la gardienne est créée par accueil.py", not (racine / "gardienne" / "CLAUDE.md").exists()
                and "accueil.py\" sections" in out, out)
        verifie("étapes marquées : règles et évaluation", cfg["etapes"]["regles"]["statut"] == "fait"
                and cfg["etapes"]["evaluation"]["statut"] == "fait", json.dumps(cfg))

        # 16. --sans taches : tâches refusées ; puis --seulement taches : seules les tâches, étape marquée.
        t = T / "sans"
        racine, depot, home = monter(t)
        cfgf = home / ".la-gardienne" / "installation.json"
        cfgf.parent.mkdir()
        cfgf.write_text(json.dumps({"racine": str(racine), "gardienne": str(racine / "gardienne")}), encoding="utf-8")
        simu = Simu()
        code, out = lancer(depot, racine, home, simu, "--oui", "--sans", "taches", "--sans", "context7")
        cfg = json.loads(cfgf.read_text(encoding="utf-8"))
        verifie("--sans : actions refusées et rappelées", code == 0
                and not any(c[:2] == ["schtasks", "/create"] or c[:3] == ["claude", "mcp", "add"] for c in simu.commandes)
                and "REFUS  Créer la tâche planifiée" in out and "evaluation" not in cfg["etapes"], out)
        simu = Simu()
        avant = instantane(home / ".claude")
        code, out = lancer(depot, racine, home, simu, "--oui", "--seulement", "taches")
        cfg = json.loads(cfgf.read_text(encoding="utf-8"))
        verifie("--seulement taches : tâches seules", code == 0 and instantane(home / ".claude") == avant
                and [c[3] for c in simu.commandes if c[:2] == ["schtasks", "/create"]] == list(TOUTES_TACHES)
                and cfg["etapes"]["evaluation"]["statut"] == "fait" and "bilan tous les 15 jours" in out
                and "Remplacer les chemins" not in out, out)

        # 17. Environnement déjà utilisé : ancien global et ancien commun gardés actifs dans les dossiers de règles
        # chargés par Claude Code ; le global et le commun installés restent identiques à leur source.
        t = T / "ancien env"
        racine, depot, home = monter(t)
        (home / ".claude").mkdir()
        (home / ".claude" / "CLAUDE.md").write_text("# mes règles\n- règle perso\n@notes/perso.md\n", encoding="utf-8")
        racine.mkdir(exist_ok=True)
        (racine / "CLAUDE.md").write_text("# commun perso\n", encoding="utf-8")
        cfgf = home / ".la-gardienne" / "installation.json"
        cfgf.parent.mkdir()
        cfgf.write_text(json.dumps({"mode": "existant", "racine": str(racine),
                                    "gardienne": str(racine / "gardienne")}), encoding="utf-8")
        code, out = lancer(depot, racine, home, Simu(), "--oui")
        g_txt = (home / ".claude" / "CLAUDE.md").read_text(encoding="utf-8")
        c_txt = (racine / "CLAUDE.md").read_text(encoding="utf-8")
        ancien_g = home / ".claude" / "rules" / "anciennes-regles-globales.md"
        ancien_c = racine / ".claude" / "rules" / "anciennes-regles-communes.md"
        cfg = json.loads(cfgf.read_text(encoding="utf-8"))
        a_txt = ancien_g.read_text(encoding="utf-8") if ancien_g.exists() else ""
        verifie("ancien global : dans ~/.claude/rules, en-tête temporaire, import relatif rendu absolu ; global = source",
                code == 0 and g_txt == "# global\n" and a_txt.startswith("# Anciennes règles globales : temporaire, "
                "retiré par la gardienne à la fin de la régularisation")
                and "- règle perso\n" in a_txt
                and installer.ligne_import(home / ".claude" / "notes" / "perso.md") in a_txt
                and "\n@notes/perso.md" not in a_txt
                and len(list((racine / "gardienne" / "sauvegardes").rglob("CLAUDE.md"))) == 2, out + a_txt)
        verifie("ancien commun : dans <racine>/.claude/rules ; commun = source ; configuration notée",
                c_txt == "# commun <GARDIENNE>\n".replace("<GARDIENNE>", (racine / "gardienne").as_posix())
                and ancien_c.read_text(encoding="utf-8").endswith("\n\n# commun perso\n")
                and sorted(x["fichier"] for x in cfg["anciennes_regles"]) == sorted([str(ancien_g), str(ancien_c)]),
                out + c_txt)
        avant = instantane(home), instantane(racine / "gardienne" / "sauvegardes")
        simu = Simu(taches=TOUTES_TACHES, statut_git="")
        code, out = lancer(depot, racine, home, simu, "--oui")
        verifie("relance : rien de refait", code == 0 and avant == (instantane(home),
                instantane(racine / "gardienne" / "sauvegardes")) and "déjà à jour" in out, out)
        # Source du global changée : nouveau global copié, anciennes règles inchangées (pas recopiées comme « ancien »).
        (depot / "comportement-general" / "CLAUDE-global.md").write_text("# global v2\n", encoding="utf-8")
        code, out = lancer(depot, racine, home, Simu(taches=TOUTES_TACHES), "--oui")
        g2 = (home / ".claude" / "CLAUDE.md").read_text(encoding="utf-8")
        verifie("source changée : global remplacé, anciennes règles inchangées", code == 0 and g2 == "# global v2\n"
                and ancien_g.read_text(encoding="utf-8") == a_txt
                and len(list((home / ".claude" / "rules").iterdir())) == 1, out)
        # Mode neuf, ancien global présent, import refusé (--sans ancien) : remplacé, rappel dans la liste finale.
        t = T / "ancienrefus"
        racine, depot, home = monter(t)
        (home / ".claude").mkdir()
        (home / ".claude" / "CLAUDE.md").write_text("# vieux\n", encoding="utf-8")
        code, out = lancer(depot, racine, home, Simu(), "--oui", "--garder-ancien", "--sans", "ancien")
        verifie("import refusé : remplacé et rappelé", code == 0
                and (home / ".claude" / "CLAUDE.md").read_text(encoding="utf-8") == "# global\n"
                and not (home / ".claude" / "rules").exists()
                and "Anciennes règles remplacées" in out.split("À faire à la main")[1], out)

        # 18. Pas de terminal pour répondre : chaque question vaut refus, sans plantage.
        import builtins
        s = installer.Systeme()
        vrai_input = builtins.input

        def eof(*_):
            raise EOFError
        builtins.input = eof
        try:
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                r1, r2 = s.confirmer("Faire ?"), s.demander("Chemin", "D")
        finally:
            builtins.input = vrai_input
        verifie("sans terminal : refus et valeur par défaut", r1 is False and r2 == "D" and "--oui" in buf.getvalue())

        # 19. Imports des anciennes règles rendus absolus : relatifs seulement, hors code, CRLF toléré.
        d = Path("C:/x y/.claude")
        texte = ("- voir @regles/a.md, puis @../b\\ c.md.\n@~/.claude/z.md\n@C:/abs.md\n@nom\n"
                 "`@code/x.md`\n```\n@bloc/y.md\n```\n- collé mot@dossier/x\r\n@rr/r.md\r\n")
        res = installer.imports_absolus(texte, d)
        attendu_a = installer.ligne_import(Path(os.path.normpath(d / "regles/a.md")))
        attendu_b = installer.ligne_import(Path(os.path.normpath(d / "../b c.md")))
        verifie("imports relatifs rendus absolus (ponctuation gardée), le reste inchangé",
                f"voir {attendu_a}, puis {attendu_b}.\n" in res and "\n@~/.claude/z.md\n@C:/abs.md\n@nom\n" in res
                and "`@code/x.md`" in res and "\n@bloc/y.md\n" in res and "mot@dossier/x" in res
                and installer.ligne_import(Path(os.path.normpath(d / "rr/r.md"))) + "\r\n" in res, res)
        verifie("options d'essai : vides pour le vrai dossier personnel, sinon fichiers du dossier simulé",
                installer.args_controle(Path.home()) == [] and installer.args_registre(Path.home()) == []
                and installer.args_registre(T) == ["--claude-json", str(T / installer.APPROBATIONS)]
                and installer.args_controle(T)[-2:] == ["--sessions-dir", str(T / "AppData" / "Local" / "Claude-Data")])
        h = T / "h"
        inst = installer.Installateur(T, h / "Claude Code", h / "Claude Code" / "gardienne", h, True, Simu())
        inst2 = installer.Installateur(T, Path("D:/Travail/IA"), Path("D:/Travail/IA/gardienne"), h, True, Simu())
        verifie("motif de lecture des adaptations de /clearprob (~/ ou //lecteur)",
                inst.motif_clearprob() == "~/Claude Code/*/.claude/clearprob-local.md"
                and inst2.motif_clearprob() == "//d/Travail/IA/*/.claude/clearprob-local.md",
                inst.motif_clearprob() + " " + inst2.motif_clearprob())


def cas_corrections():
    """Constats de la revue : --sans respecté en essai, liste « À faire » sans doublon, registre généré et commité."""
    with tempfile.TemporaryDirectory() as tmp:
        T = Path(tmp)
        racine, depot, home = monter(T / "a")
        code, out = lancer(depot, racine, home, Simu(), "--essai", "--sans", "taches")
        verifie("essai --sans taches : tâches montrées refusées, jamais proposées", code == 0
                and "REFUS  Créer la tâche planifiée" in out and "ESSAI  Créer la tâche planifiée" not in out, out)
        code, out = lancer(depot, racine, home, Simu(oui=False), "--oui", "--sans", "taches", "--sans", "commit")
        fin = out.split("À faire à la main")[1]
        verifie("tâches refusées : rappel du relevé une seule fois", code == 0
                and fin.count("releve_observations.py") == 1, fin)
        verifie("À faire : approbation seulement pour un import hors du dossier, pas pour la gardienne, première "
                "configuration du terminal annoncée", "sort de son dossier" in fin and "pas la gardienne" in fin
                and "configuration de Claude Code" in fin, fin)
        (depot / "generer_registre.py").write_text("# faux\n", encoding="utf-8")
        (depot / "REGISTRE.md").write_text("# registre\n", encoding="utf-8")
        simu = Simu(statut_git="?? REGISTRE.md\n")
        code, out = lancer(depot, racine, home, simu, "--oui", "--sans", "taches")
        gen = [c for c in simu.commandes if len(c) > 1 and str(c[1]).endswith("generer_registre.py")]
        verifie("registre : generer_registre.py lancé (approbations du dossier personnel simulé), REGISTRE.md ajouté "
                "puis commit", code == 0 and gen and gen[0][-2:] == ["--claude-json", str(home / installer.APPROBATIONS)]
                and ["git", "-C", str(depot), "add", "--", "REGISTRE.md"] in simu.commandes
                and any("commit" in c for c in simu.commandes), out)
        code, out = lancer(depot, racine, home, Simu(), "--essai", "--sans", "registre")
        verifie("--sans registre : refus montré", "REFUS  Générer l'état des sections" in out, out)


def cas_mesure():
    """Système d'estimation : autorisations d'estimer.py et contrôle quotidien de l'outil de mesure (étape mesure)."""
    with tempfile.TemporaryDirectory() as tmp:
        T = Path(tmp)
        racine, depot, home = monter(T / "a")
        g = racine / "gardienne"
        # sans les outils dans le dépôt : ni autorisation d'estimer.py, ni tâche de contrôle
        simu = Simu()
        code, out = lancer(depot, racine, home, simu, "--oui", "--sans", "taches")
        verifie("mesure : rien proposé si le dépôt n'a pas les outils", code == 0 and "estimer.py" not in out
                and TACHE not in out, out)
        for f in ("estimer.py", "verifier_mesurer.py", "mesurer.py"):
            (depot / f).write_text("# faux\n", encoding="utf-8")
        (home / ".claude" / "settings.json").unlink()
        simu = Simu()
        code, out = lancer(depot, racine, home, simu, "--oui", "--sans", "taches")
        allow = json.loads((home / ".claude" / "settings.json").read_text(encoding="utf-8"))["permissions"]["allow"]
        script = depot / "estimer.py"
        attendues = ["Read(~/" + script.relative_to(home).as_posix() + ")" if str(script).startswith(str(home))
                     else "Read(//" + script.as_posix()[0].lower() + script.as_posix()[2:] + ")",
                     f'Bash(python "{script}":*)', f'PowerShell(python "{script}":*)']
        verifie("lecture : estimer.py autorisé (lecture, Bash, PowerShell), avec les autres règles",
                code == 0 and all(a in allow for a in attendues) and "Read(~/.claude/regles-a-la-demande.md)" in allow,
                f"{allow}\n{out}")
        creees = [c for c in simu.commandes if c[:2] == ["schtasks", "/create"]]
        cmd = (g / "taches" / "controle-mesurer.cmd").read_text(encoding="utf-8")
        verifie("mesure : tâche quotidienne à 9 h, verifier_mesurer.py --quotidien, sortie à part",
                [c[3] for c in creees] == [TACHE] and creees[0][-4:] == ["/sc", "daily", "/st", "09:00"]
                and f'"{depot / "verifier_mesurer.py"}" --quotidien' in cmd and "controle-mesurer.txt" in cmd, out)
        # deuxième passage : tout déjà en place, rien redemandé
        simu = Simu(taches=(TACHE,), statut_git="")
        code, out = lancer(depot, racine, home, simu, "--oui", "--sans", "taches")
        verifie("mesure : déjà en place, rien redemandé", code == 0 and "« La gardienne - controle mesurer » déjà "
                "présente" in out and not [c for c in simu.commandes if c[:2] == ["schtasks", "/create"]]
                and allow == json.loads((home / ".claude" / "settings.json").read_text(encoding="utf-8"))
                ["permissions"]["allow"], out)
        # refus : rappel du lancement quotidien à la main ; essai : montré, rien fait
        code, out = lancer(depot, racine, home, Simu(), "--oui", "--sans", "taches", "--sans", "mesure")
        fin = out.split("À faire à la main")[1]
        verifie("--sans mesure : refus montré, lancement quotidien à la main rappelé", code == 0
                and "REFUS  Créer la tâche planifiée « La gardienne - controle mesurer »" in out
                and "verifier_mesurer.py\" --quotidien" in fin, out)
        simu = Simu()
        code, out = lancer(depot, racine, home, simu, "--essai", "--seulement", "mesure")
        verifie("--seulement mesure --essai : seule cette tâche montrée, rien créé", code == 0
                and "ESSAI  Créer la tâche planifiée « La gardienne - controle mesurer »" in out
                and "releve" not in out and not [c for c in simu.commandes if c[:2] == ["schtasks", "/create"]], out)
        simu = Simu(windows=False)
        code, out = lancer(depot, racine, home, simu, "--oui", "--seulement", "mesure")
        verifie("mesure hors Windows : lancement quotidien à la main (cron) rappelé", code == 0
                and "--quotidien" in out.split("À faire à la main")[1], out)
        # étape marquée dans la configuration de l'accueil
        conf = home / installer.CONFIG_DEFAUT
        conf.parent.mkdir(parents=True, exist_ok=True)
        conf.write_text(json.dumps({"racine": str(racine), "gardienne": str(g), "etapes": {}}), encoding="utf-8")
        code, out = lancer(depot, racine, home, Simu(), "--oui", "--seulement", "mesure")
        etapes = json.loads(conf.read_text(encoding="utf-8"))["etapes"]
        verifie("--seulement mesure : étape « mesure » marquée faite, seule", code == 0
                and etapes.get("mesure", {}).get("statut") == "fait" and "evaluation" not in etapes, out)


TACHE = installer.TACHE_MESURE[0]


def cas_ajout():
    """Programme d'ajout automatique de règles (étape « ajout », facultative) : réglage hooks et contrôle quotidien."""
    tache = installer.TACHE_AJOUT[0]
    with tempfile.TemporaryDirectory() as tmp:
        T = Path(tmp)
        racine, depot, home = monter(T / "a")
        g = racine / "gardienne"
        reglages = home / ".claude" / "settings.json"
        # dépôt sans le programme : rien proposé
        code, out = lancer(depot, racine, home, Simu(), "--oui", "--sans", "taches")
        verifie("ajout : rien proposé si le dépôt n'a pas le programme", code == 0 and "ajout automatique" not in out
                and tache not in out, out)
        for f in ("ajout_contexte.py", "verifier_ajout.py"):
            (depot / f).write_text("# faux\n", encoding="utf-8")
        attendu = {"UserPromptSubmit": [{"hooks": [{"type": "command",
                                                    "command": f'python "{(depot / "ajout_contexte.py").as_posix()}"'}]}]}
        # essai : rien écrit, réglage et tâche montrés
        avant = instantane(T)
        simu = Simu()
        code, out = lancer(depot, racine, home, simu, "--essai", "--seulement", "ajout")
        verifie("ajout --essai : rien écrit, réglage et tâche montrés, ce qu'il ne fait jamais expliqué",
                code == 0 and instantane(T) == avant and "ESSAI  Ajouter à" in out and "clé \"hooks\"" in out
                and f"ESSAI  Créer la tâche planifiée « {tache} »" in out and "ne fait jamais" in out
                and "Arrêt : retirer la clé" in out and not simu.questions
                and not [c for c in simu.commandes if c[:2] == ["schtasks", "/create"]], out)
        # installé : entrée exacte attendue par verifier_ajout.py, autres réglages gardés, sauvegarde, tâche
        avant_reglages = json.loads(reglages.read_text(encoding="utf-8"))
        conf = home / installer.CONFIG_DEFAUT
        conf.parent.mkdir(parents=True, exist_ok=True)
        conf.write_text(json.dumps({"racine": str(racine), "gardienne": str(g), "etapes": {}}), encoding="utf-8")
        simu = Simu()
        code, out = lancer(depot, racine, home, simu, "--oui", "--seulement", "ajout")
        apres = json.loads(reglages.read_text(encoding="utf-8"))
        sauve = list((g / "sauvegardes").rglob("settings.json"))
        creees = [c for c in simu.commandes if c[:2] == ["schtasks", "/create"]]
        cmd = (g / "taches" / "controle-ajout.cmd").read_text(encoding="utf-8")
        verifie("ajout : clé hooks exacte, autres réglages gardés, sauvegarde faite", code == 0
                and apres["hooks"] == attendu and apres["permissions"] == avant_reglages["permissions"]
                and any(json.loads(s.read_text(encoding="utf-8")) == avant_reglages for s in sauve), out)
        verifie("ajout : tâche quotidienne à 9 h, verifier_ajout.py --quotidien, sortie à part",
                [c[3] for c in creees] == [tache] and creees[0][-4:] == ["/sc", "daily", "/st", "09:00"]
                and f'"{depot / "verifier_ajout.py"}" --quotidien' in cmd and "controle-ajout.txt" in cmd, out)
        etapes = json.loads(conf.read_text(encoding="utf-8"))["etapes"]
        verifie("ajout : étape marquée faite, seule", etapes.get("ajout", {}).get("statut") == "fait"
                and "mesure" not in etapes and "regles" not in etapes, etapes)
        # relance : rien refait
        simu = Simu(taches=(tache,))
        contenu = reglages.read_bytes()
        code, out = lancer(depot, racine, home, simu, "--oui", "--seulement", "ajout")
        verifie("ajout : relance, déjà branché et tâche présente, rien refait", code == 0 and "déjà branché" in out
                and f"« {tache} » déjà présente" in out and reglages.read_bytes() == contenu
                and not [c for c in simu.commandes if c[:2] == ["schtasks", "/create"]], out)
        # refus (--sans ajout) : rien écrit, étape notée refusée, rappel dans la liste de fin
        r2, d2, h2 = monter(T / "b")
        for f in ("ajout_contexte.py", "verifier_ajout.py"):
            (d2 / f).write_text("# faux\n", encoding="utf-8")
        conf2 = h2 / installer.CONFIG_DEFAUT
        conf2.parent.mkdir(parents=True, exist_ok=True)
        conf2.write_text(json.dumps({"racine": str(r2), "gardienne": str(r2 / "gardienne"), "etapes": {}}),
                         encoding="utf-8")
        simu = Simu()
        code, out = lancer(d2, r2, h2, simu, "--oui", "--sans", "taches", "--sans", "ajout")
        r2_reglages = json.loads((h2 / ".claude" / "settings.json").read_text(encoding="utf-8"))
        verifie("--sans ajout : refus montré, clé hooks absente, tâche non créée, étape refusée, rappel", code == 0
                and "REFUS  Ajouter à" in out and "hooks" not in r2_reglages
                and not [c for c in simu.commandes if c[:2] == ["schtasks", "/create"] and c[3] == tache]
                and json.loads(conf2.read_text(encoding="utf-8"))["etapes"]["ajout"]["statut"] == "refuse"
                and "--seulement ajout" in out.split("À faire à la main")[1], out)
        # poste avec d'autres réglages hooks : rien ajouté, expliqué, étape refusée
        autres = {"PreToolUse": [{"hooks": [{"type": "command", "command": "python mien.py"}]}]}
        (h2 / ".claude" / "settings.json").write_text(json.dumps({**r2_reglages, "hooks": autres}), encoding="utf-8")
        contenu = (h2 / ".claude" / "settings.json").read_bytes()
        simu = Simu()
        code, out = lancer(d2, r2, h2, simu, "--oui", "--seulement", "ajout")
        verifie("ajout : autres réglages hooks présents → rien ajouté, raison donnée, étape refusée", code == 0
                and (h2 / ".claude" / "settings.json").read_bytes() == contenu and "seul réglage de ce type" in out
                and not [c for c in simu.commandes if c[:2] == ["schtasks", "/create"]]
                and json.loads(conf2.read_text(encoding="utf-8"))["etapes"]["ajout"]["note"].startswith("autres"), out)
        (h2 / ".claude" / "settings.json").write_text(json.dumps(r2_reglages), encoding="utf-8")
        (h2 / ".claude" / "settings.local.json").write_text(json.dumps({"hooks": {}}), encoding="utf-8")
        code, out = lancer(d2, r2, h2, Simu(), "--oui", "--seulement", "ajout")
        verifie("ajout : clé hooks dans settings.local.json → rien ajouté", code == 0 and "settings.local.json" in out
                and "hooks" not in json.loads((h2 / ".claude" / "settings.json").read_text(encoding="utf-8")), out)
        (h2 / ".claude" / "settings.local.json").unlink()
        (h2 / ".claude" / "settings.json").write_text("{pas du json", encoding="utf-8")
        code, out = lancer(d2, r2, h2, Simu(), "--oui", "--seulement", "ajout")
        verifie("ajout : réglages illisibles → non modifiés, signalé", code == 0 and "illisible" in out
                and (h2 / ".claude" / "settings.json").read_text(encoding="utf-8") == "{pas du json", out)
        # hors Windows : réglage posé, contrôle quotidien à lancer à la main
        (h2 / ".claude" / "settings.json").write_text("{}", encoding="utf-8")
        code, out = lancer(d2, r2, h2, Simu(windows=False), "--oui", "--seulement", "ajout")
        verifie("ajout hors Windows : branché, lancement quotidien à la main rappelé", code == 0
                and "hooks" in json.loads((h2 / ".claude" / "settings.json").read_text(encoding="utf-8"))
                and "verifier_ajout.py\" --quotidien" in out.split("À faire à la main")[1], out)


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    cas()
    cas_v2()
    cas_corrections()
    cas_mesure()
    cas_ajout()
    print(f"Total : {sum(resultats)}/{len(resultats)} réussis")
    print("OK" if all(resultats) else "ÉCHECS")
    sys.exit(0 if all(resultats) else 1)
