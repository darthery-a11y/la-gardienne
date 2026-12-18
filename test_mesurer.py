"""Cas construits pour mesurer.py, sur historiques FABRIQUÉS (jamais un vrai).
Usage : python test_mesurer.py (dossier temporaire, supprimé à la fin)"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
import mesurer as me  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
reussis, total = 0, 0
SECRET = "SECRET-factice-7f3a9"


def verifie(nom, condition):
    global reussis, total
    total += 1
    reussis += bool(condition)
    print(("OK    " if condition else "ÉCHEC ") + nom)


def reponse(mid, entree, lu, ecrit, ts="2001-12-18T10:00:00", outils=(), texte="", sidechain=False, modele="m"):
    contenu = [{"type": "text", "text": texte}] if texte else []
    contenu += [{"type": "tool_use", "id": o, "name": "Bash", "input": {"command": f"echo {SECRET}"}} for o in outils]
    return {"type": "assistant", "isSidechain": sidechain, "timestamp": ts,
            "message": {"id": mid, "model": modele, "content": contenu,
                        "usage": {"input_tokens": entree, "cache_read_input_tokens": lu,
                                  "cache_creation_input_tokens": ecrit, "output_tokens": 50}}}


def ecrire(chemin, objets, brut=()):
    chemin.parent.mkdir(parents=True, exist_ok=True)
    with open(chemin, "w", encoding="utf-8") as f:
        for o in objets:
            f.write(json.dumps(o) + "\n")
        for b in brut:
            f.write(b + "\n")


def lance(*args, env=None):
    return subprocess.run([sys.executable, str(ICI / "mesurer.py"), *args], capture_output=True, text=True,
                          encoding="utf-8", env=env)


with tempfile.TemporaryDirectory() as tmp:
    racine = Path(tmp) / "projects"
    uuid = "11111111-aaaa-bbbb-cccc-000000000001"
    voisin = "22222222-aaaa-bbbb-cccc-000000000002"
    h = racine / "C--dossier-A" / f"{uuid}.jsonl"
    ecrire(h, [
        {"type": "user", "message": {"content": SECRET}},
        reponse("m1", 10, 1000, 100, ts="2001-12-18T10:00:00", texte=f"voici {SECRET}"),
        reponse("m2", 5, 2000, 0, ts="2001-12-18T10:01:00", outils=["t1"]),
        reponse("m2", 5, 2000, 0, ts="2001-12-18T10:01:00", outils=["t2"]),  # même message, 2e ligne
        reponse("m2", 5, 2000, 0, ts="2001-12-18T10:01:00", outils=["t2"]),  # ligne répétée
        reponse("s1", 1, 99999, 0, sidechain=True),                          # sous-agent dans le fichier
        reponse("x1", 0, 0, 0, modele="<synthetic>"),                         # réponse fabriquée par l'application
        reponse("m3", 0, 3000, 500, ts="2001-12-18T10:05:00", outils=["t3"]),
    ], brut=["{ligne illisible", "[1, 2]"])
    ecrire(racine / "C--dossier-A" / uuid / "subagents" / "agent-a.jsonl",
           [reponse("a1", 0, 400, 0, sidechain=True), reponse("a2", 0, 600, 0, sidechain=True)])
    ecrire(racine / "C--dossier-A" / f"{voisin}.jsonl", [reponse("v1", 0, 777777, 0)])  # session d'à côté

    m = me.mesurer(h, racine=racine)
    verifie("réponses : un identifiant = une réponse, doublons comptés une fois", m["reponses"] == 3)
    verifie("appels : chaque demande d'outil une fois, même répétée", m["appels"] == 3)
    verifie("contexte = entrée + cache lu + cache écrit (début, fin)",
            m["contexte_debut"] == 1110 and m["contexte_fin"] == 3500)
    verifie("somme exacte : sous-agent du fichier et réponse fabriquée exclus", m["somme_exacte"] == 1110 + 2005 + 3500)
    verifie("sous-agents : somme de leurs historiques, ajoutée au total",
            m["sous_agents"] == 1000 and m["total"] == m["somme_exacte"] + 1000)
    verifie("lignes illisibles ou non-objets ignorées sans erreur", True)
    d = me.mesurer(h, depuis="2001-12-18T10:01:00", racine=racine)
    verifie("--depuis : seulement les réponses à partir du repère", d["reponses"] == 2 and d["contexte_debut"] == 2005)

    verifie("trouver : session donnée trouvée par son identifiant", me.trouver(uuid, racine) == h)
    ecrire(racine / "C--dossier-B" / "autre.jsonl", [reponse("z", 0, 5, 0)])
    verifie("trouver : session d'à côté ignorée (le plus récent n'est jamais pris)",
            me.mesurer_session(uuid, racine=racine)["somme_exacte"] == m["somme_exacte"])
    try:
        me.trouver("33333333-0000-0000-0000-000000000003", racine)
        verifie("trouver : session absente → erreur", False)
    except me.ErreurMesure as e:
        verifie("trouver : session absente → erreur claire", "0 historique" in str(e))
    try:
        me.trouver("../*", racine)
        verifie("trouver : identifiant avec caractères de chemin refusé", False)
    except me.ErreurMesure:
        verifie("trouver : identifiant avec caractères de chemin refusé", True)
    try:
        me.mesurer(racine / "absent.jsonl", racine=racine)
        verifie("fichier absent → erreur", False)
    except me.ErreurMesure as e:
        verifie("fichier absent → erreur claire", "absent" in str(e))
    vide = racine / "vide.jsonl"
    ecrire(vide, [])
    verifie("historique vide → zéros", me.mesurer(vide, racine=racine)["total"] == 0)
    dehors = Path(tmp) / "dehors.jsonl"
    ecrire(dehors, [reponse("d1", 0, 5, 0)])
    try:
        me.mesurer(dehors, racine=racine)
        verifie("fichier hors du dossier des historiques → refusé", False)
    except me.ErreurMesure as e:
        verifie("fichier hors du dossier des historiques → refusé", "refusée" in str(e))

    # en ligne de commande : variable de session, confidentialité
    env = dict(os.environ, **{me.VARIABLE: uuid, "USERPROFILE": tmp, "HOME": tmp})
    (Path(tmp) / ".claude").mkdir()
    os.replace(racine, Path(tmp) / ".claude" / "projects")
    r = lance(env=env)
    verifie("commande : session de la variable mesurée", r.returncode == 0 and "total 7 615" in r.stdout)
    rj = lance("--json", env=env)
    verifie("commande --json : nombres seulement", rj.returncode == 0 and json.loads(rj.stdout)["total"] == 7615)
    sans = {k: v for k, v in env.items() if k != me.VARIABLE}
    r2 = lance(env=sans)
    verifie("commande : sans variable ni --session → code 2", r2.returncode == 2 and "Erreur" in r2.stdout)
    r3 = lance("--fichier", str(dehors), env=env)
    verifie("commande --fichier hors du dossier des historiques → code 2", r3.returncode == 2 and "refusée" in r3.stdout)
    sorties = r.stdout + r.stderr + rj.stdout + rj.stderr + r2.stdout + r2.stderr
    verifie("faux secret jamais dans la sortie", SECRET not in sorties)

print(f"\n{reussis}/{total} tests réussis")
sys.exit(0 if reussis == total else 1)
