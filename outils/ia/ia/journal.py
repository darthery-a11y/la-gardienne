"""Journal de mesures : une ligne JSON par appel, jamais de contenu (ni texte envoyé, ni réponse)."""
import datetime as dt
import json
import secrets
import string
from collections import defaultdict
from pathlib import Path

from .fichiers import verrou

CHAMPS_PERMIS = {"type", "plafond", "id", "date", "tache", "classe", "service", "modele", "duree", "entree_car", "sortie_car",
                 "tokens_entree", "tokens_sortie", "statut", "code", "bascules", "ecartes", "refus", "masques",
                 "citations_validees", "note", "lignes", "lignes_ok",
                 "fichiers_envoyes", "fichiers_supprimes",
                 # médias (lot C2) : dimensions, réglages et nom de voix, jamais la consigne ni le texte lu
                 "format", "largeur", "hauteur", "pas", "unites_cf", "voix", "duree_audio",
                 # sous-titres et contrôle de la voix (lot C3) : des comptes, jamais les mots
                 "mots", "ecarts",
                 # contrôle d'image (lot C6) : des comptes, jamais la consigne ni les descriptions
                 "defauts", "defauts_graves", "essais", "meilleur_essai", "avis"}


def nouvel_id() -> str:
    """Horodatage à la seconde + 5 lettres tirées au hasard (11,8 millions de combinaisons par seconde)."""
    return dt.datetime.now().strftime("%Y%m%d-%H%M%S-") + "".join(secrets.choice(string.ascii_lowercase) for _ in range(5))


class Journal:
    def __init__(self, chemin: Path):
        self.chemin = Path(chemin)

    def ecrire(self, **ligne):
        inconnus = set(ligne) - CHAMPS_PERMIS
        if inconnus:  # garde-fou : rien d'autre que des mesures
            raise ValueError(f"champ non permis dans le journal : {inconnus}")
        ligne.setdefault("type", "appel")
        ligne.setdefault("date", dt.datetime.now().isoformat(timespec="seconds"))
        donnees = (json.dumps(ligne, ensure_ascii=False) + "\n").encode("utf-8")
        # Plusieurs sessions écrivent en même temps : verrou entre processus, puis une seule écriture en fin de fichier.
        with verrou(self.chemin.with_name(self.chemin.name + ".verrou")):
            with open(self.chemin, "ab") as fh:
                fh.write(donnees)

    def lignes(self):
        if not self.chemin.exists():
            return []
        out = []
        with open(self.chemin, encoding="utf-8") as fh:
            for l in fh:
                l = l.strip()
                if l:
                    try:
                        out.append(json.loads(l))
                    except json.JSONDecodeError:
                        pass
        return out

    def ids(self) -> set:
        return {l.get("id") for l in self.lignes() if l.get("type") == "appel"}

    def bilan(self, depuis_jours: int = 30) -> str:
        limite = dt.datetime.now() - dt.timedelta(days=depuis_jours)
        lignes = self.lignes()
        notes = {l["id"]: l["note"] for l in lignes if l.get("type") == "note"}
        appels = [l for l in lignes if l.get("type") == "appel" and dt.datetime.fromisoformat(l["date"]) >= limite]
        if not appels:
            return f"Aucun appel depuis {depuis_jours} jours."
        par = defaultdict(lambda: defaultdict(list))
        echecs_modele = defaultdict(int)
        for a in appels:
            par[("tâche", a.get("tache"))][a["statut"] == "ok"].append(a)
            for m in sorted(set(filter(None, (a.get("modele") or "").split(",")))):
                par[("modèle", m)][a["statut"] == "ok"].append(a)
            for b in a.get("bascules") or []:
                echecs_modele[b.split(" : ")[0]] += 1
        out = [f"Bilan sur {depuis_jours} jours : {len(appels)} appels."]
        for genre in ("tâche", "modèle"):
            colonne = "bascules" if genre == "tâche" else "échecs avant bascule"
            out.append(f"\nPar {genre} : nom | appels | réussis | {colonne} | durée moyenne | utile / noté")
            noms = {n for (g, n) in par if g == genre}
            if genre == "modèle":
                noms |= set(echecs_modele)
            for nom in sorted(noms, key=str):
                groupes = par.get((genre, nom), {True: [], False: []})
                tous = groupes[True] + groupes[False]
                ok = len(groupes[True])
                if genre == "tâche":
                    basc = sum(len(a.get("bascules") or []) for a in tous)
                else:
                    basc = echecs_modele.get(nom, 0)
                durees = [a["duree"] for a in groupes[True] if a.get("duree")]
                dm = f"{sum(durees) / len(durees):.1f} s" if durees else "—"
                notees = [notes[a["id"]] for a in tous if a.get("id") in notes]
                utiles = sum(1 for n in notees if n == "utile")
                ligne = f"  {nom} | {len(tous)} | {ok} | {basc} | {dm} | {utiles} / {len(notees)}"
                cit = [a["citations_validees"] for a in tous if a.get("citations_validees") is not None]
                if cit:
                    ligne += f" | citations validées en moyenne : {100 * sum(cit) / len(cit):.0f} %"
                out.append(ligne)
        echecs = defaultdict(int)
        for a in appels:
            if a["statut"] != "ok":
                echecs[a["statut"]] += 1
        if echecs:
            out.append("\nÉchecs : " + ", ".join(f"{k} ×{v}" for k, v in echecs.items()))
        refus = defaultdict(int)
        for a in appels:
            for r in a.get("refus") or []:
                refus[r] += 1
        if refus:
            out.append("Raisons quand aucun service ne répond : "
                       + ", ".join(f"{k} ×{v}" for k, v in sorted(refus.items(), key=lambda x: -x[1])))
        return "\n".join(out)
