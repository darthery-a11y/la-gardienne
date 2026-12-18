"""Mesure du nettoyeur sur le jeu construit.

Usage : python tests/mesurer_nettoyeur.py [--jeu reglage|controle|controle4] [--seuil 0.3] [--sans-modele] [--detail]

Un élément attendu compte comme masqué si aucun de ses mots significatifs ne reste dans le texte nettoyé
(mots à majuscule de 3 lettres ou plus, hors titres ; tous les mots de 3 lettres ou plus si l'élément est en
minuscules ; la chaîne entière pour une forme reconnaissable). Mesure stricte : un nom de famille resté seul
compte comme un échec.

Ouvrir la classe B : `--jeu controle` puis `--jeu controle4` ; seulement si les deux rendent `_seuils_atteints: true`
(formes et liste 100 %, noms inconnus 95 % au moins), mettre `classe_B_ouverte = true` dans services.toml.
Le modèle de détection est téléchargé au premier lancement (environ 1,2 Go).
"""
import argparse
import json
import re
import sys
import time
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent))
sys.path.insert(0, str(ICI))

from ia.nettoyeur import ETIQUETTE, Nettoyeur, motif_souple  # noqa: E402
from jeu_nettoyeur import CONTROLE, CONTROLE_4, REGLAGE, analyser  # noqa: E402

VIDES = {"les", "des", "the", "saint", "sainte", "mme", "madame", "monsieur", "maître", "maitre", "docteur", "mamie",
         "aucun", "dr", "mlle", "mr", "pr", "me"}  # « mlle » ajouté après le contrôle n°2 (oubli de la mesure)
INCONNUS = {"P": "personnes", "L": "lieux", "O": "organisations", "A": "adresses"}


def significatifs(genre, s):
    if genre == "F":
        return [s]
    mots = [w for w in re.split(r"[\s\-,.]+", s) if len(w) >= 3]
    maj = [w for w in mots if w[0].isupper() and w.lower() not in VIDES]
    return maj if maj else [w for w in mots if w.lower() not in VIDES]


def present(mot, texte):
    return re.search(motif_souple(mot), texte) is not None


def mesurer(jeu, seuil, modele=True, detail=False):
    stats = {}
    rates, bloques, exacts, t0 = [], 0, 0, time.time()
    for brut in jeu:
        texte, attendus = analyser(brut)
        n = Nettoyeur(ICI / "noms-test.txt", seuil=seuil, modele=modele)
        net = n.masquer(texte)
        if n.verifier(net):
            bloques += 1
        # réversibilité : plus aucune étiquette après rétablissement ; texte identique sauf variantes regroupées
        rendu = n.retablir(net)
        assert not ETIQUETTE.search(rendu), "étiquette non rétablie"
        exacts += rendu == texte
        for genre, s in attendus:
            cat = "neutres" if genre == "=" else ("formes" if genre == "F" else ("liste" if genre == "N" else INCONNUS[genre]))
            ok, total = stats.get(cat, (0, 0))
            if genre == "=":
                bon = present(s, net)
            else:
                bon = not any(present(m, net) for m in significatifs(genre, s))
            stats[cat] = (ok + bon, total + 1)
            if not bon:
                rates.append((cat, s, net))
    inc = [stats.get(c, (0, 0)) for c in INCONNUS.values()]
    stats["noms inconnus (total)"] = (sum(a for a, _ in inc), sum(b for _, b in inc))
    res = {k: {"masqués": a, "total": b, "taux": round(100 * a / b, 1) if b else None} for k, (a, b) in stats.items()}
    res["_textes"] = len(jeu)
    res["_bloques_seconde_passe"] = bloques
    res["_retablis_a_l_identique"] = exacts
    res["_duree_s"] = round(time.time() - t0, 1)
    if detail:
        res["_rates"] = [f"{c} : {s}" for c, s, _ in rates]
    return res


def seuils_atteints(res):
    return (res["formes"]["taux"] == 100.0 and res["liste"]["taux"] == 100.0
            and res["noms inconnus (total)"]["taux"] >= 95.0)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--jeu", choices=["reglage", "controle", "controle4"], default="reglage")
    p.add_argument("--seuil", type=float, default=0.3)
    p.add_argument("--sans-modele", action="store_true")
    p.add_argument("--detail", action="store_true")
    a = p.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    r = mesurer({"reglage": REGLAGE, "controle": CONTROLE, "controle4": CONTROLE_4}[a.jeu], a.seuil, not a.sans_modele, a.detail)
    r["_seuils_atteints"] = seuils_atteints(r)
    print(json.dumps(r, ensure_ascii=False, indent=1))
