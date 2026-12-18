"""Nettoyeur de la classe B : quatre couches, remplacement réversible, table en mémoire seulement.

1. liste personnelle (remplacement exact, variantes générées) ;
2. formes reconnaissables (expressions de recherche) ;
3. modèle local de détection (GLiNER2, processeur) ;
4. seconde passe des couches 1 à 3 sur le texte nettoyé : s'il reste quelque chose, `verifier` le signale.
"""
import re
import unicodedata
from pathlib import Path

ETIQUETTE = re.compile(r"\[([A-Z]+(?:_[A-Z]+)*_\d+)\]")
ETIQUETTE_NUE = re.compile(r"\b([A-Z]+(?:_[A-Z]+)*_\d+)\b")
# étiquette recopiée en minuscules par l'IA (« [personne_1] ») : rétablie aussi
ETIQUETTE_SOUPLE = re.compile(r"\[([A-Za-z]+(?:_[A-Za-z]+)*_\d+)\]")

# ------------------------------------------------------------------ couche 1 : liste personnelle

ACCENTS = {"a": "aàâäáãå", "e": "eéèêë", "i": "iîïíì", "o": "oôöóòõ", "u": "uùûüú", "c": "cç", "y": "yÿ", "n": "nñ"}
TITRES = {"m", "mme", "mlle", "mr", "dr", "me", "pr", "docteur", "madame", "monsieur", "maitre", "professeur"}
# mots d'en-tête que le modèle prend parfois pour un nom, ignorés par la seconde passe seulement
ORDINAIRES = {"iban", "rib", "tel", "contact", "objet", "adresse", "courriel", "mail", "email", "de", "a", "fax"}
# mots de parenté (forme sans accents) : ne désignent personne à eux seuls, mais portent le sens (« Mamie », « tonton »)
PARENTE = {"mamie", "mamy", "mami", "papi", "papy", "meme", "pepe", "maman", "papa", "tonton", "tata", "tatie", "tante",
           "oncle", "cousin", "cousine", "grand-mere", "grand-pere", "parrain", "marraine", "filleul", "filleule",
           "frere", "soeur", "fils", "fille", "neveu", "niece", "mari", "epouse", "epoux", "belle-mere", "beau-pere",
           "petit", "petite", "bebe"}
# petits mots de liaison qui peuvent ouvrir une zone trouvée par le modèle (« de Rosporden », « d'Hervé »)
LIAISONS = {"de", "du", "des", "d", "l", "la", "le", "les", "a", "au", "aux", "chez"}


def sans_accents(s):
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


def motif_souple(s):
    """Expression qui trouve `s` quelles que soient la casse, les accents et les séparateurs (espace, tiret, apostrophe)."""
    out = []
    for c in s:
        b = sans_accents(c).lower()
        if c in " -'’ ":
            out.append(r"[\s\-'’]+")
        elif b in ACCENTS:
            out.append("[" + ACCENTS[b] + ACCENTS[b].upper() + "]")
        elif b.isalpha():
            out.append("[" + b + b.upper() + "]")
        else:
            out.append(re.escape(c))
    # pas collé à une autre lettre ou un chiffre
    return r"(?<![\w])" + "".join(out) + r"(?![\w])"


def variantes(nom, genre):
    v = {nom}
    mots = nom.split()
    if genre == "PERSONNE" and len(mots) >= 2:
        prenom, famille = mots[0], " ".join(mots[1:])
        v |= {prenom, famille}
        v |= {w for w in mots[1:] if len(w) >= 3}
        initiale = prenom[0]
        v |= {f"{initiale}. {famille}", f"{initiale}.{famille}"}
        if "-" in prenom:  # Jean-Marc → J.-M.
            ini = ".-".join(p[0] for p in prenom.split("-")) + "."
            v |= {f"{ini} {famille}"}
        v.add(f"{famille} {prenom}")
    return {x for x in v if len(sans_accents(x).replace(" ", "")) >= 3 and sans_accents(x).lower() not in TITRES}


def lire_liste(chemin):
    entrees = []
    p = Path(chemin)
    if not p.is_file():
        return entrees
    for ligne in p.read_text(encoding="utf-8-sig").splitlines():
        ligne = ligne.strip()
        if not ligne or ligne.startswith("#"):
            continue
        if "|" in ligne:
            nom, genre = (x.strip() for x in ligne.split("|", 1))
        else:
            nom, genre = ligne, "PERSONNE"
        genre = re.sub(r"[^A-Z_]", "", sans_accents(genre).upper()) or "PERSONNE"
        if nom:
            entrees.append((nom, genre))
    return entrees


# ------------------------------------------------------------------ couche 2 : formes reconnaissables

MOIS = r"(?:janvier|f[ée]vrier|mars|avril|mai|juin|juillet|ao[uû]t|septembre|octobre|novembre|d[ée]cembre)"
DATE = rf"(?:\d{{1,2}}[/.\-]\d{{1,2}}[/.\-]\d{{2,4}}|\d{{1,2}}(?:er)?\s+{MOIS}\s+\d{{4}}|\d{{4}}-\d{{2}}-\d{{2}})"
FORMES = [
    ("COURRIEL", re.compile(r"[\w.+\-]+@[\w\-]+(?:\.[\w\-]+)+", re.I)),
    ("URL", re.compile(r"(?:https?://|www\.)[^\s<>\"'«»]+[^\s<>\"'«».,;:!?)\]]", re.I)),
    ("IBAN", re.compile(r"\b[A-Z]{2}\d{2}(?:[ ]?[A-Z0-9]{4}){2,7}(?:[ ]?[A-Z0-9]{1,4})?\b")),
    ("NUMERO_SECU", re.compile(r"(?<!\d)[12][ .]?\d{2}[ .]?(?:0[1-9]|1[0-2]|[2-9]\d)[ .]?(?:\d{2}|2[AB])[ .]?\d{3}[ .]?\d{3}(?:[ .]?\d{2})?(?!\d)")),
    ("TELEPHONE", re.compile(r"(?<![\w+])(?:(?:\+|00)\d{1,3}[\s.\-]?(?:\(0\)[\s.\-]?)?\d{1,4}(?:[\s.\-]?\d{2,4}){2,5}|0[1-9](?:[\s.\-]?\d{2}){4})(?!\d)")),
    ("IP", re.compile(r"(?<![\d.])(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)(?!\d|\.\d)"
                      r"|(?<![:\w])(?:[0-9a-fA-F]{1,4}:){3,7}[0-9a-fA-F]{1,4}(?![:\w])"
                      r"|(?<![:\w])[0-9a-fA-F]{1,4}(?::[0-9a-fA-F]{0,4})*::[0-9a-fA-F:]*(?![:\w])")),
    ("CODE_POSTAL", re.compile(r"(?<![\w])\d{5}(?=\s+[A-ZÀ-Ö][a-zà-ö])|(?<![\w])(?:F-|CP\s*:?\s*)\d{5}(?![\w])")),
    ("PLAQUE", re.compile(r"\b[A-HJ-NP-TV-Z]{2}[\- ]?\d{3}[\- ]?[A-HJ-NP-TV-Z]{2}\b")),
    # chemin complet (les dossiers suivants peuvent aussi porter des noms)
    ("CHEMIN", re.compile(r"(?:[A-Za-z]:[\\/](?:Users|Utilisateurs|Documents and Settings)[\\/]|/(?:home|Users)/)"
                          r"[^\s\"'<>|«»]*[^\s\"'<>|«».,;:!?)]", re.I)),
]
# date de naissance : seule la date est masquée, quand le contexte l'annonce
NAISSANCE = re.compile(rf"(?<![\w])(?:n[ée]e?s?|naissance|DDN|anniversaire|birth)(?![\w])[^.\n\d]{{0,40}}?(?P<d>{DATE})", re.I)


def formes(texte):
    spans = []
    for genre, rx in FORMES:
        for m in rx.finditer(texte):
            spans.append((m.start(), m.end(), genre))
    for m in NAISSANCE.finditer(texte):
        spans.append((m.start("d"), m.end("d"), "DATE_NAISSANCE"))
    return spans


# ------------------------------------------------------------------ couche 3 : modèle local

MODELE = "fastino/gliner2-privacy-filter-PII-multi"
ETIQUETTES_MODELE = {
    "full_name": "PERSONNE", "person": "PERSONNE", "first_name": "PERSONNE", "last_name": "PERSONNE",
    "street_address": "ADRESSE", "city": "LIEU", "location": "LIEU",
    "company": "ORGANISATION", "organization": "ORGANISATION",
}
_modele = None


def detecteur():
    global _modele
    if _modele is None:
        import logging
        import os
        import warnings
        os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
        os.environ.setdefault("TRANSFORMERS_VERBOSITY", "error")
        logging.getLogger("transformers").setLevel(logging.ERROR)
        warnings.filterwarnings("ignore")
        try:
            from gliner2 import AutoExtractor
        except ImportError:   # installation légère (classe A seulement) : rien n'est envoyé
            from . import RefusClasse
            raise RefusClasse("classe B indisponible : modèle de détection non installé (installation légère). "
                              "Installer requirements-classe-b.txt (voir MODE-EMPLOI.md) ou traiter par Claude.")
        # hors ligne si le modèle est déjà sur le disque : aucun appel réseau à chaque lancement
        os.environ["HF_HUB_OFFLINE"] = "1"
        try:
            _modele = AutoExtractor.from_pretrained(MODELE)
        except Exception:
            os.environ["HF_HUB_OFFLINE"] = "0"   # premier lancement : téléchargement (environ 0,8 Go)
            import huggingface_hub.constants as hc
            hc.HF_HUB_OFFLINE = False
            _modele = AutoExtractor.from_pretrained(MODELE)
    return _modele


def morceaux(texte, taille=1200):
    """Découpe en morceaux d'au plus `taille` caractères, aux fins de paragraphe ou de phrase. Rend (début, texte)."""
    out, debut = [], 0
    while debut < len(texte):
        fin = min(len(texte), debut + taille)
        if fin < len(texte):
            coupe = max(texte.rfind("\n", debut, fin), texte.rfind(". ", debut, fin))
            if coupe > debut + taille // 3:
                fin = coupe + 1
        out.append((debut, texte[debut:fin]))
        debut = fin
    return out


def modele_local(texte, seuil):
    spans = []
    det = detecteur()
    for debut, bout in morceaux(texte):
        if not bout.strip():
            continue
        r = det.extract_entities(bout, list(ETIQUETTES_MODELE), include_spans=True, include_confidence=True,
                                 threshold=seuil)
        for etiquette, trouves in r.get("entities", {}).items():
            for e in trouves:
                if isinstance(e, dict) and "start" in e:
                    spans.append((debut + e["start"], debut + e["end"], ETIQUETTES_MODELE.get(etiquette, "NOM")))
    return spans


# ------------------------------------------------------------------ assemblage

TITRE_DEVANT = re.compile(r"^(?:(?:m|mme|mlle|mr|dr|me|pr|docteur|madame|monsieur|ma[iî]tre|professeur)\.?\s+)+", re.I)


class Nettoyeur:
    def __init__(self, liste=None, seuil=0.3, modele=True):
        self.seuil = seuil
        self.avec_modele = modele
        self.motifs = []  # (expression, genre, nom canonique)
        for nom, genre in lire_liste(liste) if liste else []:
            for v in sorted(variantes(nom, genre), key=len, reverse=True):
                self.motifs.append((re.compile(motif_souple(v)), genre, nom))
        self.table = {}      # étiquette -> texte d'origine (en mémoire seulement)
        self._inverse = {}   # clé normalisée -> étiquette
        self._compte = {}

    # -- détection
    def _liste(self, texte):
        return [(m.start(), m.end(), genre, canon) for rx, genre, canon in self.motifs for m in rx.finditer(texte)]

    def detecter(self, texte, minuscules=True):
        """Toutes les zones à masquer : (début, fin, genre, clé de regroupement). Priorité : liste > formes > modèle.
        minuscules=False : ignorer les zones du modèle sans aucune majuscule (consigne de `classer`, dont les
        catégories, « famille », « travail », sont parfois prises pour des noms) ; liste et formes restent entières."""
        zones = [(a, b, g, c, 0) for a, b, g, c in self._liste(texte)]
        zones += [(a, b, g, None, 1) for a, b, g in formes(texte)]
        if self.avec_modele:
            trouves = [(a, b, g, None, 2) for a, b, g in modele_local(texte, self.seuil)
                       if minuscules or re.search(r"[A-ZÀ-ÖØ-Þ]", texte[a:b])]
            zones += trouves
            # propagation : un nom détecté une fois est masqué partout, ainsi que ses mots (nom de famille seul…)
            vus = set()
            for a, b, g, _, _ in trouves:
                s = TITRE_DEVANT.sub("", texte[a:b]).strip()
                candidats = {s}
                if g == "PERSONNE":
                    candidats |= {w for w in re.split(r"[\s]+", s) if len(w) >= 3 and w[0].isupper()}
                for c in candidats:
                    if len(c) < 3 or c.lower() in vus or sans_accents(c).lower() in TITRES | PARENTE:
                        continue
                    vus.add(c.lower())
                    for m in re.finditer(motif_souple(c), texte):
                        zones.append((m.start(), m.end(), g, None, 3))
        zones = [self._rogner(self._etendre(z, texte), texte) if z[4] >= 2 else z for z in zones]
        return self._resoudre(zones, texte)

    @staticmethod
    def _etendre(z, texte):
        """Nom trouvé par le modèle : l'étendre aux mots à majuscule qui le touchent (« Sanitaires Dufresne »),
        sauf un titre ou un mot en début de phrase."""
        a, b, g, c, p = z
        while True:
            m = re.search(r"([A-ZÀ-ÖØ-Þ][\w'’\-]+)[  ]+$", texte[:a])
            if not m or sans_accents(m.group(1)).lower().rstrip(".") in TITRES | ORDINAIRES | PARENTE:
                break
            avant = texte[:m.start(1)]
            if not avant.strip() or re.search(r"[.!?:;\n«\"(]\s*$", avant):
                break
            a = m.start(1)
        while True:
            m = re.match(r"[  ]+([A-ZÀ-ÖØ-Þ][\w'’\-]+)", texte[b:])
            if not m or sans_accents(m.group(1)).lower() in TITRES | ORDINAIRES | PARENTE:
                break
            b = b + m.end(1)
        return (a, b, g, c, p)

    @staticmethod
    def _rogner(z, texte):
        """Zone trouvée par le modèle : retirer en tête les mots qui ne désignent personne mais portent le sens,
        pour que l'IA les voie (« le garage [LIEU_1] », « Mamie [PERSONNE_1] », « la mairie de [LIEU_2] »).
        Retirés : titre, mot de parenté, petit mot de liaison en minuscules (« Le » de « Le Roux » reste) ; mot en minuscules si la zone n'est pas une personne,
        ou s'il est suivi d'un mot de liaison (« vaccin de Lénaïg »). Jamais si plus aucun mot à majuscule ne reste
        (« pierre lebrun » reste entier) ; un mot en minuscules suivi d'un nom (« jean Dupont ») reste dans une
        zone de personne."""
        a, b, g, c, p = z
        while True:
            s = texte[a:b]
            m = re.match(r"([^\W\d_][\w\-]*)(\.?['’]|\.?[ \u00a0\u202f]+)", s)
            if not m:
                break
            mot, reste = m.group(1), s[m.end():]
            if not re.search(r"[A-ZÀ-ÖØ-Þ]", reste):
                break
            cle = sans_accents(mot).lower()
            suivant = re.match(r"([^\W\d_]+)", reste)
            avant_liaison = bool(suivant) and sans_accents(suivant.group(1)).lower() in LIAISONS
            if not (cle in TITRES | PARENTE
                    or (mot[0].islower() and (cle in LIAISONS or g != "PERSONNE" or avant_liaison))):
                break
            a += m.end()
        return (a, b, g, c, p)

    def _resoudre(self, zones, texte):
        """Fusionne les zones qui se chevauchent ; le genre est celui de la couche la plus sûre."""
        zones.sort(key=lambda z: (z[0], -(z[1] - z[0])))
        out = []
        for a, b, g, c, p in zones:
            if out and a < out[-1][1]:
                pa, pb, pg, pc, pp = out[-1]
                contient = pa <= a and b <= pb           # la zone en place englobe la nouvelle
                englobee = a <= pa and pb <= b           # la nouvelle englobe la zone en place
                if englobee and not contient:
                    pg, pc, pp = g, c, p
                elif not contient and p < pp:
                    pg, pc, pp = g, c, p
                out[-1] = (pa, max(pb, b), pg, pc, pp)
            else:
                out.append((a, b, g, c, p))
        return [(a, b, g, c) for a, b, g, c, _ in out]

    # -- masquage
    def _etiquette(self, genre, original, cle=None):
        k = (genre, cle or sans_accents(TITRE_DEVANT.sub("", original)).lower().strip())
        if k not in self._inverse:
            self._compte[genre] = self._compte.get(genre, 0) + 1
            e = f"{genre}_{self._compte[genre]}"
            self._inverse[k] = e
            self.table[e] = original
        e = self._inverse[k]
        # variantes d'une même entité (« Coralie », « Coralie Moreau ») : une seule étiquette, rétablie dans sa forme la plus complète
        ancien = self.table[e]
        if len(original) > len(ancien) and sans_accents(ancien).lower() in sans_accents(original).lower():
            self.table[e] = original
        return e

    def masquer(self, texte, minuscules=True):
        zones = self.detecter(texte, minuscules)
        for a, b, g, c in sorted(zones, reverse=True):
            original = texte[a:b]
            texte = texte[:a] + "[" + self._etiquette(g, original, c and sans_accents(c).lower()) + "]" + texte[b:]
        return texte

    def verifier(self, texte_net):
        """Seconde passe : ce qui reste à masquer, hors étiquettes. Rend [(genre, texte)] ; ne pas l'afficher."""
        restes = []
        for a, b, g, _ in self.detecter(texte_net):
            zone = texte_net[a:b]
            nu = zone.strip(" .,;:!?'’\"()[]")
            if ETIQUETTE_NUE.fullmatch(nu):
                continue                           # l'étiquette elle-même, lue sans ses crochets
            if sans_accents(nu).lower().rstrip(".") in TITRES | ORDINAIRES | PARENTE:
                continue                           # titre seul ou mot d'en-tête
            if re.fullmatch(r"[a-zà-öø-ÿ'’\-]+(?: [a-zà-öø-ÿ'’\-]+)?", nu):
                continue                           # un ou deux mots en minuscules (« mari », « chez vous », « grand-père »)
            mots = re.split(r"[ '’]+", nu)
            if re.fullmatch(r"[a-zà-öø-ÿ'’\- ]+", nu) and any(w in LIAISONS for w in mots[1:-1]):
                continue                           # nom commun en minuscules, laissé visible par le rognage (« club de judo »)
            if not ETIQUETTE.search(zone) and not ETIQUETTE_NUE.search(zone):
                restes.append((g, zone))          # détection nouvelle, sans étiquette : reste réel
                continue
            # zone qui englobe une étiquette (« marché de [LIEU_1] ») : reste seulement si un nom propre
            # ou un nombre subsiste à côté de l'étiquette
            bout = ETIQUETTE_NUE.sub(" ", ETIQUETTE.sub(" ", zone))
            bout = " ".join(w for w in bout.split()
                            if sans_accents(w).lower().rstrip(".") not in TITRES | ORDINAIRES | PARENTE)
            # une majuscule en début de phrase (« ! Toute la [PERSONNE_2] ») ne signale pas un nom
            bout = re.sub(r"(^|[.!?…]\s*)[A-ZÀ-ÖØ-Þ][^\W\d_]*", r"\1", bout)
            if re.search(r"(?<![\w])[A-ZÀ-ÖØ-Þ][^\W\d_]{2,}|\d{3,}", bout):
                restes.append((g, zone))
        return restes

    def retablir(self, texte):
        texte = ETIQUETTE_SOUPLE.sub(lambda m: self.table.get(m.group(1).upper(), m.group(0)), texte)
        return ETIQUETTE_NUE.sub(lambda m: self.table.get(m.group(1), m.group(0)), texte)
