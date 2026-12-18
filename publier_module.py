"""Publie un module après modification de sa source (étapes mécaniques du protocole).

Usage : python publier_module.py <global|commun|clearprob> -m "raison du changement" [--version v2.4]
                                 [--dry-run] [--sans-commit] [--sans-controle] [--depasser-budget]
                                 [--modele DIR] [--home DIR] [--racine DIR]
Étapes, dans l'ordre (arrêt au premier échec) :
 0. budget (global seulement) : mots de la source chargée en permanence (blancs et espaces insécables) ; au-delà du
    plafond de BUDGETS, refus avant toute écriture, sauf --depasser-budget (décision de l'utilisateur) ;
 1. --version : écrit la version dans l'en-tête de la source (global : « Module comportement-general vX » ;
    clearprob : « Skill utilisateur vX ») et dans la ligne « - Version : » de MODULE.md (version et première
    date remplacées, date du jour) ;
 2. recopie chaque source vers sa copie chargée, puis vérifie l'identité octet par octet ;
 3. controle.py --toutes, puis generer_registre.py (écart → arrêt, rien de commité) ;
 4. commit git dans modele/ (fichiers du module et REGISTRE.md seulement), message = -m.
Reste à faire à la main : texte validé par l'utilisateur AVANT ce script, ligne d'origine dans suivi.md,
test (jeu de questions ou session neuve), message à l'éventuel bot de suivi des modules (facultatif).
--dry-run : affiche ce qui serait fait, ne modifie rien. Code de sortie 1 en cas d'échec.
Tests : python test_publier.py
"""
import argparse
import filecmp
import pathlib
import re
import shutil
import subprocess
import sys
from datetime import date

MODELE = pathlib.Path(__file__).resolve().parent
HOME = pathlib.Path.home()
APPROBATIONS = ".claude.json"  # approbations des imports : fichier de Claude Code, dans le dossier personnel
RACINE = MODELE.parent.parent  # dossier des sections : <RACINE>/<gardienne>/modele/

# module -> (dossier dans modele/, [(source relative au dossier, copie relative à home ou racine)])
MODULES = {
    "global": ("comportement-general", [("CLAUDE-global.md", ("home", ".claude/CLAUDE.md")),
                                        ("regles-a-la-demande.md", ("home", ".claude/regles-a-la-demande.md"))]),
    "commun": ("commun", [("CLAUDE-commun.md", ("racine", "CLAUDE.md"))]),
    "clearprob": ("clearprob", [("SKILL.md", ("home", ".claude/skills/clearprob/SKILL.md"))]),
}
# module -> (source dont l'en-tête porte la version, texte qui précède le numéro)
EN_TETES = {"global": ("CLAUDE-global.md", "Module comportement-general "),
            "clearprob": ("SKILL.md", "Skill utilisateur ")}
# module -> (source chargée en permanence, plafond en mots) ; plafond = nombre de mots du global d'origine, à relever seulement sur décision de l'utilisateur
BUDGETS = {"global": ("CLAUDE-global.md", 1549)}
VERSION = re.compile(r"v\d+(?:\.\d+)*")
DATE = re.compile(r"\d{2}/\d{2}/\d{4}")


def etape(msg):
    print(f"- {msg}")


def compte_mots(texte):
    """Suites de caractères séparées par des blancs, espaces insécables compris (« mot » = 3 ; `wc -w` en compte moins)."""
    return len(texte.split())


def controle_budget(dossier, module, depasser):
    """Mesure la source chargée en permanence ; au-delà du plafond, refus sauf --depasser-budget."""
    if module not in BUDGETS:
        return True
    fichier, plafond = BUDGETS[module]
    mots = compte_mots((dossier / fichier).read_text(encoding="utf-8"))
    etape(f"budget : {fichier} = {mots} mots (plafond {plafond})")
    if mots <= plafond:
        return True
    if depasser:
        print(f"ATTENTION : budget dépassé de {mots - plafond} mots, accepté par --depasser-budget ; "
              "relever le plafond dans BUDGETS si ce dépassement est voulu.")
        return True
    print(f"ÉCHEC : budget dépassé de {mots - plafond} mots ({mots} > {plafond}) ; rien n'est copié. "
          "Raccourcir la source, ou relancer avec --depasser-budget sur décision de l'utilisateur.")
    return False


def maj_version(dossier, module, version, dry):
    aujourdhui = date.today().strftime("%d/%m/%Y")
    cibles = []
    if module in EN_TETES:
        fichier, debut = EN_TETES[module]
        cibles.append((dossier / fichier, re.compile("(" + re.escape(debut) + r")v\d+(?:\.\d+)*"),
                       lambda m: m.group(1) + version))
    fiche = dossier / "MODULE.md"
    if fiche.exists():
        cibles.append((fiche, None, None))
    for f, motif, repl in cibles:
        texte = f.read_text(encoding="utf-8")
        if motif is not None:
            nouveau, n = motif.subn(repl, texte, count=1)
        else:
            lignes = texte.split("\n")
            n = 0
            for i, l in enumerate(lignes):
                if l.startswith("- Version :"):
                    l = VERSION.sub(version, l, count=1)
                    lignes[i] = DATE.sub(aujourdhui, l, count=1)
                    n = 1
                    break
            nouveau = "\n".join(lignes)
        if n == 0:
            print(f"ÉCHEC : version introuvable dans {f}")
            return False
        etape(f"version {version} → {f.name}")
        if not dry:
            f.write_bytes(nouveau.encode("utf-8"))
    return True


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser()
    p.add_argument("module", choices=sorted(MODULES))
    p.add_argument("-m", "--message", required=True)
    p.add_argument("--version")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--sans-commit", action="store_true")
    p.add_argument("--sans-controle", action="store_true")
    p.add_argument("--depasser-budget", action="store_true")
    p.add_argument("--modele", type=pathlib.Path, default=MODELE)
    p.add_argument("--home", type=pathlib.Path, default=HOME)
    p.add_argument("--racine", type=pathlib.Path, default=RACINE)
    a = p.parse_args(argv)
    if a.version and not VERSION.fullmatch(a.version):
        print(f"ÉCHEC : version mal formée ({a.version}), attendu vX.Y")
        return 1

    nom_dossier, paires = MODULES[a.module]
    dossier = a.modele / nom_dossier
    bases = {"home": a.home, "racine": a.racine}
    print(f"Publication de {a.module}{' (simulation)' if a.dry_run else ''}")

    if not controle_budget(dossier, a.module, a.depasser_budget):
        return 1
    if a.version and not maj_version(dossier, a.module, a.version, a.dry_run):
        return 1

    touches = []
    for src_rel, (base, cible_rel) in paires:
        src, cible = dossier / src_rel, bases[base] / cible_rel
        if not src.exists():
            print(f"ÉCHEC : source absente {src}")
            return 1
        etape(f"copie {src_rel} → {cible}")
        touches.append(src)
        if a.dry_run:
            continue
        cible.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, cible)
        if not filecmp.cmp(src, cible, shallow=False):
            print(f"ÉCHEC : copie différente de la source {cible}")
            return 1
        etape(f"identique : {cible.name}")
    if a.version and (dossier / "MODULE.md").exists():
        touches.append(dossier / "MODULE.md")

    if not a.sans_controle:
        # dossier personnel simulé (--home autre que le vrai) : rien n'est lu du vrai poste
        simule = a.home.resolve() != HOME.resolve()
        approbations = ["--claude-json", str(a.home / APPROBATIONS)] if simule else []
        poste = ["--home", str(a.home), "--sessions-dir", str(a.home / "AppData" / "Local" / "Claude-Data")]
        for cmd in (["client/controle.py", "--toutes", *approbations, *(poste if simule else [])],
                    ["generer_registre.py", *approbations]):
            etape("python " + " ".join(cmd))
            if not a.dry_run:
                r = subprocess.run([sys.executable, str(a.modele / cmd[0]), *cmd[1:]])
                if r.returncode:
                    print(f"ÉCART signalé par {cmd[0]} (voir ci-dessus) ; rien n'est commité.")
                    print("ATTENTION : les copies chargées sont déjà remplacées (ce qui est en service ne correspond plus "
                          "au dernier commit). Corriger l'écart puis relancer ; ou restaurer la source "
                          "(git checkout -- <fichiers>) puis relancer sans --version pour remettre l'ancienne copie.")
                    return 1
        touches.append(a.modele / "REGISTRE.md")

    if not a.sans_commit:
        etape("commit git : " + a.message.splitlines()[0])
        if not a.dry_run:
            fichiers = [str(f.relative_to(a.modele)) for f in touches]
            r = subprocess.run(["git", "-C", str(a.modele), "add", "--", *fichiers])
            r = r.returncode or subprocess.run(["git", "-C", str(a.modele), "-c", "user.name=La gardienne",
                                                 "-c", "user.email=gardienne@local", "commit", "-m", a.message, "--", *fichiers]).returncode
            if r:
                print("ÉCHEC : commit")
                return 1

    print("Reste à faire : ligne d'origine dans suivi.md (si absente), test, message à l'éventuel bot de suivi des modules (facultatif).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
