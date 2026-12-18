"""Cas construits pour restes.py. Usage : python test_restes.py (dossiers temporaires, supprimés à la fin)"""
import subprocess, sys, tempfile
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")  # console Windows hors UTF-8 : accents

SCRIPT = Path(__file__).resolve().parent / "restes.py"
reussis, total = 0, 0


def git(d, *args):
    subprocess.run(["git", "-C", str(d), *args], capture_output=True, check=True)


def arbre(T):
    """la gardienne propre : sources, un fichier vivant, dépôt git modele/ tout enregistré."""
    gd = T / "gardienne"
    m = gd / "modele"
    for sous in ("comportement-general", "commun", "blocs", "historique"):
        (m / sous).mkdir(parents=True)
    (m / "comportement-general" / "CLAUDE-global.md").write_text(
        "- a [G-01] b, voir (G-02) [G-02]\n- c [G-03]\n", encoding="utf-8")
    (m / "comportement-general" / "regles-a-la-demande.md").write_text("- e [G-09]\n", encoding="utf-8")
    (m / "commun" / "CLAUDE-commun.md").write_text("- c [C-01]\n", encoding="utf-8")
    (m / "blocs" / "x.md").write_text("Clients : S1\n- d [B-X-01]\n", encoding="utf-8")
    (m / "outil.py").write_text("", encoding="utf-8")
    (m / "PROTOCOLE.md").write_text(
        "Voir `outil.py`, `commun/CLAUDE-commun.md`, `python outil.py --x`, `*.md`, `<section>/CLAUDE.md`,"
        " `.claude/clearprob-local.md`, `https://exemple.org/a.md`. Règles G-01, [C-01], B-X-01, L-99.\n"
        "```\n`absent-dans-un-bloc-de-code.md`\n```\n", encoding="utf-8")
    (gd / "CLAUDE.md").write_text("Lire `modele/PROTOCOLE.md`.\n", encoding="utf-8")
    git(m, "init", "-q")
    git(m, "config", "user.name", "test")
    git(m, "config", "user.email", "test@local")
    enregistrer(m)
    return gd, m


def enregistrer(m):
    git(m, "add", "-A")
    git(m, "commit", "-q", "-m", "x", "--allow-empty")


def lancer(gd):
    r = subprocess.run([sys.executable, str(SCRIPT), "--racine", str(gd)],
                       capture_output=True, text=True, encoding="utf-8")
    return r.returncode, r.stdout


def cas(nom, preparer, verifier):
    global reussis, total
    total += 1
    with tempfile.TemporaryDirectory() as d:
        gd, m = arbre(Path(d))
        preparer(gd, m)
        code, sortie = lancer(gd)
        ok = verifier(code, sortie)
    reussis += ok
    print(f"{'RÉUSSI' if ok else 'ÉCHOUÉ'} : {nom}")
    if not ok:
        print("   code", code, "\n   " + sortie.replace("\n", "\n   "))


def ajouter(m, rel, texte, commit=True):
    p = m / rel
    p.write_text(p.read_text(encoding="utf-8") + texte if p.exists() else texte, encoding="utf-8")
    if commit:
        enregistrer(m)


cas("dossier propre → code 0",
    lambda gd, m: None,
    lambda c, s: c == 0 and "Résultat : 0 reste(s)" in s)
cas("chemin cassé repéré (relatif et absolu)",
    lambda gd, m: ajouter(m, "MODULE-TYPE.md", f"Voir `retire/ancien.md` et `{gd / 'absent.md'}`.\n"),
    lambda c, s: c == 1 and "modele/MODULE-TYPE.md:1 · renvoi cassé · retire/ancien.md" in s
    and "absent.md" in s and "Résultat : 2 reste(s)" in s)
cas("chemin existant ignoré (absolu, relatif au fichier, à modele/, à gardienne/)",
    lambda gd, m: ajouter(m, "comportement-general/MODULE.md",
                          f"`{m / 'outil.py'}` `CLAUDE-global.md` `blocs/x.md` `modele/outil.py` `CLAUDE.md`\n"),
    lambda c, s: c == 0)
cas("nom seul retiré de partout repéré",
    lambda gd, m: ajouter(m, "MODULE-TYPE.md", "Lancer `disparu.py`.\n"),
    lambda c, s: c == 1 and "renvoi cassé · disparu.py" in s)
cas("exception ignorée",
    lambda gd, m: ajouter(m, "MODULE-TYPE.md", "`.claude/modules/` `briefs/commun.md` `journal.log`\n"),
    lambda c, s: c == 0)
cas("identifiant défini ignoré (même au milieu d'une ligne des sources)",
    lambda gd, m: ajouter(m, "MODULE-TYPE.md", "Voir G-02, G-03 et [G-09].\n"),
    lambda c, s: c == 0)
cas("identifiant retiré repéré",
    lambda gd, m: ajouter(m, "MODULE-TYPE.md", "Voir G-07, [C-05] et B-X-09 ; L-42 local ignoré.\n"),
    lambda c, s: c == 1 and "MODULE-TYPE.md:1 · identifiant retiré · G-07" in s
    and "identifiant retiré · C-05" in s and "identifiant retiré · B-X-09" in s
    and "L-42" not in s and "Résultat : 3 reste(s)" in s)
cas("identifiant et chemin cités dans un fichier exclu ignorés",
    lambda gd, m: (ajouter(m, "historique/vieux.md", "G-07 `retire/ancien.md`\n", commit=False),
                   ajouter(m, "suivi.md", "G-07 `retire/ancien.md`\n", commit=False),
                   ajouter(m, "ETAT.md", "G-07\n")),
    lambda c, s: c == 0)
cas("fichier non enregistré repéré (modifié et non suivi)",
    lambda gd, m: (ajouter(m, "PROTOCOLE.md", "ajout\n", commit=False),
                   ajouter(m, "nouveau.txt", "x\n", commit=False)),
    lambda c, s: c == 1 and "modele/PROTOCOLE.md · non enregistré · modifié" in s
    and "modele/nouveau.txt · non enregistré · non suivi" in s)
cas("fichier vivant hors modele/ (CLAUDE.local.md) contrôlé",
    lambda gd, m: (gd / "CLAUDE.local.md").write_text("- r (G-99) [L-01]\n", encoding="utf-8"),
    lambda c, s: c == 1 and "CLAUDE.local.md:1 · identifiant retiré · G-99" in s)

total += 1
with tempfile.TemporaryDirectory() as d:
    gd, m = arbre(Path(d))
    r2 = subprocess.run([sys.executable, str(SCRIPT), "--gardienne", str(gd)], capture_output=True, text=True,
                        encoding="utf-8")
    ok = r2.returncode == 0 and "Résultat : 0 reste(s)" in r2.stdout
reussis += ok
print(f"{'RÉUSSI' if ok else 'ÉCHOUÉ'} : --gardienne (nouveau nom de --racine) accepté")
cas("squelette : fichiers créés après coup (releve.txt, anciennes-regles-globales.md…) non signalés",
    lambda gd, m: ajouter(m, "PROTOCOLE.md", "Sorties `releve.txt`, `controle.txt` ; anciennes règles "
                          "`~/.claude/rules/anciennes-regles-globales.md`, `C:/x/.claude/rules/anciennes-regles-communes.md` ; "
                          "archives `historique/` ; les `.md`.\n"),
    lambda c, s: c == 0 and "Résultat : 0 reste(s)" in s)
print(f"Total : {reussis}/{total} réussis")
sys.exit(0 if reussis == total else 1)
