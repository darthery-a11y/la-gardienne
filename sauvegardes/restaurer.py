"""Point de retour de la gardienne : copie de fichiers hors git + marqueur git de modele/.

Points de retour rangés dans <gardienne>/sauvegardes/<nom>/, hors du dépôt modele/.
Mode d'emploi : LISEZMOI.md (même dossier). Tests : test_restaurer.py.
  python restaurer.py creer <nom> --sources sources.txt --tag <marqueur git> [--essai]
                                              (--essai : montre ce qui serait copié, sans rien écrire)
  python restaurer.py verifier <nom>            (ne change rien)
  python restaurer.py appliquer <nom> --oui     (remet tout comme au point de retour)
"""
import argparse, datetime, hashlib, os, shutil, subprocess, sys

ICI = os.path.dirname(os.path.abspath(__file__))
EXCLUS = {".venv", ".venv312", "__pycache__", ".pytest_cache", ".git"}
JOURNAUX = {"observations.md", "estimations.md"}  # ajouts d'autres sessions : jamais remis en arrière
DEPOT = os.path.dirname(ICI)  # dépôt git modele/ (ce script est dans modele/sauvegardes/)
BASE = os.path.join(os.path.dirname(DEPOT), "sauvegardes")  # points de retour : <gardienne>/sauvegardes/


def empreinte(chemin):
    h = hashlib.sha256()
    with open(chemin, "rb") as f:
        for bloc in iter(lambda: f.read(1 << 20), b""):
            h.update(bloc)
    return h.hexdigest()


def fichiers_de(dossier):
    for racine, dossiers, fichiers in os.walk(dossier):
        dossiers[:] = [d for d in dossiers if d not in EXCLUS]
        for f in fichiers:
            yield os.path.join(racine, f)


def lire_sources(chemin):
    with open(chemin, encoding="utf-8") as f:
        return [l.strip() for l in f if l.strip() and not l.startswith("#")]


def essai_creer(nom, sources, tag, base=BASE, depot=DEPOT):
    """Montre ce que creer copierait, sans rien écrire. → nombre de fichiers."""
    cible = os.path.join(base, nom)
    if os.path.exists(cible):
        sys.exit(f"Existe déjà : {cible}")
    print(f"ESSAI (rien n'est écrit) : point de retour {cible}, marqueur git {tag} sur {depot}")
    n = 0
    for src in sources:
        if os.path.isdir(src):
            k = len(list(fichiers_de(src)))
            n += k
            print(f"  dossier {src} : {k} fichier(s)")
        elif os.path.isfile(src):
            n += 1
            print(f"  fichier {src}")
        else:
            print(f"  absent  {src} (noté absent)")
    print(f"Total : {n} fichier(s) à copier")
    return n


def creer(nom, sources, tag, base=BASE, depot=DEPOT):
    cible = os.path.join(base, nom)
    if os.path.exists(cible):
        sys.exit(f"Existe déjà : {cible}")
    if tag:
        poser_marqueur(depot, tag)
    os.makedirs(os.path.join(cible, "fichiers"))
    lignes, n = [], 0
    for src in sources:
        if os.path.isdir(src):
            lignes.append(f"DOSSIER\t{src}\t\t")
            liste = list(fichiers_de(src))
        elif os.path.isfile(src):
            liste = [src]
        else:
            lignes.append(f"ABSENT\t{src}\t\t")
            continue
        for f in liste:
            n += 1
            copie = os.path.join("fichiers", f"{n:05d}")
            shutil.copy2(f, os.path.join(cible, copie))
            lignes.append(f"FICHIER\t{f}\t{copie}\t{empreinte(f)}")
    with open(os.path.join(cible, "liste.tsv"), "w", encoding="utf-8") as out:
        out.write(f"TAG\t{tag}\t{depot}\t\n" + "\n".join(lignes) + "\n")
    print(f"Point de retour créé : {cible} ({n} fichiers, marqueur git {tag})")


def charger(nom, base):
    cible = os.path.join(base, nom)
    tag, depot, fichiers, dossiers, absents = None, None, [], [], []
    with open(os.path.join(cible, "liste.tsv"), encoding="utf-8") as f:
        for l in f:
            t = l.rstrip("\n").split("\t")
            if t[0] == "TAG":
                tag, depot = t[1], t[2]
            elif t[0] == "FICHIER":
                fichiers.append((t[1], os.path.join(cible, t[2]), t[3]))
            elif t[0] == "DOSSIER":
                dossiers.append(t[1])
            elif t[0] == "ABSENT":
                absents.append(t[1])
    return cible, tag, depot, fichiers, dossiers, absents


def ecarts(fichiers, dossiers, absents):
    connus = {os.path.normcase(o) for o, _, _ in fichiers}
    modifies = [o for o, _, h in fichiers if os.path.isfile(o) and empreinte(o) != h]
    disparus = [o for o, _, _ in fichiers if not os.path.isfile(o)]
    ajoutes = [f for d in dossiers if os.path.isdir(d) for f in fichiers_de(d)
               if os.path.normcase(f) not in connus]
    ajoutes += [a for a in absents if os.path.exists(a)]
    return modifies, disparus, ajoutes


def git(depot, *args):
    return subprocess.run(["git", "-C", depot, *args], capture_output=True, text=True,
                          encoding="utf-8", check=True).stdout


def poser_marqueur(depot, tag):
    """Pose le marqueur git sur la version actuelle s'il n'existe pas ; existant : gardé tel quel."""
    try:
        existe = subprocess.run(["git", "-C", depot, "rev-parse", "-q", "--verify", f"refs/tags/{tag}"],
                                capture_output=True, text=True).returncode == 0
        if existe:
            print(f"Marqueur git {tag} déjà posé : gardé")
        else:
            git(depot, "tag", tag)
            print(f"Marqueur git {tag} posé sur la version actuelle de {depot}")
    except (OSError, subprocess.CalledProcessError) as e:
        sys.exit(f"Marqueur git {tag} impossible à poser dans {depot} : {e}. Point de retour non créé.")


def ecarts_git(depot, tag):
    sortie = git(depot, "diff", "--name-status", tag, "--")
    res = []
    for l in sortie.splitlines():
        etat, chemin = l.split("\t")[0], l.split("\t")[-1]
        if os.path.basename(chemin) not in JOURNAUX:
            res.append((etat, chemin))
    return res


# Windows sans chemins longs : 260 caractères au plus, caractère de fin compris.
LIMITE_CHEMIN = 259 if os.name == "nt" else 4095


def nom_mis_de_cote(k, f):
    """Nom à plat d'un fichier mis de côté : numéro, puis son nom (origine dans liste.tsv du dossier)."""
    return f"{k:05d}-{os.path.basename(f)}"


def chemins_trop_longs(cible, depot, tag, fichiers, modifies, disparus, ajoutes, g):
    """Chemins qu'un retour en arrière lirait ou écrirait au-delà de la limite : [(longueur, chemin)]."""
    remis = [(o, c) for o, c, _ in fichiers if o in modifies or o in disparus]
    mis = os.path.join(cible, "mis-de-cote-AAAAMMJJ-HHMMSS")
    a_voir = [o for o, _ in remis] + [c for _, c in remis] + list(ajoutes)
    a_voir += [os.path.join(mis, nom_mis_de_cote(k, f)) for k, f in enumerate(ajoutes, 1)]
    a_voir += [os.path.join(depot, c) for _, c in g]
    return [(len(os.path.abspath(c)), c) for c in a_voir if len(os.path.abspath(c)) > LIMITE_CHEMIN]


def verifier(nom, base=BASE):
    cible, tag, depot, fichiers, dossiers, absents = charger(nom, base)
    modifies, disparus, ajoutes = ecarts(fichiers, dossiers, absents)
    for titre, l in (("Modifiés", modifies), ("Disparus", disparus), ("Ajoutés depuis", ajoutes)):
        print(f"{titre} : {len(l)}")
        for c in l:
            print(f"  {c}")
    g = ecarts_git(depot, tag) if tag else []
    print(f"modele/ (git, depuis {tag}, journaux exclus) : {len(g)}")
    for etat, c in g:
        print(f"  {etat} {c}")
    cible = os.path.join(base, nom)
    longs = chemins_trop_longs(cible, depot, tag, fichiers, modifies, disparus, ajoutes, g)
    print(f"Chemins trop longs pour Windows (plus de {LIMITE_CHEMIN} caractères) : {len(longs)}")
    for n, c in longs:
        print(f"  {n} caractères : {c}")
    return modifies, disparus, ajoutes, g


def appliquer(nom, base=BASE):
    """Tout ou rien : écarts, marqueur git et longueurs de chemin vérifiés avant le premier changement."""
    cible, tag, depot, fichiers, dossiers, absents = charger(nom, base)
    modifies, disparus, ajoutes = ecarts(fichiers, dossiers, absents)
    g = ecarts_git(depot, tag) if tag else []  # lu avant tout changement : une erreur de git arrête ici
    longs = chemins_trop_longs(cible, depot, tag, fichiers, modifies, disparus, ajoutes, g)
    if longs:
        print(f"ARRÊT : rien n'a été changé. {len(longs)} chemin(s) dépassent la limite de Windows "
              f"({LIMITE_CHEMIN} caractères) :")
        for n, c in longs:
            print(f"  {n} caractères : {c}")
        print("Raccourcir le nom des dossiers en cause, ou activer les chemins longs de Windows, puis relancer.")
        raise SystemExit(1)
    for o, copie, _ in fichiers:
        if o in modifies or o in disparus:
            os.makedirs(os.path.dirname(o), exist_ok=True)
            shutil.copy2(copie, o)
    if ajoutes:
        mis_de_cote = os.path.join(cible, "mis-de-cote-" + datetime.datetime.now().strftime("%Y%m%d-%H%M%S"))
        os.makedirs(mis_de_cote)
        lignes = []
        for k, f in enumerate(ajoutes, 1):
            nom_court = nom_mis_de_cote(k, f)
            shutil.move(f, os.path.join(mis_de_cote, nom_court))
            lignes.append(f"{nom_court}\t{f}")
        with open(os.path.join(mis_de_cote, "liste.tsv"), "w", encoding="utf-8") as out:
            out.write("# fichier mis de côté\templacement d'origine\n" + "\n".join(lignes) + "\n")
        print(f"Fichiers ajoutés depuis : déplacés (pas supprimés) dans {mis_de_cote} (origines : liste.tsv)")
    print(f"Fichiers remis : {len(modifies) + len(disparus)}")
    if tag:
        for etat, c in g:
            if etat.startswith("A"):
                git(depot, "rm", "-q", "--", c)
            else:
                git(depot, "checkout", tag, "--", c)
        if g:
            git(depot, "-c", "user.name=La gardienne", "-c", "user.email=gardienne@local",
                "commit", "-q", "-m", f"Retour au point {nom} (marqueur {tag})")
        print(f"modele/ : {len(g)} fichiers remis au marqueur {tag} (journaux gardés), enregistré dans git")
    print("Ensuite : python modele/client/controle.py --toutes, puis python modele/generer_registre.py")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser()
    p.add_argument("action", choices=["creer", "verifier", "appliquer"])
    p.add_argument("nom")
    p.add_argument("--sources")
    p.add_argument("--tag")
    p.add_argument("--oui", action="store_true")
    p.add_argument("--essai", action="store_true", help="creer : montre sans rien écrire")
    a = p.parse_args()
    if a.action == "creer":
        (essai_creer if a.essai else creer)(a.nom, lire_sources(a.sources), a.tag)
    elif a.action == "verifier":
        verifier(a.nom)
    elif not a.oui:
        sys.exit("Ajouter --oui pour appliquer (lancer d'abord « verifier »).")
    else:
        appliquer(a.nom)


if __name__ == "__main__":
    main()
