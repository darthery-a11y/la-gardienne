"""Cas construits pour controle.py. Usage : python test_controle.py (dossier temporaire, supprimé à la fin)"""
import json, subprocess, sys, tempfile
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")  # console Windows hors UTF-8 : accents et flèches

controle = Path(__file__).resolve().parent / "controle.py"
PERMISSION = "Read(~/.claude/regles-a-la-demande.md)"

with tempfile.TemporaryDirectory() as d:
    T = Path(d)
    root = T / "Claude Code"
    modele = root / "gardienne" / "modele"
    home = T / "home"
    for sous in ["comportement-general", "clearprob", "commun", "blocs"]:
        (modele / sous).mkdir(parents=True)
    (modele / "comportement-general" / "CLAUDE-global.md").write_text("global\n", encoding="utf-8")
    (modele / "comportement-general" / "regles-a-la-demande.md").write_text("à la demande\n", encoding="utf-8")
    (modele / "clearprob" / "SKILL.md").write_text("skill\n", encoding="utf-8")
    (modele / "commun" / "CLAUDE-commun.md").write_text("commun\n", encoding="utf-8")
    (modele / "blocs" / "a.md").write_text("# A\nClients : S1, S2 (racine et bots)\n- r [B-A-01]\n", encoding="utf-8")
    (modele / "blocs" / "b.md").write_text("# B\nClients : S1\n- r [B-B-01]\n", encoding="utf-8")
    (modele / "blocs" / "c.md").write_text("# C\nClients : S4/botc\n- r [B-C-01]\n", encoding="utf-8")
    (home / ".claude" / "skills" / "clearprob").mkdir(parents=True)
    (home / ".claude" / "CLAUDE.md").write_text("global\n", encoding="utf-8")
    (home / ".claude" / "regles-a-la-demande.md").write_text("à la demande\n", encoding="utf-8")
    reglages = home / ".claude" / "settings.json"
    reglages.write_text(json.dumps({"permissions": {"allow": ["Bash(ls)", PERMISSION]}}), encoding="utf-8")
    (home / ".claude" / "skills" / "clearprob" / "SKILL.md").write_text("skill\n", encoding="utf-8")
    (root / "CLAUDE.md").write_text("commun\n", encoding="utf-8")

    def imp(nom, echappe=True):
        p = str((modele / "blocs" / nom).resolve()).replace("\\", "/")
        return "@" + (p.replace(" ", "\\ ") if echappe else p)

    def section(nom, local):
        s = root / nom
        s.mkdir()
        (s / "CLAUDE.md").write_text("# rôle\n", encoding="utf-8")
        (s / "CLAUDE.local.md").write_text(local, encoding="utf-8")
        return s

    def bot(s, nom, local):
        b = s / nom
        b.mkdir()
        (b / "CLAUDE.local.md").write_text(local, encoding="utf-8")
        return b

    cle = lambda p: str(p.resolve()).replace("\\", "/")
    s1 = section("S1", f"# local\n{imp('a.md')}\n{imp('b.md')}\n")                     # conforme
    s1bot = bot(s1, "bot", f"# bot\n{imp('b.md')}\n")                                   # bot : import admis par sa section
    s2 = section("S2", f"# local\n{imp('b.md')}\n")                                     # interdit, manquant, non approuvé
    s3 = section("S3", f"# local\n{imp('a.md', echappe=False)}\n")                      # espace non échappé
    s5 = section("S5", "# local\n@" + str((modele / "blocs" / "a.md").resolve()).replace(" ", "\\ ") + "\n")  # séparateurs « \ »
    s4 = section("S4", "# local\n")                                                   # racine sans import
    s4botc = bot(s4, "botc", f"# bot\n{imp('c.md')}\n")                                 # bot nommé « S4/botc » dans Clients
    s4botd = bot(s4, "botd", f"# bot\n{imp('b.md')}\n")                                 # bot : import interdit
    projets = {cle(p): {"hasClaudeMdExternalIncludesApproved": True} for p in (s1, s1bot, s4, s4botc, s4botd)}
    projets[cle(s2)] = {"hasClaudeMdExternalIncludesApproved": False}
    cj = T / "claude.json"
    ecrire_projets = lambda: cj.write_text(json.dumps({"projects": projets}), encoding="utf-8")
    ecrire_projets()

    def lance(*args):
        r = subprocess.run([sys.executable, str(controle), *map(str, args), "--modele", str(modele),
                            "--claude-json", str(cj), "--home", str(home)], capture_output=True, text=True, encoding="utf-8")
        return r.returncode, r.stdout, r.stderr

    total = echec = 0

    def verifie(nom, ok, sortie=""):
        global total, echec
        total, echec = total + 1, echec + (not ok)
        print(f"{nom} : {'RÉUSSI' if ok else 'ÉCHOUÉ'}")
        if not ok:
            print(sortie)

    attendus = {
        "S1": (0, ["règles lues à la demande identique", "lecture des règles à la demande autorisée", "bot bot : import autorisé : b.md"]),
        "S2": (1, ["import interdit : b.md", "bloc manquant : a.md", "imports externes non approuvés"]),
        "S3": (1, ["espace non échappé"]),
        "S5": (1, ["barre oblique inverse"]),
        "S4": (1, ["bot botc : import autorisé : c.md", "bot botd : import interdit : b.md"]),
    }
    for nom, (code, motifs) in attendus.items():
        c, out, err = lance(root / nom)
        manquants = [m for m in motifs if m not in out]
        verifie(f"{nom} (code {c}, attendu {code}{', manque ' + str(manquants) if manquants else ''})",
                c == code and not manquants, out + err)
    c, out, err = lance(s4)
    verifie("S4 : un seul écart (le bot interdit), import externe d'un bot → approbations exigées",
            "Résultat : 1 écart(s)" in out and "imports externes approuvés" in out and "/S4/botc" in out, out + err)

    # bot non approuvé : on retire l'approbation du bot de S1
    projets[cle(s1bot)] = {"hasClaudeMdExternalIncludesApproved": False}
    ecrire_projets()
    c, out, err = lance(s1)
    verifie("S1 bot non approuvé", c == 1 and "non approuvés (False)" in out and "/S1/bot" in out, out + err)
    # bot non enregistré dans ~/.claude.json mais doté d'un CLAUDE.md : doit être exigé
    projets[cle(s1bot)] = {"hasClaudeMdExternalIncludesApproved": True}
    ecrire_projets()
    (s1 / "bot2").mkdir(); (s1 / "bot2" / "CLAUDE.md").write_text("# bot2\n", encoding="utf-8")
    c, out, err = lance(s1)
    verifie("S1 bot2 non enregistré", c == 1 and "/S1/bot2" in out and "non approuvés (None)" in out, out + err)
    projets[cle(s1 / "bot2")] = {"hasClaudeMdExternalIncludesApproved": True}
    ecrire_projets()

    # fichier lu à la demande : copie différente, copie absente
    copie = home / ".claude" / "regles-a-la-demande.md"
    copie.write_text("modifié\n", encoding="utf-8")
    c, out, err = lance(s1)
    verifie("règles à la demande : copie différente", c == 1 and "règles lues à la demande : copie différente" in out, out + err)
    copie.unlink()
    c, out, err = lance(s1)
    verifie("règles à la demande : copie absente", c == 1 and "règles lues à la demande : copie absente" in out, out + err)
    copie.write_text("à la demande\n", encoding="utf-8")
    # autorisation de lecture : absente, réglages illisibles, réglages absents, motif large
    for nom, contenu, attendu in (("autorisation absente", json.dumps({"permissions": {"allow": ["Bash(ls)"]}}), 1),
                                  ("réglages illisibles", "{pas du json", 1),
                                  ("autorisation par motif large", json.dumps({"permissions": {"allow": ["Read(~/.claude/*.md)"]}}), 0)):
        reglages.write_text(contenu, encoding="utf-8")
        c, out, err = lance(s1)
        verifie(f"lecture : {nom}", c == attendu and ("lecture non autorisée" in out) == bool(attendu), out + err)
    reglages.unlink()
    c, out, err = lance(s1)
    verifie("lecture : réglages absents", c == 1 and "lecture non autorisée" in out, out + err)
    reglages.write_text(json.dumps({"permissions": {"allow": [PERMISSION]}}), encoding="utf-8")

    # sessions.txt : active dans un sous-dossier, archivée, supprimée, hors de son dossier
    fs = T / "fiches" / "compte" / "claude-code-sessions" / "x" / "y"; fs.mkdir(parents=True)
    # leurre : fiche d'attente sans cwd (sous-dossier waiting-input), à ignorer (14/12/2001)
    (fs / "waiting-input").mkdir()
    (fs / "waiting-input" / "local_ok.json").write_text(json.dumps({"sessionId": "local_ok", "entries": []}), encoding="utf-8")
    (modele / "client").mkdir(exist_ok=True)
    (modele / "client" / "sessions.txt").write_text(
        "# en-tête\nS1 · local_ok · a\nS2 · local_arch · b\nS3 · local_absent · c\nS3 · local_ailleurs · d\n", encoding="utf-8")
    for sid, cwd, arch in (("local_ok", s1bot, False), ("local_arch", s2, True), ("local_ailleurs", T / "tmp", False)):
        (fs / f"{sid}.json").write_text(json.dumps({"cwd": str(cwd), "isArchived": arch}), encoding="utf-8")
    c, out, err = lance("--toutes", "--sessions-dir", T / "fiches")
    motifs = ["S1 : session active dans son dossier", "S2 : session local_arch archivée",
              "S3 : session local_absent introuvable", "S3 : session hors de son dossier"]
    manquants = [m for m in motifs if m not in out]
    verifie(f"sessions.txt{', manque ' + str(manquants) if manquants else ''}", not manquants, out + err)
    # dossiers partagés : aucun, puis une archivée dans le même dossier (ignorée), puis une active
    verifie("dossiers : aucun partagé", "2 session(s) active(s), chacune dans son propre dossier" in out, out + err)
    (fs / "local_vieille.json").write_text(json.dumps({"cwd": str(s1bot), "isArchived": True, "title": "Vieille"}), encoding="utf-8")
    c, out, err = lance("--toutes", "--sessions-dir", T / "fiches")
    verifie("dossiers : archivée ignorée", "dossier partagé" not in out, out + err)
    (fs / "local_planif.json").write_text(json.dumps({"cwd": str(s1bot), "isArchived": False, "title": "Planifiée",
                                                      "scheduledTaskId": "tache-x"}), encoding="utf-8")
    c, out, err = lance("--toutes", "--sessions-dir", T / "fiches")
    verifie("dossiers : tâche planifiée ignorée", "dossier partagé" not in out, out + err)
    (fs / "local_planif.json").unlink()
    (fs / "local_fille.json").write_text(json.dumps({"cwd": str(s1bot).upper() + "\\", "isArchived": False,
                                                     "title": "Fille"}), encoding="utf-8")
    c, out, err = lance("--toutes", "--sessions-dir", T / "fiches")
    verifie("dossiers : partagé (casse et barre finale)", c == 1 and "dossier partagé" in out and "« Fille » (local_fille)" in out
            and "(local_ok)" in out and "Vieille" not in out, out + err)
    (fs / "local_fille.json").unlink(); (fs / "local_vieille.json").unlink()
    # aucune fiche trouvée : INFO, pas d'écart de sessions
    c, out, err = lance("--toutes", "--sessions-dir", T / "vide")
    verifie("sessions sans fiches", "contrôle sans objet" in out and "introuvable" not in out, out + err)

    # programme d'ajout automatique (point 10, facultatif) : contrôlé seulement si le réglage hooks le cite
    verif = modele / "verifier_ajout.py"
    verif.write_text("import sys\nprint('ÉCHEC')\nprint('- réglages : hook non permis Stop')\nsys.exit(1)\n",
                     encoding="utf-8")
    c, out, err = lance("--toutes", "--sessions-dir", T / "vide")
    verifie("ajout : non installé (aucun réglage hooks) → information, contrôleur non lancé",
            "non installé (facultatif" in out and "contrôle en échec" not in out, out + err)
    sans_hook = reglages.read_text(encoding="utf-8")
    d = json.loads(sans_hook)
    d["hooks"] = {"Stop": [{"hooks": [{"type": "command", "command": "python autre.py"}]}]}
    reglages.write_text(json.dumps(d), encoding="utf-8")
    c, out, err = lance("--toutes", "--sessions-dir", T / "vide")
    verifie("ajout : autres réglages de ce type seulement → information, pas d'écart",
            "non installé (facultatif" in out and "contrôle en échec" not in out, out + err)
    d["hooks"] = {"UserPromptSubmit": [{"hooks": [{"type": "command",
                                                   "command": f'python "{(modele / "ajout_contexte.py").as_posix()}"'}]}]}
    reglages.write_text(json.dumps(d), encoding="utf-8")
    c, out, err = lance("--toutes", "--sessions-dir", T / "vide")
    verifie("ajout : installé, contrôleur en échec → écart avec motif", c == 1 and "contrôle en échec" in out
            and "hook non permis Stop" in out, out + err)
    verif.write_text("import pathlib, sys\nsys.exit(0 if pathlib.Path.home().resolve() == pathlib.Path("
                     + repr(str(home.resolve())) + ") else 1)\n", encoding="utf-8")
    c, out, err = lance("--toutes", "--sessions-dir", T / "vide")
    verifie("ajout : installé, contrôleur bon (lancé avec le dossier personnel du contrôle) → OK",
            "programme d'ajout automatique : contrôle bon" in out and "contrôle en échec" not in out, out + err)
    verif.unlink()
    c, out, err = lance("--toutes", "--sessions-dir", T / "vide")
    verifie("ajout : installé, contrôleur absent → écart", c == 1 and "contrôleur absent" in out, out + err)
    reglages.write_text(sans_hook, encoding="utf-8")
    lance_s1 = lance(s1)
    verifie("ajout : non lancé sans --toutes", "Programme d'ajout automatique" not in lance_s1[1], lance_s1[1])

    # chemins cités par un bloc (outils partagés) : présent, présent avec espace et guillemets, absent
    outil = T / "atelier" / "aiguilleur"; outil.mkdir(parents=True)
    (outil / "ia.cmd").write_text("rem\n", encoding="utf-8")
    absent = outil / "MODE-EMPLOI.md"
    (modele / "blocs" / "d.md").write_text(
        f"# D\nClients : S4\n- outil (`& \"{outil / 'ia.cmd'}\"` ; mode d'emploi : `{absent}`) [B-D-01]\n", encoding="utf-8")
    c, out, err = lance(s1)
    verifie("bloc : chemin cité absent", c == 1 and "d.md : chemin cité absent" in out and "MODE-EMPLOI.md" in out
            and f"d.md : chemin présent {outil / 'ia.cmd'}" in out, out + err)
    absent.write_text("mode\n", encoding="utf-8")
    c, out, err = lance(s1)
    verifie("bloc : chemins cités présents", c == 0 and "chemin cité absent" not in out, out + err)

    print(f"Total : {total - echec}/{total} réussis")
    sys.exit(1 if echec else 0)
