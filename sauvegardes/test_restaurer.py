"""Tests de restaurer.py sur cas construits (dossiers temporaires, dépôt git jetable).
Lancer : python test_restaurer.py  → « OK » ou l'assertion en échec."""
import os, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import restaurer as r


def ecrire(p, t):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(t)


def lire(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def git(d, *a):
    subprocess.run(["git", "-C", d, "-c", "user.name=t", "-c", "user.email=t@t", *a],
                   check=True, capture_output=True)


def test():
    with tempfile.TemporaryDirectory() as t:
        src, base, depot = (os.path.join(t, x) for x in ("src", "base", "depot"))
        os.makedirs(base)
        seul = os.path.join(src, "seul.md"); ecrire(seul, "v1")
        dos = os.path.join(src, "section"); ecrire(os.path.join(dos, "CLAUDE.md"), "role v1")
        ecrire(os.path.join(dos, ".venv", "lourd.bin"), "x")          # exclu
        absent = os.path.join(src, "pas-encore.md")
        ecrire(os.path.join(depot, "PROTOCOLE.md"), "p1"); ecrire(os.path.join(depot, "observations.md"), "o1")
        os.makedirs(os.path.join(depot, "blocs")); git(depot, "init", "-q"); git(depot, "add", "-A")
        git(depot, "commit", "-q", "-m", "init")

        # Marqueur absent → posé par creer
        r.creer("pt", [seul, dos, absent], "avant", base=base, depot=depot)
        tags = subprocess.run(["git", "-C", depot, "tag"], capture_output=True, text=True).stdout.split()
        assert tags == ["avant"], tags
        # Marqueur déjà posé → gardé, sans erreur
        r.creer("pt2", [seul], "avant", base=base, depot=depot)
        # Dépôt absent → refus clair, aucun point de retour créé
        try:
            r.creer("pt3", [seul], "x", base=base, depot=os.path.join(t, "pas-un-depot"))
            assert False, "dépôt absent : doit refuser"
        except SystemExit as e:
            assert "impossible à poser" in str(e) and not os.path.exists(os.path.join(base, "pt3")), e
        liste = lire(os.path.join(base, "pt", "liste.tsv"))
        assert "lourd.bin" not in liste, "le .venv doit être exclu"

        # Rien changé → aucun écart
        m, d, a, g = r.verifier("pt", base=base)
        assert (m, d, a, g) == ([], [], [], []), (m, d, a, g)

        # Changements après le point de retour
        ecrire(seul, "v2")
        os.remove(os.path.join(dos, "CLAUDE.md"))
        ecrire(os.path.join(dos, "fiches", "f1.md"), "fiche")
        ecrire(absent, "créé")
        ecrire(os.path.join(depot, "PROTOCOLE.md"), "p2")
        ecrire(os.path.join(depot, "blocs", "ia.md"), "bloc")
        ecrire(os.path.join(depot, "observations.md"), "o1\no2")
        git(depot, "add", "-A"); git(depot, "commit", "-q", "-m", "integration")

        m, d, a, g = r.verifier("pt", base=base)
        assert m == [seul] and d == [os.path.join(dos, "CLAUDE.md")], (m, d)
        assert sorted(a) == sorted([os.path.join(dos, "fiches", "f1.md"), absent]), a
        assert sorted(c for _, c in g) == ["PROTOCOLE.md", "blocs/ia.md"], g  # journal exclu

        r.appliquer("pt", base=base)
        assert lire(seul) == "v1" and lire(os.path.join(dos, "CLAUDE.md")) == "role v1"
        assert not os.path.exists(os.path.join(dos, "fiches", "f1.md")) and not os.path.exists(absent)
        mis = [x for x in os.listdir(os.path.join(base, "pt")) if x.startswith("mis-de-cote-")]
        assert len(mis) == 1, "les ajouts sont déplacés, pas supprimés"
        assert lire(os.path.join(depot, "PROTOCOLE.md")) == "p1"
        assert not os.path.exists(os.path.join(depot, "blocs", "ia.md"))
        assert lire(os.path.join(depot, "observations.md")) == "o1\no2", "journal gardé"
        m, d, a, g = r.verifier("pt", base=base)
        assert (m, d, a, g) == ([], [], [], []), (m, d, a, g)
    # emplacement dans le squelette : script dans <gardienne>/modele/sauvegardes/, dépôt = modele/,
    # points de retour hors du dépôt git, dans <gardienne>/sauvegardes/
    ici = os.path.dirname(os.path.abspath(r.__file__))
    assert r.DEPOT == os.path.dirname(ici), r.DEPOT
    assert r.BASE == os.path.join(os.path.dirname(os.path.dirname(ici)), "sauvegardes"), r.BASE
    assert not os.path.commonpath([r.BASE, r.DEPOT]) == r.DEPOT, "points de retour hors de modele/"
    # creer --essai : compte annoncé, rien d'écrit
    with tempfile.TemporaryDirectory() as t2:
        f = os.path.join(t2, "src", "a.md"); ecrire(f, "x")
        base2 = os.path.join(t2, "base")
        n = r.essai_creer("pt", [f, os.path.join(t2, "absent.md")], "avant", base=base2, depot=t2)
        assert n == 1 and not os.path.exists(base2), "essai : rien ne doit être écrit"
    # Ajouts mis de côté à plat, avec leurs origines
    with tempfile.TemporaryDirectory() as t3:
        src3, base3, depot3 = (os.path.join(t3, x) for x in ("src", "base", "depot"))
        os.makedirs(base3)
        dos3 = os.path.join(src3, "section"); ecrire(os.path.join(dos3, "CLAUDE.md"), "role")
        ecrire(os.path.join(depot3, "PROTOCOLE.md"), "p1")
        git(depot3, "init", "-q"); git(depot3, "add", "-A"); git(depot3, "commit", "-q", "-m", "init")
        git(depot3, "tag", "avant")
        r.creer("pt", [dos3], "avant", base=base3, depot=depot3)
        ajout = os.path.join(dos3, "tres", "profond", "ajout.md"); ecrire(ajout, "a")
        ecrire(os.path.join(dos3, "CLAUDE.md"), "role v2")
        # Limite abaissée : le retour s'arrête avant tout changement (tout ou rien)
        limite = r.LIMITE_CHEMIN
        r.LIMITE_CHEMIN = len(os.path.abspath(ajout)) - 1
        try:
            r.appliquer("pt", base=base3)
            arrete = False
        except SystemExit:
            arrete = True
        finally:
            r.LIMITE_CHEMIN = limite
        assert arrete and lire(os.path.join(dos3, "CLAUDE.md")) == "role v2" and os.path.exists(ajout), \
            "chemin trop long : arrêt sans aucun changement"
        assert not [x for x in os.listdir(os.path.join(base3, "pt")) if x.startswith("mis-de-cote-")]
        r.appliquer("pt", base=base3)
        mis = [x for x in os.listdir(os.path.join(base3, "pt")) if x.startswith("mis-de-cote-")]
        rang = os.listdir(os.path.join(base3, "pt", mis[0]))
        assert sorted(rang) == ["00001-ajout.md", "liste.tsv"], rang
        assert ajout in lire(os.path.join(base3, "pt", mis[0], "liste.tsv"))
        assert lire(os.path.join(dos3, "CLAUDE.md")) == "role" and not os.path.exists(ajout)
    print("OK")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    test()
