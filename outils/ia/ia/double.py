"""Double lecture des valeurs décisives d'une vidéo (`ia regarder --double`).

Constat de l'essai pilote : deux passages de `regarder` sur la même vidéo rendaient des valeurs différentes
(version d'ISO, modèle de clé USB, pourcentage, adresse de site), et `demander` ne voit pas l'image.
Remède : deux lectures par deux modèles vidéo différents ; chaque lecture finit par la liste de ses valeurs
décisives ; comparaison locale (sans appel) des valeurs normalisées ; rendu « concordantes » / « à confirmer ».
"""
import re
import unicodedata

TITRE = "VALEURS DÉCISIVES"
CONSIGNE_VALEURS = (
    f"\n\nTermine par une section qui commence par la ligne « {TITRE} » : une ligne par valeur décisive lue à "
    "l'écran ou entendue (chiffre, version, référence ou modèle d'appareil, adresse de site, nom de fichier, "
    "quantité, mesure, pourcentage, durée, prix), au format « - objet : valeur », la valeur recopiée exactement "
    "telle qu'elle est affichée ou dite, sans l'arrondir ni la corriger. Valeur illisible : « illisible ».")


def _sans_accents(t):
    return "".join(c for c in unicodedata.normalize("NFKD", t) if not unicodedata.combining(c))


# Nombres écrits en lettres (sans accents), remplacés seulement devant une unité ou quand ils forment toute la valeur.
NOMBRES = {"zero": 0, "un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6, "sept": 7,
           "huit": 8, "neuf": 9, "dix": 10, "onze": 11, "douze": 12, "treize": 13, "quatorze": 14, "quinze": 15,
           "seize": 16, "vingt": 20, "trente": 30, "quarante": 40, "cinquante": 50, "soixante": 60, "cent": 100,
           "mille": 1000}
# Unité canonique ← façons de l'écrire (sans accents, minuscules). Une unité n'est reconnue qu'après un nombre.
UNITES = {
    "kg": ["kilogrammes", "kilogramme", "kilos", "kilo", "kg"],
    "mg": ["milligrammes", "milligramme", "mg"],
    "g": ["grammes", "gramme", "gr", "g"],
    "ml": ["millilitres", "millilitre", "ml"],
    "cl": ["centilitres", "centilitre", "cl"],
    "l": ["litres", "litre", "l"],
    "cm": ["centimetres", "centimetre", "cm"],
    "mm": ["millimetres", "millimetre", "mm"],
    "km": ["kilometres", "kilometre", "km"],
    "m": ["metres", "metre", "m"],
    "h": ["heures", "heure", "hrs", "hr", "h"],
    "min": ["minutes", "minute", "mins", "min", "mn"],
    "s": ["secondes", "seconde", "sec", "s"],
    "j": ["jours", "jour", "j"],
    "°c": ["degres celsius", "degre celsius", "degres", "degre", "°c", "°"],
    "%": ["pour cent", "pourcent", "pourcents", "%"],
    "to": ["teraoctets", "teraoctet", "to", "tb"],
    "go": ["gigaoctets", "gigaoctet", "go", "gb", "gio"],
    "mo": ["megaoctets", "megaoctet", "mo", "mb", "mio"],
    "€": ["euros", "euro", "eur", "€"],
}
_FORMES = sorted(((f, c) for c, fs in UNITES.items() for f in fs), key=lambda x: -len(x[0]))
_CANON = {f: c for f, c in _FORMES}
_RE_UNITE = re.compile(r"(\d)\s*(" + "|".join(re.escape(f) for f, _ in _FORMES) + r")(?![a-z0-9])")
_RE_NOMBRE = re.compile(r"\b(" + "|".join(sorted(NOMBRES, key=len, reverse=True)) + r")\b(?=\s*(?:"
                        + "|".join(re.escape(f) for f, _ in _FORMES if f[0].isalpha() and len(f) > 2) + r")\b)")


def _unites(v: str) -> str:
    """« une heure » → « 1h », « 25 grammes » → « 25g », « 32GB » → « 32go » (v déjà sans accents, minuscules)."""
    if v.strip() in NOMBRES:
        return str(NOMBRES[v.strip()])
    v = _RE_NOMBRE.sub(lambda x: str(NOMBRES[x.group(1)]), v)
    return _RE_UNITE.sub(lambda x: x.group(1) + _CANON[x.group(2)], v)


def unites_de(v: str) -> frozenset:
    """Unités canoniques présentes dans une valeur (après un nombre)."""
    n = _unites(re.sub(r"(\d),(\d)", r"\1.\2", _sans_accents(v).lower()))
    return frozenset(c for c in UNITES if re.search(r"\d" + re.escape(c) + r"(?![a-z0-9])", n))


def normaliser(v: str) -> str:
    """Forme comparable : minuscules sans accents, sans espaces ni guillemets, « 2,5 » = « 2.5 »,
    unités et nombres en lettres ramenés à une seule écriture (« une heure » = « 1 h », « 25 grammes » = « 25 g »),
    adresse sans http(s):// ni www. ni barre finale."""
    v = _sans_accents(v).lower().strip()
    v = re.sub(r"^(environ|env\.|~|≈)\s*", "", v)
    v = re.sub(r"(\d),(\d)", r"\1.\2", v)
    v = _unites(v)
    v = re.sub(r"https?://", "", v)
    v = re.sub(r"^www\.", "", v)
    v = re.sub(r"[\s\"'«»`*]", "", v)
    return v.rstrip("/.;,")


def _compact(texte: str) -> str:
    return normaliser(texte.replace("\n", " "))


def valeurs(texte: str):
    """[(objet, valeur)] de la section VALEURS DÉCISIVES (dernière occurrence) ; [] si absente."""
    i = _sans_accents(texte).upper().rfind(_sans_accents(TITRE))
    if i < 0:
        return []
    res = []
    for ligne in texte[i:].splitlines()[1:]:
        x = re.match(r"\s*[-*•]\s*(.+?)\s*:\s*(.+?)\s*$", ligne.replace("**", ""))
        if x and x.group(2).strip().lower() not in ("", "illisible", "aucune", "néant"):
            res.append((x.group(1).strip(), x.group(2).strip()))
    return res


def _mots(t):
    return {w for w in re.findall(r"[a-z0-9]+", _sans_accents(t).lower()) if len(w) > 2}


def _compatibles(v1, v2):
    """Deux valeurs peuvent se faire face si elles ont les mêmes unités, ou si l'une est un nombre nu.
    Évite d'apparier « 32GB, 64GB » (capacités) avec « Kingston DataTraveler G4 » (modèle)."""
    u1, u2 = unites_de(v1), unites_de(v2)
    nu = lambda v: re.fullmatch(r"[\d.,\s]+", v.strip()) is not None
    return u1 == u2 or (not u1 and nu(v1)) or (not u2 and nu(v2))


def _proche(objet, autres, valeur=None):
    """Indice de l'objet le plus proche par les mots communs (et de valeur compatible), ou None."""
    m, meilleur, score = _mots(objet), None, 0.0
    for j, (o, v) in enumerate(autres):
        if not o or (valeur is not None and not _compatibles(valeur, v)):
            continue
        n = _mots(o)
        s = len(m & n) / max(1, min(len(m), len(n)))
        if s > score:
            meilleur, score = j, s
    return meilleur if score >= 0.5 else None


def comparer(texte1: str, texte2: str):
    """Rend (concordantes, a_confirmer).
    concordantes : [(objet, valeur)] — même valeur normalisée dans les deux listes, ou valeur d'au moins 5 signes
    retrouvée telle quelle dans l'autre lecture entière.
    a_confirmer : [(objet, valeur lecture 1 ou None, valeur lecture 2 ou None)]."""
    l1, l2 = valeurs(texte1), valeurs(texte2)
    c1, c2 = _compact(texte1), _compact(texte2)
    n2 = {normaliser(v) for _, v in l2}
    n1 = {normaliser(v) for _, v in l1}

    def retrouvee(v, noms, compact):
        n = normaliser(v)
        return n in noms or (len(n) >= 5 and n in compact)

    concordantes, seules1 = [], []
    for o, v in l1:
        (concordantes if retrouvee(v, n2, c2) else seules1).append((o, v))
    seules2 = [(o, v) for o, v in l2 if not retrouvee(v, n1, c1)]
    a_confirmer, pris = [], set()
    for o, v in seules1:
        j = _proche(o, [("", "") if k in pris else x for k, x in enumerate(seules2)], v)   # déjà appariés : exclus
        if j is not None:
            pris.add(j)
            a_confirmer.append((o, v, seules2[j][1]))
        else:
            a_confirmer.append((o, v, None))
    a_confirmer += [(o, None, v) for j, (o, v) in enumerate(seules2) if j not in pris]
    return concordantes, a_confirmer


def rapport(texte1, modele1, texte2, modele2):
    """Texte rendu par `regarder --double` : valeurs d'abord, lectures complètes ensuite."""
    conc, conf = comparer(texte1, texte2)
    l = [f"# Double lecture : {modele1} et {modele2}",
         "Valeur sûre = même valeur dans les deux lectures. Toute autre valeur est à confirmer (transcription, "
         "recherche web, ou l'utilisateur) avant d'entrer dans une fiche comme sûre.", "",
         f"## Concordantes ({len(conc)})"]
    l += [f"- {o} : {v}" for o, v in conc] or ["- (aucune)"]
    l += ["", f"## À confirmer ({len(conf)})"]
    for o, v1, v2 in conf:
        l.append(f"- {o} : lecture 1 « {v1 or 'absente'} » ; lecture 2 « {v2 or 'absente'} »")
    if not conf:
        l.append("- (aucune)")
    if not valeurs(texte1) or not valeurs(texte2):
        l.append(f"- Attention : section « {TITRE} » absente d'une lecture ; comparer les lectures à la main.")
    l += ["", f"## Lecture 1 ({modele1})", texte1.strip(), "", f"## Lecture 2 ({modele2})", texte2.strip()]
    return "\n".join(l) + "\n", {"concordantes": len(conc), "a_confirmer": len(conf)}
