"""Installe La gardienne (Windows) : chemins des règles, fichiers de règles et skills, CLAUDE.md et CLAUDE.local.md de
la gardienne, réglage de lecture, dépendances, tâches planifiées.

Usage, depuis le dossier du dépôt cloné :
  python installer.py            installation guidée : une confirmation avant chaque écriture ou installation
  python installer.py --essai    montre tout ce qui serait fait, sans rien écrire ni installer
Options : --racine DIR (dossier des sections)  --gardienne DIR (dossier de la gardienne, dans la racine)
          --home DIR (dossier personnel ; pour les tests)
Sans --racine ni --gardienne, les deux sont demandés (défaut : tiré de l'emplacement du dépôt) ; avec --racine
seule, la gardienne est <racine>/gardienne (ou le nom du dossier parent du dépôt s'il s'appelle modele).
Tout fichier existant remplacé est d'abord sauvegardé dans <gardienne>/sauvegardes/<date-heure>/.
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
# --source winget : évite la source msstore, qui échoue sur une machine neuve (erreur de certificat 0x8a15005e).
# --accept-*-agreements : winget lancé par ce script n'affiche pas ses questions ; sur une machine neuve, il
# attendrait sans fin l'acceptation de ses conditions. L'accord de l'utilisateur est demandé juste avant.
WINGET_GIT = ["winget", "install", "--id", "Git.Git", "-e", "--source", "winget",
              "--accept-source-agreements", "--accept-package-agreements"]
WINGET_PYTHON = "winget install --id Python.Python.3.13 -e --source winget"
WINGET_CLAUDE = "winget install --id Anthropic.ClaudeCode -e --source winget"
AIDE_CLAUDE = ("Commande `claude` introuvable. Elle sert à approuver les imports externes, à ajouter Context7 et aux "
               "tests en session neuve. Pour l'ajouter, dans PowerShell : `irm https://claude.ai/install.ps1 | iex` "
               f"(ou `{WINGET_CLAUDE}`), puis rouvrir le terminal et relancer ce script.")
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
        r = input(f"{question} [{defaut}] : ").strip().strip('"')
        return r or defaut

    def confirmer(self, question):
        return input(f"{question} (o/N) : ").strip().lower() in ("o", "oui", "y", "yes")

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
    def __init__(self, depot, racine, gardienne, home, essai, sys_):
        self.depot, self.racine, self.gardienne, self.home = Path(depot), Path(racine), Path(gardienne), Path(home)
        self.modele = self.gardienne / "modele"
        self.essai, self.s = essai, sys_
        self.horodatage = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        self.textes = {}  # fichier du dépôt -> texte après remplacement des chemins (sert aux copies)
        self.manuel = []  # étapes laissées à l'utilisateur, rappelées à la fin
        self.claude = None
        self.a_changer = False  # chemins remplacés dans le dépôt (commit à proposer)

    # --- sorties et actions -------------------------------------------------------------------------
    def dire(self, statut, texte):
        print(f"{statut:<6} {texte}")

    def refuse(self, etape):
        """Action refusée : l'étape va à la liste « À faire à la main » (pas en essai, où rien n'est refusé)."""
        if not self.essai:
            self.manuel.append(etape)

    def accord(self, action):
        """En essai : montre l'action et répond non. Sinon : demande une confirmation."""
        if self.essai:
            self.dire("ESSAI", f"{action} (rien n'est fait)")
            return False
        return self.s.confirmer(action + " ?")

    def ecrire(self, cible, texte):
        cible.parent.mkdir(parents=True, exist_ok=True)
        cible.write_bytes(texte.encode("utf-8"))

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
        if self.accord(f"Copier le dépôt dans {self.modele}"):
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
            if self.accord("Installer git avec `" + " ".join(WINGET_GIT) + "`"):
                code, sortie = self.s.lancer(WINGET_GIT)
                self.dire("FAIT" if code == 0 else "ÉCHEC", "installation de git" + ("" if code == 0 else " : " + sortie.strip()[-200:]))
                if code == 0:
                    self.manuel.append("Rouvrir le terminal pour que git soit trouvé.")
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
        donnees = self.s.env("LOCALAPPDATA")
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
            if not f.is_file() or f.suffix not in (".md", ".txt") or rel in NON_REMPLACES or rel.startswith(".git/"):
                continue
            texte = f.read_bytes().decode("utf-8")
            nouveau = texte.replace("<RACINE>", racine).replace("<GARDIENNE>", gardienne)
            if rel in FICHES:
                nouveau = nouveau.replace("(déployée le JJ/MM/AAAA)", f"(déployée le {aujourdhui})")
            self.textes[rel] = nouveau
            if nouveau != texte:
                changes[rel] = nouveau
        self.a_changer = bool(changes)
        if not changes:
            self.dire("OK", "chemins des règles déjà remplacés")
            return
        self.dire("INFO", f"<RACINE> → {racine} ; <GARDIENNE> → {gardienne} ; date des fiches → {aujourdhui}")
        for rel in changes:
            self.dire("", f"  {rel}")
        if self.accord(f"Remplacer les chemins dans ces {len(changes)} fichier(s) du dépôt"):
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
            if cible.exists() and cible.read_bytes() == texte.encode("utf-8"):
                self.dire("OK", f"{cible} déjà à jour")
                continue
            etat = "remplacé, après sauvegarde" if cible.exists() else "créé"
            self.dire("", f"  {src} → {cible} ({etat})")
            a_faire.append((cible, base, rel, texte))
        if not a_faire:
            return
        if self.accord(f"Copier ces {len(a_faire)} fichier(s) de règles et de skills"):
            for cible, base, rel, texte in a_faire:
                if cible.exists():
                    self.dire("SAUVE", f"{cible} → {self.sauvegarder(cible, base, rel)}")
                self.ecrire(cible, texte)
            self.dire("FAIT", f"{len(a_faire)} fichier(s) copiés ; /clearprob et /skiller disponibles dans les "
                              "nouvelles sessions")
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
            local += "@" + str(self.modele / "blocs" / BLOC_GARDIENNE).replace(" ", "\\ ") + "\n"
        else:
            self.dire("INFO", f"bloc {BLOC_GARDIENNE} non importé : « {self.gardienne.name} » n'est pas sur sa "
                              "ligne « Clients : »")
        return {"CLAUDE.md": role, "CLAUDE.local.md": local}

    def creer_gardienne(self):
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
        if self.accord(f"Créer le CLAUDE.md et le CLAUDE.local.md de la gardienne ({len(a_faire)} fichier(s))"):
            for cible, texte in a_faire.items():
                self.ecrire(cible, texte)
            self.dire("FAIT", f"{len(a_faire)} fichier(s) de la gardienne créés")
        else:
            self.refuse(f"Créer le CLAUDE.md et le CLAUDE.local.md de la gardienne dans {self.gardienne} "
                        "(README, Installation à la main, étape 8).")

    def regler_lecture(self):
        f = self.home / ".claude" / "settings.json"
        try:
            reglages = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
            if not isinstance(reglages, dict):
                raise ValueError("pas un objet JSON")
        except (OSError, ValueError) as e:
            self.dire("ÉCART", f"{f} illisible ({e}) : non modifié")
            self.manuel.append(f"Ajouter \"Read({LECTURE})\" à permissions.allow dans {f}.")
            return
        allow = reglages.get("permissions", {}).get("allow", [])
        for r in allow if isinstance(allow, list) else []:
            m = re.fullmatch(r"Read\((.+)\)", r) if isinstance(r, str) else None
            if r == "Read" or (m and fnmatch.fnmatch(LECTURE, m.group(1).replace("\\", "/"))):
                self.dire("OK", f"lecture des règles à la demande autorisée ({r})")
                return
        if self.accord(f"Ajouter \"Read({LECTURE})\" à permissions.allow de {f}"):
            if f.exists():
                self.dire("SAUVE", f"{f} → {self.sauvegarder(f, 'home', '.claude/settings.json')}")
            reglages.setdefault("permissions", {}).setdefault("allow", []).append(f"Read({LECTURE})")
            self.ecrire(f, json.dumps(reglages, ensure_ascii=False, indent=2) + "\n")
            self.dire("FAIT", "lecture des règles à la demande autorisée")
        else:
            self.refuse(f"Ajouter \"Read({LECTURE})\" à permissions.allow dans {f} : sans cela, les renvois "
                               "« À la demande » du global sont refusés.")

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
        if self.accord("Ajouter Context7 : `" + " ".join(CONTEXT7) + "`"):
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
        for nom, fichier, args, sortie, planif in TACHES:
            if self.s.lancer(["schtasks", "/query", "/tn", nom])[0] == 0:
                self.dire("OK", f"tâche planifiée « {nom} » déjà présente")
                continue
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
            if self.accord(f"Créer la tâche planifiée « {nom} » (script {cmd})"):
                self.ecrire(cmd, contenu)
                code, out = self.s.lancer(["schtasks", "/create", "/tn", nom, "/tr", f'"{cmd}"', *planif])
                self.dire("FAIT" if code == 0 else "ÉCHEC", f"tâche « {nom} »" + ("" if code == 0 else " : " + out.strip()[-200:]))
            else:
                self.refuse(f"Lancer de temps en temps : python \"{script}\" {' '.join(args[1:])}".rstrip())

    def committer(self):
        if not ((self.depot / ".git").exists() and self.s.trouver("git")):  # depot = modele, sauf en essai avant copie
            self.manuel.append(f"Dans {self.modele} : `git init`, puis un premier commit (publier_module.py commite "
                               "à chaque publication).")
            return
        if not self.essai:
            code, sortie = self.s.lancer(["git", "-C", str(self.modele), "status", "--porcelain",
                                          "--untracked-files=no"])
            if code != 0 or not sortie.strip():
                return
        elif not self.a_changer:
            return
        if self.accord("Enregistrer les chemins remplacés dans l'historique git de la gardienne (commit)"):
            code, out = self.s.lancer(["git", "-C", str(self.modele), "-c", "user.name=La gardienne",
                                       "-c", "user.email=gardienne@local", "commit", "-a", "-m",
                                       "Installation : chemins et date des fiches"])
            self.dire("FAIT" if code == 0 else "ÉCHEC", "commit" + ("" if code == 0 else " : " + out.strip()[-200:]))

    def lancer(self):
        print(f"Installation de La gardienne{' — ESSAI : rien ne sera écrit ni installé' if self.essai else ''}")
        print(f"Racine : {self.racine}\nGardienne : {self.gardienne}\nDossier personnel : {self.home}\n")
        if not self.s.windows():
            self.dire("INFO", "système autre que Windows : non pris en charge ; winget et tâches planifiées ignorés.")
        self.verifier_python()
        self.verifier_dossiers()
        self.verifier_logiciels()
        self.remplacer_chemins()
        self.copier_regles()
        self.creer_gardienne()
        self.regler_lecture()
        self.installer_context7()
        self.planifier()
        self.committer()
        self.manuel += [
            f"Ouvrir une session Claude Code dans {self.gardienne} : c'est la gardienne (ses droits d'écriture : "
            ".claude/settings.local.json de ce dossier).",
            "Remplir client/sessions.txt avec l'id de chaque session de section.",
            "Pour chaque section qui importe un bloc : `claude` dans son dossier, « Yes, allow external imports », `/exit`.",
            f"Vérifier : python \"{self.modele / 'client' / 'controle.py'}\" --toutes",
        ]
        print("\nÀ faire à la main :")
        for i, m in enumerate(self.manuel, 1):
            print(f"{i}. {m}")
        print("\nEssai terminé : rien n'a été écrit ni installé." if self.essai else "\nInstallation terminée.")
        return 0


def main(argv=None, sys_=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(description="Installe La gardienne (Windows).")
    p.add_argument("--essai", action="store_true", help="montre tout sans rien écrire ni installer")
    p.add_argument("--racine", help="dossier qui contient toutes les sections")
    p.add_argument("--gardienne", help="dossier de la gardienne, directement dans la racine")
    p.add_argument("--home", default=str(Path.home()), help="dossier personnel (tests)")
    p.add_argument("--depot", default=str(ICI), help=argparse.SUPPRESS)
    a = p.parse_args(argv)
    s = sys_ or Systeme()
    depot = Path(a.depot).resolve()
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
    try:
        return Installateur(depot, racine, gardienne, Path(a.home), a.essai, s).lancer()
    except Arret as e:
        print(f"ARRÊT  {e}\nL'installation s'arrête ici ; les étapes marquées FAIT plus haut restent faites.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
