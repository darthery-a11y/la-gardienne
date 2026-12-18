"""Cas construits pour estimer.py. Usage : python test_estimer.py (dossier temporaire, supprimé à la fin)"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
import estimer as es  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
reussis, total = 0, 0


def verifie(nom, condition):
    global reussis, total
    total += 1
    reussis += bool(condition)
    print(("OK    " if condition else "ÉCHEC ") + nom)


def lance(*args, env=None):
    return subprocess.run([sys.executable, str(ICI / "estimer.py"), *args],
                          capture_output=True, text=True, encoding="utf-8", env=env)


ENTETE = "# Estimations\nFormat : JJ/MM/AAAA · section · modèle · type · tâche · …\n"
TESTS = "".join(f"0{i}/02/2001 · s · m · tests · t{i} · 1 / 1 · 1 / 1 · 1 / 1 · 1 – 10 · 17 · r = 1,7\n"
                for i in range(1, 6))

# formule
b, h, m = es.session(tours=10, appels=20, lu=40_000, depart=80_000)
verifie("session : contexte moyen = départ + moitié du lu", m == 100_000)
verifie("session : bas = tours × moyen, haut = (appels + 1) × moyen", b == 1_000_000 and h == 2_100_000)
b, h, _ = es.session(tours=10, appels=20, lu=0, depart=100_000, attente=3)
verifie("session : attente ajoute un tour par message reçu aux deux bornes", b == 1_300_000 and h == 2_400_000)
verifie("session : départ par défaut 60 000", es.session(1, 0, 0)[2] == 60_000)
e = es.estimer({"tours": 10, "appels": 20, "lu": 0, "depart": 100_000},
               [es.lire_session("aide:5:9:20000")], tests=2, k=2.0)
# principale 1 000 000 / 2 100 000 ; déléguée moyen 70 000 : 350 000 / 700 000 ; tests 300 000
verifie("estimer : sessions et tests additionnés", e["bas"] == 1_650_000 and e["haut_sans_k"] == 3_100_000)
verifie("estimer : k sur les sessions seulement, pas sur les tests", e["haut"] == 2_800_000 * 2 + 300_000)
verifie("lire_session : départ donné", es.lire_session("x:1:2:3:90 000")["depart"] == 90_000)
try:
    es.lire_session("x:1:2")
    verifie("lire_session : mal formée refusée", False)
except ValueError:
    verifie("lire_session : mal formée refusée", True)
verifie("k du modèle : opus, sonnet, autre",
        es.k_modele("claude-opus-5-5") == 1.5 and es.k_modele("claude-sonnet-5-5") == 1.5
        and es.k_modele("claude-fable-5-2") == 1.5)
verifie("k du type : 5 mesures", es.k_type(TESTS.splitlines(), "tests") == (1.7, 5))
verifie("k du type : 4 mesures, aucun", es.k_type(TESTS.splitlines()[:4], "tests") is None)

with tempfile.TemporaryDirectory() as t:
    fc = Path(t) / "couts-en-cours.md"
    _lance = lance

    def lance(*args, env=None):  # noqa: F811 : jamais le vrai couts-en-cours.md
        return _lance("--fichier-en-cours", str(fc), *args, env=env)

    f = Path(t) / "estimations.md"
    f.write_text(ENTETE + TESTS, encoding="utf-8")
    p = lance("--fichier", str(f), "--modele", "claude-opus-5-5", "--type", "tests",
              "--tours", "10", "--appels", "20", "--depart", "100000")
    verifie("script : k du type utilisé quand 5 mesures", p.returncode == 0 and "k = 1,70, type « tests »" in p.stdout)
    p = lance("--fichier", str(f), "--modele", "claude-opus-5-5", "--type", "lecture",
              "--tours", "10", "--appels", "20", "--depart", "100000")
    verifie("script : k du modèle sinon", "k = 1,50, modèle" in p.stdout
            and "Fourchette : 1 000 000 – 3 150 000" in p.stdout)
    p = lance("--fichier", str(f), "--modele", "m", "--type", "x", "--tours", "1", "--appels", "1",
              "--depart", "160000")
    verifie("script : alerte au-delà de 150 000, code 1", p.returncode == 1 and "/clear ou délégation" in p.stdout)
    p = lance("--fichier", str(f), "--modele", "m", "--type", "x", "--tours", "1")
    verifie("script : argument manquant, code 2", p.returncode == 2)
    p = lance("--fichier", str(f), "--modele", "m", "--type", "x", "--tours", "1", "--appels", "1",
              "--session", "mauvaise")
    verifie("script : session mal formée, code 2", p.returncode == 2)

    # noter puis compléter
    f.write_text(ENTETE.rstrip("\n"), encoding="utf-8")  # fichier sans saut de ligne final
    p = lance("--fichier", str(f), "--modele", "claude-opus-5-5", "--type", "écriture", "--tours", "10",
              "--appels", "20", "--depart", "100000", "--tests", "2", "--noter", "sec|ma tâche")
    lignes = f.read_text(encoding="utf-8").splitlines()
    verifie("noter : ligne provisoire sur sa propre ligne, en fin de fichier",
            p.returncode == 0 and len(lignes) == 3 and lignes[-1].endswith("r à compléter")
            and " · sec · claude-opus-5-5 · écriture · ma tâche · 20 / à compléter · 10 / à compléter · "
                "100 000 / à compléter · 1 300 000 – 2 400 000 · " in lignes[-1])
    r = subprocess.run([sys.executable, str(ICI / "recalcul_k.py"), "--fichier", str(f)],
                       capture_output=True, text=True, encoding="utf-8")
    verifie("noter : recalcul_k signale le réel absent", r.returncode == 1 and "réel absent" in r.stdout)
    p = lance("--fichier", str(f), "--completer", "ma tâche", "--appels-reels", "25", "--tours-reels", "12",
              "--contexte-fin", "140000", "--a-part", "300000")
    derniere = f.read_text(encoding="utf-8").splitlines()[-1]
    # réel = 12 × (100 000 + 140 000) ÷ 2 + 300 000 = 1 740 000 ; r = 1 740 000 ÷ 2 400 000 = 0,725
    verifie("compléter : réel et r calculés",
            p.returncode == 0 and "25 / 25" not in derniere and "20 / 25" in derniere and "10 / 12" in derniere
            and "100 000 / 140 000" in derniere and "1 740 000 (dont 300 000 à part)" in derniere
            and derniere.endswith(("r = 0,72", "r = 0,73")))
    r = subprocess.run([sys.executable, str(ICI / "recalcul_k.py"), "--fichier", str(f)],
                       capture_output=True, text=True, encoding="utf-8")
    verifie("compléter : ligne lisible par recalcul_k", r.returncode == 0 and "1 ligne(s) retenue(s)" in r.stdout)
    p = lance("--fichier", str(f), "--completer", "ma tâche", "--appels-reels", "1", "--tours-reels", "1",
              "--contexte-fin", "1")
    verifie("compléter : plus de ligne provisoire, code 2", p.returncode == 2)

    # coût en cours à travers les /clear
    f.write_text(ENTETE, encoding="utf-8")
    p = lance("--fichier", str(f), "--en-cours", "longue", "--reponses", "10", "--contexte-debut", "60000",
              "--contexte-fin", "100000")
    verifie("en-cours : refusé sans ligne provisoire, code 2, rien écrit",
            p.returncode == 2 and "sans estimation notée" in p.stdout and not fc.exists())
    lance("--fichier", str(f), "--modele", "claude-opus-5-5", "--type", "tests", "--tours", "30",
          "--appels", "40", "--depart", "60000", "--noter", "sec|longue")
    p = lance("--fichier", str(f), "--en-cours", "longue", "--reponses", "10", "--contexte-debut", "60000",
              "--contexte-fin", "100000", "--appels", "15")
    ec = fc.read_text(encoding="utf-8").splitlines()
    # portion = 10 × (60 000 + 100 000) ÷ 2 = 800 000
    verifie("en-cours : ligne créée avec en-tête",
            p.returncode == 0 and ec[0].startswith("# Coûts en cours")
            and ec[-1].startswith("longue · 10 · 15 · 800 000 · 1 · "))
    p = lance("--fichier", str(f), "--en-cours", "longue", "--reponses", "4", "--contexte-debut", "65000",
              "--contexte-fin", "85000")
    ec = fc.read_text(encoding="utf-8").splitlines()
    # + 4 × 75 000 = 300 000 ; appels absents = 0
    verifie("en-cours : additionné sur la même ligne",
            p.returncode == 0 and len(ec) == 3 and ec[-1].startswith("longue · 14 · 15 · 1 100 000 · 2 · "))
    p = lance("--fichier", str(f), "--completer", "longue", "--appels-reels", "5", "--tours-reels", "6",
              "--contexte-debut", "70000", "--contexte-fin", "90000", "--a-part", "200000")
    derniere = f.read_text(encoding="utf-8").splitlines()[-1]
    # réel = 6 × (70 000 + 90 000) ÷ 2 + 1 100 000 + 200 000 = 1 780 000 ; haut sans k = 41 × 60 000 = 2 460 000
    verifie("compléter avec en-cours : réel, tours et appels additionnés, détail",
            p.returncode == 0 and "1 780 000 (dont 1 100 000 avant /clear, 200 000 à part)" in derniere
            and "40 / 20" in derniere and "30 / 20" in derniere and "60 000 / 90 000" in derniere
            and derniere.endswith("r = 0,72"))
    verifie("compléter avec en-cours : ligne effacée de couts-en-cours.md",
            "longue" not in fc.read_text(encoding="utf-8") and "effacé" in p.stdout)
    lance("--fichier", str(f), "--modele", "m", "--type", "x", "--tours", "1", "--appels", "1",
          "--depart", "50000", "--noter", "sec|courte")
    p = lance("--fichier", str(f), "--completer", "courte", "--appels-reels", "2", "--tours-reels", "2",
              "--contexte-fin", "70000")
    derniere = f.read_text(encoding="utf-8").splitlines()[-1]
    verifie("compléter sans en-cours : départ noté comme début, pas de « dont »",
            p.returncode == 0 and "· 120 000 · " in derniere and "dont" not in derniere and "effacé" not in p.stdout)

    # mesure exacte (mesurer.py) sur un historique FABRIQUÉ
    # (sous un dossier personnel factice : mesurer.py ne lit rien hors de ~/.claude/projects)
    hist = Path(t) / ".claude" / "projects" / "C--factice" / "faux.jsonl"
    hist.parent.mkdir(parents=True)
    env = dict(os.environ, HOME=t, USERPROFILE=t)

    def rep(mid, lu, outil=None):
        c = [{"type": "tool_use", "id": outil, "name": "Bash", "input": {}}] if outil else []
        return json.dumps({"type": "assistant", "message": {"id": mid, "model": "m", "content": c,
                           "usage": {"input_tokens": 0, "cache_read_input_tokens": lu,
                                     "cache_creation_input_tokens": 0}}})
    hist.write_text("\n".join([rep("a", 60000, "o1"), rep("b", 80000, "o2"), rep("b", 80000, "o3"),
                               rep("c", 100000)]) + "\n", encoding="utf-8")
    p = lance("--fichier", str(f), "--modele", "m", "--type", "x", "--tours", "3", "--appels", "4",
              "--depart", "60000", "--noter", "sec|mesurée")
    verifie("noter : commande de fin de travail affichée",
            "OBLIGATOIRE" in p.stdout and '--completer "mesurée"' in p.stdout and '--en-cours "mesurée"' in p.stdout)
    p = lance("--fichier", str(f), "--en-cours", "mesurée", "--historique", str(hist), env=env)
    verifie("en-cours mesuré : somme exacte 240 000, 3 réponses, 3 appels",
            p.returncode == 0 and "mesurée · 3 · 3 · 240 000 · 1 · " in fc.read_text(encoding="utf-8"))
    verifie("en-cours mesuré : repère de la session noté",
            f"repère {hist}|240000|3|3" in fc.read_text(encoding="utf-8"))
    # même session, sans /clear : seule la suite compte
    with open(hist, "a", encoding="utf-8") as h:
        h.write(rep("d", 120000, "o4") + "\n")
    p = lance("--fichier", str(f), "--en-cours", "mesurée", "--historique", str(hist), env=env)
    verifie("en-cours, 2e mesure de la même session : seulement la suite (120 000, 1 réponse, 1 appel)",
            p.returncode == 0 and "mesurée · 4 · 4 · 360 000 · 2 · " in fc.read_text(encoding="utf-8")
            and f"repère {hist}|360000|4|4" in fc.read_text(encoding="utf-8"))
    # autre session (après un /clear) : tout compte
    hist2 = hist.parent / "faux2.jsonl"
    hist2.write_text(rep("e", 50000, "o5") + "\n", encoding="utf-8")
    p = lance("--fichier", str(f), "--en-cours", "mesurée", "--historique", str(hist2), env=env)
    verifie("en-cours, autre session : mesure entière (50 000)",
            p.returncode == 0 and "mesurée · 5 · 5 · 410 000 · 3 · " in fc.read_text(encoding="utf-8"))
    with open(hist2, "a", encoding="utf-8") as h:
        h.write(rep("g", 70000) + "\n")
    p = lance("--fichier", str(f), "--completer", "mesurée", "--historique", str(hist2), "--a-part", "10000",
              env=env)
    derniere = f.read_text(encoding="utf-8").splitlines()[-1]
    # réel = 70 000 (seule la suite de la même session) + 410 000 en cours + 10 000 = 490 000 ;
    # haut sans k = 5 × 60 000 = 300 000
    verifie("compléter mesuré : suite depuis le repère + en cours + à part, tours et appels",
            p.returncode == 0 and "490 000 (dont 410 000 avant /clear, 10 000 à part)" in derniere
            and "4 / 5" in derniere and "3 / 6" in derniere and "60 000 / 70 000" in derniere
            and derniere.endswith("r = 1,63"))
    lance("--fichier", str(f), "--modele", "m", "--type", "x", "--tours", "1", "--appels", "1", "--noter", "sec|échec")
    # dossier personnel simulé : jamais de recherche dans les vrais historiques
    env_vide = {**os.environ, "USERPROFILE": t, "HOME": t}
    p = lance("--fichier", str(f), "--completer", "échec", "--uuid", "00000000-0000-0000-0000-000000000000",
              env=env_vide)
    verifie("compléter : mesure impossible → code 2, secours indiqué, ligne intacte",
            p.returncode == 2 and "En secours" in p.stdout
            and f.read_text(encoding="utf-8").splitlines()[-1].endswith("r à compléter"))

print(f"Total : {reussis}/{total} réussis")
sys.exit(0 if reussis == total else 1)
