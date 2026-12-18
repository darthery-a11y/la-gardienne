"""Recalcul du coefficient k de la formule d'estimation, à partir des lignes d'estimations.md.
Expérimental : la méthode d'estimation change encore ; k et ses valeurs de départ sont des valeurs d'origine,
à régler par l'usage (ORIGINE.md).

Usage : python recalcul_k.py [--fichier estimations.md] [--k0 1.5] [--n0 1]
  --fichier : fichier des estimations (défaut : estimations.md à côté de ce script)
  --k0, --n0 : valeur de départ de k et nombre de mesures qu'elle représente (défaut : 1,5 et 1,
               valeurs d'origine, voir ORIGINE.md : des choix, pas des mesures). --n0 0 : k ne dépend que des lignes.

Le script n'écrit rien : il affiche le k proposé, que la gardienne soumet à l'utilisateur avant de
l'écrire dans la partie Estimation de regles-a-la-demande.md.

Format d'une ligne (en tête d'estimations.md), champs séparés par « · » :
  JJ/MM/AAAA · section · modèle · type · tâche · appels prévus / réels · tours prévus / réels ·
  contexte début / fin · bas – haut sans k · réel · r = réel ÷ haut sans k
Méthode : k ← (k × n + r) ÷ (n + 1), ligne par ligne, dans l'ordre du fichier.
r est lu dans le dernier champ (« r = 1,58 ») ; à défaut, calculé : réel ÷ haut sans k.
Une ligne qui contient le mot « exclue » est affichée mais n'entre pas dans le calcul, même si son format est incomplet.
Une ligne datée qui ne suit pas le format est signalée comme « non comprise ».
Une ligne provisoire (« à compléter », écrite par estimer.py --noter) est signalée « réel absent » (code 1).
k par type : moyenne des r d'un type qui a au moins 5 lignes retenues (lue aussi par estimer.py).
Tests : python test_recalcul_k.py
"""
import argparse
import re
import sys
from pathlib import Path

ICI = Path(__file__).resolve().parent
DATE = re.compile(r"^-?\s*(\d\d/\d\d/\d{4})\s*·")
A_COMPLETER = "à compléter"
SEUIL_TYPE = 5
NOMBRE = re.compile(r"(\d[\d\s  ]*(?:[.,]\d+)?)\s*(M|millions?)?", re.IGNORECASE)


def nombre(texte):
    """Premier nombre d'un champ : « 1 140 000 », « 60 000 (estimé) », « 1,58 », « 1,1 M »."""
    m = NOMBRE.search(texte)
    if not m:
        return None
    brut = re.sub(r"[\s  ]", "", m.group(1)).replace(",", ".")
    try:
        v = float(brut)
    except ValueError:
        return None
    return v * 1_000_000 if m.group(2) else v


def lire_ligne(ligne):
    """Renvoie un dict (date, section, modele, type, r, exclue) ou None si la ligne n'est pas comprise."""
    champs = [c.strip() for c in re.sub(r"^-\s*", "", ligne.strip()).split("·")]
    if len(champs) < 11:
        return None
    r = None
    m = re.search(r"r\s*=\s*([\d.,]+)", champs[10])
    if m:
        r = nombre(m.group(1))
    if r is None:
        reel = nombre(champs[9])
        fourchette = re.split(r"\s[–-]\s", champs[8])
        haut = nombre(fourchette[-1]) if len(fourchette) == 2 else None
        if reel is None or not haut:
            return None
        r = reel / haut
    return {"date": champs[0], "section": champs[1], "modele": champs[2], "type": champs[3],
            "tache": champs[4], "r": r, "exclue": "exclue" in ligne.lower()}


def recalculer(lignes, k0=1.5, n0=1, attente=None):
    """attente : liste remplie des lignes provisoires (réel « à compléter », écrites par estimer.py --noter)."""
    k, n = k0, n0
    retenues, exclues, incomprises = [], [], []
    for num, ligne in enumerate(lignes, 1):
        if not DATE.match(ligne):
            continue
        if A_COMPLETER in ligne and "exclue" not in ligne.lower():
            if attente is not None:
                attente.append((num, ligne.strip()))
            continue
        d = lire_ligne(ligne)
        if d is None and "exclue" in ligne.lower():
            d = {"date": DATE.match(ligne).group(1), "r": None, "exclue": True}
        if d is None:
            incomprises.append((num, ligne.strip()))
            continue
        d["ligne"] = num
        if d["exclue"]:
            exclues.append(d)
            continue
        k = (k * n + d["r"]) / (n + 1)
        n += 1
        retenues.append(d)
    return k, n, retenues, exclues, incomprises


def moyennes(retenues, cle):
    groupes = {}
    for d in retenues:
        groupes.setdefault(d[cle], []).append(d["r"])
    return {g: (sum(v) / len(v), len(v)) for g, v in sorted(groupes.items())}


def virgule(x, chiffres=2):
    return f"{x:.{chiffres}f}".replace(".", ",")


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description="Recalcul du coefficient k (estimations.md).")
    p.add_argument("--fichier", default=str(ICI / "estimations.md"))
    p.add_argument("--k0", type=float, default=1.5)
    p.add_argument("--n0", type=int, default=1)
    a = p.parse_args(argv)
    f = Path(a.fichier)
    if not f.is_file():
        print(f"Fichier introuvable : {f}")
        return 2
    attente = []
    k, n, retenues, exclues, incomprises = recalculer(f.read_text(encoding="utf-8").splitlines(), a.k0, a.n0,
                                                      attente)
    print(f"Départ : k = {virgule(a.k0)} ({a.n0} mesure(s))")
    for d in retenues:
        print(f"  l. {d['ligne']} · {d['date']} · {d['section']} · {d['type']} · r = {virgule(d['r'])}")
    for d in exclues:
        print(f"  l. {d['ligne']} · exclue du calcul" + (f" · r = {virgule(d['r'])}" if d["r"] is not None else ""))
    for num, ligne in incomprises:
        print(f"  l. {num} · non comprise : {ligne[:80]}")
    for num, ligne in attente:
        print(f"  l. {num} · réel absent (ligne provisoire à compléter) : {ligne[:80]}")
    print(f"k proposé : {virgule(k)} ({n} mesure(s), dont {len(retenues)} ligne(s) retenue(s))")
    if len(retenues) >= 2:
        for cle, nom in (("type", "type"), ("modele", "modèle")):
            groupes = moyennes(retenues, cle)
            if len(groupes) > 1:
                print(f"r moyen par {nom} : " + " ; ".join(f"{g} {virgule(m)} ({c})" for g, (m, c) in groupes.items()))
        par_type = {g: m for g, (m, c) in moyennes(retenues, "type").items() if c >= SEUIL_TYPE}
        if par_type:
            print(f"k par type (au moins {SEUIL_TYPE} mesures, utilisé par estimer.py) : "
                  + " ; ".join(f"{g} {virgule(m)}" for g, m in par_type.items()))
    if not retenues:
        print("Aucune ligne retenue : k inchangé.")
    return 1 if incomprises or attente else 0


if __name__ == "__main__":
    sys.exit(main())
