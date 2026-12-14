"""Relevé des observations sur les règles des modules (examens 15/30/60 j).

Usage : python releve_observations.py [--jours 30] [--jamais] [--date JJ/MM/AAAA] [--modele DIR]
Lit modele/observations.md (lignes « JJ/MM/AAAA · section · identifiant · effet », tiret de début facultatif ;
règle locale : « JJ/MM/AAAA · section · section[/bot] · L-nn · effet »), les identifiants [X-yy] des sources
(global, fichier lu à la demande, commun, blocs) et les parties « ## CLEARprob » des CLAUDE.local.md des sections
et de leurs bots (dossier parent de la gardienne). Affiche :
  - le nombre d'observations par identifiant ;
  - les observations qui citent un identifiant inconnu (une règle locale se cite « section · L-nn ») ;
  - les lignes d'observation non comprises (format à corriger dans le fichier) ;
  - le nombre de règles des modules jamais citées depuis N jours (liste avec --jamais ; ce n'est pas une mesure
    d'utilité : une règle suivie sans incident ne laisse pas de trace) ;
  - les observations qui signalent une gêne (« gên ») ou une règle non respectée (« non respect ») ;
  - les règles CLEARprob dues à l'examen de 15, 30 ou 60 jours. Format d'une règle CLEARprob :
    « - règle (JJ/MM/AAAA, incident ; ex. 30 j) [L-nn] » ; la première date de la ligne est sa date,
    « ex. N j » le dernier examen fait. Règle sans date ou sans [L-nn] : signalée à compléter.
Ne modifie rien. Code de sortie : 0. Tests : python test_releve.py
"""
import re, sys, argparse
from datetime import datetime, timedelta
from pathlib import Path

MODELE = Path(__file__).resolve().parent
ID_RE = re.compile(r"\[((?:G|C|B-[A-Z]+)-\d{2})\]")
ID_UN = r"[A-Z][A-Z-]*-\d{2}"
CHAMP_ID = re.compile(rf"{ID_UN}(?:\s*(?:,|/|et)\s*{ID_UN})*")
DATE_RE = re.compile(r"\b(\d{2}/\d{2}/\d{4})\b")
LID_RE = re.compile(r"\[(L-\d{2})\]")
EX_RE = re.compile(r"ex\. (15|30|60) j")
PALIERS = (60, 30, 15)


def identifiants(sources):
    ids = set()
    for s in sources:
        if s.exists():
            ids.update(ID_RE.findall(s.read_text(encoding="utf-8")))
    return ids


def observations(fichier):
    """→ (observations lues : [(date, section, identifiant, effet)], lignes non comprises : [texte]).

    Formats acceptés, tiret de début facultatif (la règle « Observations » ne le demande pas) :
      date · section · identifiant · effet                    (règle d'un module)
      date · section · section[/bot] · L-nn · effet           (règle locale, format demandé par /clearprob)
    Toute autre ligne non vide hors titre est rendue comme « non comprise », jamais ignorée en silence.
    """
    obs, rejets = [], []
    if not fichier.exists():
        return obs, rejets
    for ligne in fichier.read_text(encoding="utf-8").splitlines():
        s = ligne.strip()
        if not s or s.startswith("#"):
            continue
        champs = [c.strip() for c in s.lstrip("- ").split("·")]
        try:
            date = datetime.strptime(champs[0], "%d/%m/%Y")
        except ValueError:
            rejets.append(s)
            continue
        pos = next((i for i in (2, 3) if i < len(champs) - 1 and CHAMP_ID.fullmatch(champs[i])), None)
        if pos is None:
            rejets.append(s)
            continue
        effet = " · ".join(champs[pos + 1:])
        for i in re.findall(ID_UN, champs[pos]):
            section = champs[2] if pos == 3 and i.startswith("L-") else champs[1]
            obs.append((date, section, i, effet))
    return obs, rejets


def regles_clearprob(racine):
    """→ liste de (section, ligne de règle) des parties « ## CLEARprob » des sections et de leurs bots."""
    out = []
    if not racine.is_dir():
        return out
    fichiers = sorted(racine.glob("*/CLAUDE.local.md")) + sorted(racine.glob("*/*/CLAUDE.local.md"))
    for f in fichiers:
        section = f.parent.relative_to(racine).as_posix()
        dedans = False
        for ligne in f.read_text(encoding="utf-8").splitlines():
            if ligne.startswith("#") or ligne.startswith("@"):
                dedans = ligne.startswith("## CLEARprob")
                continue
            if dedans and ligne.startswith("- "):
                out.append((section, ligne[2:].strip()))
    return out


def examens(regles, aujourdhui):
    """→ (dues : [(section, id, âge, palier, début)], à compléter : [(section, début, manque)])."""
    dues, incompletes = [], []
    for section, r in regles:
        d, lid = DATE_RE.search(r), LID_RE.search(r)
        debut = r[:60]
        if not d or not lid:
            manque = " et ".join(m for m, ok in (("date", d), ("identifiant [L-nn]", lid)) if not ok)
            incompletes.append((section, debut, manque))
            if not d:
                continue
        age = (aujourdhui - datetime.strptime(d.group(1), "%d/%m/%Y")).days
        fait = max([int(x) for x in EX_RE.findall(r)] or [0])
        for p in PALIERS:
            if age >= p and fait < p:
                dues.append((section, lid.group(1) if lid else "sans id", age, p, debut))
                break
    return dues, incompletes


def releve(modele, jours, aujourdhui):
    sources = [modele / "comportement-general" / "CLAUDE-global.md",
               modele / "comportement-general" / "regles-a-la-demande.md", modele / "commun" / "CLAUDE-commun.md"]
    sources += sorted((modele / "blocs").glob("*.md"))
    ids = identifiants(sources)
    regles = regles_clearprob(modele.parent.parent)
    locaux = {(s, m.group(1)) for s, r in regles for m in [LID_RE.search(r)] if m}
    obs, rejets = observations(modele / "observations.md")
    compte, recent = {}, set()
    for date, s, i, _ in obs:
        cle = f"{s} · {i}" if i.startswith("L-") else i
        compte[cle] = compte.get(cle, 0) + 1
        if date >= aujourdhui - timedelta(days=jours):
            recent.add(i)
    inconnus = sorted({(f"{s} · {i}" if i.startswith("L-") else i) for _, s, i, _ in obs
                       if (i.startswith("L-") and (s, i) not in locaux) or (not i.startswith("L-") and i not in ids)})
    jamais = sorted(ids - recent)
    signal = lambda mot: [(d.strftime("%d/%m/%Y"), s, i, e) for d, s, i, e in obs if mot in e.lower()]
    dues, incompletes = examens(regles, aujourdhui)
    return ids, compte, inconnus, jamais, signal("gên"), signal("non respect"), dues, incompletes, rejets


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser()
    p.add_argument("--jours", type=int, default=30)
    p.add_argument("--jamais", action="store_true", help="lister les règles jamais citées (par défaut : leur nombre seul)")
    p.add_argument("--date", help="date du relevé JJ/MM/AAAA (défaut : aujourd'hui)")
    p.add_argument("--modele", help="dossier modele (tests)")
    a = p.parse_args()
    auj = datetime.strptime(a.date, "%d/%m/%Y") if a.date else datetime.now()
    modele = Path(a.modele) if a.modele else MODELE
    ids, compte, inconnus, jamais, genes, nonresp, dues, incompletes, rejets = releve(modele, a.jours, auj)
    print(f"Règles des modules : {len(ids)} · observations : {sum(compte.values())}")
    print("Par identifiant : " + (", ".join(f"{i}={n}" for i, n in sorted(compte.items())) or "aucune"))
    print("Identifiants inconnus : " + (", ".join(inconnus) or "aucun"))
    print(f"Lignes d'observation non comprises, à corriger dans observations.md ({len(rejets)}) :")
    for r in rejets:
        print("  - " + r[:120])
    # Une règle suivie sans incident ne laisse pas de trace : ce nombre ne mesure pas l'utilité (PROTOCOLE, retrait).
    print(f"Jamais citées depuis {a.jours} j ({len(jamais)})"
          + (" : " + (", ".join(jamais) or "aucune") if a.jamais else " ; liste : option --jamais"))
    for titre, liste in (("Gênes signalées", genes), ("Règles non respectées (à reformuler)", nonresp)):
        print(f"{titre} ({len(liste)}) :")
        for g in liste:
            print("  - " + " · ".join(g))
    print(f"Règles CLEARprob dues à l'examen ({len(dues)}) :")
    for s, i, age, pal, debut in dues:
        print(f"  - {s} · {i} · {age} j · examen {pal} j · {debut}")
    print(f"Règles CLEARprob à compléter ({len(incompletes)}) :")
    for s, debut, manque in incompletes:
        print(f"  - {s} · manque {manque} · {debut}")


if __name__ == "__main__":
    main()
