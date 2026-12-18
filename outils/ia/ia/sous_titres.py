"""Sous-titres calés au mot près et contrôle de la voix (lot C3).

Partie pure (testable sans appel) : comparaison tolérante des mots, alignement transcription ↔ script,
découpage en lignes courtes, écriture SRT et ASS. Partie tâches : `sous_titres` et `controle_voix`.
"""
import difflib
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from dataclasses import dataclass
from pathlib import Path

from . import EntreeInvalide, clients, fichiers
from .routage import executer

# Formats acceptés tels quels par Groq ; les autres (mov, mkv, avi…) passent d'abord par ffmpeg.
FORMATS_DIRECTS = {"flac", "mp3", "mp4", "mpeg", "mpga", "m4a", "ogg", "wav", "webm"}
TAILLE_DIRECTE_MAX = 24 * 1024 * 1024   # Groq gratuit : 25 Mo au plus


@dataclass
class Mot:
    texte: str      # forme affichée (ponctuation comprise)
    debut: float
    fin: float


# ------------------------------------------------------------------ nombres en lettres

_UNITES = ["zero", "un", "deux", "trois", "quatre", "cinq", "six", "sept", "huit", "neuf", "dix", "onze", "douze",
           "treize", "quatorze", "quinze", "seize"]
_DIZAINES = {2: "vingt", 3: "trente", 4: "quarante", 5: "cinquante", 6: "soixante"}


def _moins_de_100(n):
    if n <= 16:
        return [_UNITES[n]]
    if n < 20:
        return ["dix", _UNITES[n - 10]]
    d, u = divmod(n, 10)
    if d in (7, 9):   # soixante-dix…, quatre-vingt-dix…
        base = ["soixante"] if d == 7 else ["quatre", "vingt"]
        reste = _moins_de_100(10 + u)
        return base + (["et"] if d == 7 and u == 1 else []) + reste
    base = ["quatre", "vingt"] if d == 8 else [_DIZAINES[d]]
    if u == 0:
        return base
    return base + (["et"] if u == 1 and d != 8 else []) + [_UNITES[u]]


def _moins_de_1000(n):
    c, r = divmod(n, 100)
    mots = ([] if c == 0 else (["cent"] if c == 1 else [_UNITES[c], "cent"]))
    return mots + (_moins_de_100(r) if r or not mots else [])


def en_lettres(n: int) -> list[str]:
    """Nombre entier en mots français, sans traits d'union ni « s » final (forme de comparaison)."""
    if n == 0:
        return ["zero"]
    mots = []
    for valeur, nom in ((10 ** 9, "milliard"), (10 ** 6, "million"), (1000, "mille")):
        q, n = divmod(n, valeur)
        if q:
            mots += ([] if q == 1 and nom == "mille" else _moins_de_1000(q)) + [nom]
    if n:
        mots += _moins_de_1000(n)
    return mots


# ------------------------------------------------------------------ forme de comparaison

_ORDINAUX = {"1er": ["premier"], "1re": ["premiere"], "1ere": ["premiere"]}


def _sans_accents(s):
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def jetons(mot: str) -> list[str]:
    """Forme de comparaison d'un mot affiché : minuscules, sans accents ni ponctuation, apostrophes et traits
    d'union séparés, nombres écrits en chiffres convertis en lettres. Peut rendre zéro, un ou plusieurs jetons."""
    s = _sans_accents(mot.lower()).replace("’", "'").replace("œ", "oe").replace("æ", "ae")
    s = s.replace("%", " pour cent ").replace("€", " euros ")
    sortie = []
    for brut in re.split(r"[\s'\-]+", s):
        brut = brut.strip(".,;:!?«»\"()…")
        if brut in _ORDINAUX:
            sortie += _ORDINAUX[brut]
            continue
        m = re.fullmatch(r"(\d+)(?:e|eme)", brut)
        if m:   # 2e, 3eme → deuxieme… (forme simple, suffisante pour comparer)
            n = int(m.group(1))
            base = en_lettres(n)
            der = base[-1]
            der = {"un": "unieme", "cinq": "cinquieme", "neuf": "neuvieme"}.get(der, der.rstrip("e") + "ieme")
            sortie += base[:-1] + [der]
            continue
        for morceau in re.findall(r"\d+(?:[.,]\d+)?|[a-z]+", brut):
            if morceau[0].isdigit():
                ent, _, dec = morceau.replace(".", ",").partition(",")
                sortie += en_lettres(int(ent))
                if dec:
                    sortie += ["virgule"] + en_lettres(int(dec))
            else:
                sortie.append({"vingts": "vingt", "cents": "cent", "milles": "mille"}.get(morceau, morceau))
    return sortie


def _fusionner_milliers(mots: list[Mot]) -> list[Mot]:
    """« 10 000 » découpé en deux mots par la transcription → un seul mot."""
    res = []
    for m in mots:
        if (res and re.fullmatch(r"\d{1,3}(\s\d{3})*", res[-1].texte.strip())
                and re.fullmatch(r"\d{3}[.,;:!?]?", m.texte.strip())):
            res[-1] = Mot(res[-1].texte.strip() + " " + m.texte.strip(), res[-1].debut, m.fin)
        else:
            res.append(m)
    return res


def _aplatir(mots: list[Mot]):
    """Jetons de comparaison et, pour chacun, l'indice du mot d'origine."""
    jt, origine = [], []
    for i, m in enumerate(mots):
        texte = re.sub(r"(?<=\d) (?=\d{3}\b)", "", m.texte)   # 10 000 → 10000
        for j in jetons(texte):
            jt.append(j)
            origine.append(i)
    # années dites à l'ancienne : « mille six cent onze » et « seize cent onze » ont la même forme
    k = 0
    while k + 2 < len(jt):
        if jt[k] == "mille" and (k == 0 or jt[k - 1] not in _MOTS_NOMBRES):
            u = _UNITES.index(jt[k + 1]) if jt[k + 1] in _UNITES[1:10] else 0
            if u and jt[k + 2] == "cent":
                if u <= 6:   # mille six → seize : deux jetons deviennent un
                    jt[k:k + 2] = [_UNITES[10 + u]]
                    del origine[k + 1]
                else:        # mille sept → dix sept
                    jt[k] = "dix"
            elif jt[k + 1] == "cent":
                jt[k] = "onze"
        k += 1
    return jt, origine


_MOTS_NOMBRES = set(_UNITES) | set(_DIZAINES.values()) | {"cent", "mille", "million", "milliard", "et", "dix"}


# ------------------------------------------------------------------ alignement

def aligner(transcription: list[Mot], script: str):
    """Aligne les mots du script sur la transcription horodatée.
    Rend (mots du script horodatés, écarts). Écart : dict(type, script, entendu, debut)."""
    trans = _fusionner_milliers(transcription)
    mots_script = [Mot(w, 0.0, 0.0) for w in script.split()]
    js, os_ = _aplatir(mots_script)
    jt, ot = _aplatir(trans)
    debut_j, fin_j = [None] * len(js), [None] * len(js)
    ecarts = []
    sm = difflib.SequenceMatcher(None, js, jt, autojunk=False)
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            for k in range(i2 - i1):
                m = trans[ot[j1 + k]]
                debut_j[i1 + k], fin_j[i1 + k] = m.debut, m.fin
            continue
        ecrit = _texte_origine(mots_script, os_, i1, i2)
        entendu = _texte_origine(trans, ot, j1, j2)
        if op == "replace":
            d, f = trans[ot[j1]].debut, trans[ot[j2 - 1]].fin
            pas = (f - d) / (i2 - i1)
            for k in range(i2 - i1):
                debut_j[i1 + k], fin_j[i1 + k] = d + k * pas, d + (k + 1) * pas
            ecarts.append({"type": "different", "script": ecrit, "entendu": entendu, "debut": d})
        elif op == "delete":   # mot du script absent de l'audio : heures prises entre les voisins plus tard
            ecarts.append({"type": "manquant", "script": ecrit, "entendu": "", "debut": None, "_i": i1})
        else:   # insert : entendu mais absent du script
            ecarts.append({"type": "ajoute", "script": "", "entendu": entendu, "debut": trans[ot[j1]].debut})
    _combler(debut_j, fin_j, trans[-1].fin if trans else 0.0)
    for e in ecarts:
        if "_i" in e:
            e["debut"] = debut_j[e.pop("_i")] if js else 0.0
    horodates = []
    for i, m in enumerate(mots_script):
        idx = [k for k, o in enumerate(os_) if o == i]
        if idx:
            horodates.append(Mot(m.texte, min(debut_j[k] for k in idx), max(fin_j[k] for k in idx)))
        elif horodates:   # mot sans jeton (tiret, ponctuation isolée) : collé au précédent
            horodates[-1] = Mot(horodates[-1].texte + " " + m.texte, horodates[-1].debut, horodates[-1].fin)
    return horodates, ecarts


def _texte_origine(mots, origine, a, b):
    vus = []
    for k in range(a, b):
        if origine[k] not in vus:
            vus.append(origine[k])
    return " ".join(mots[i].texte for i in vus)


def _combler(debut, fin, fin_audio):
    """Jetons sans heure (mots manquants) : répartis entre la fin du voisin précédent et le début du suivant."""
    n = len(debut)
    i = 0
    while i < n:
        if debut[i] is not None:
            i += 1
            continue
        j = i
        while j < n and debut[j] is None:
            j += 1
        a = fin[i - 1] if i > 0 else 0.0
        b = debut[j] if j < n else max(a, fin_audio)
        pas = max(b - a, 0.0) / (j - i)
        for k in range(i, j):
            debut[k], fin[k] = a + (k - i) * pas, a + (k - i + 1) * pas
        i = j


# ------------------------------------------------------------------ découpage en lignes

@dataclass
class Reglage:
    mots: int = 4           # mots par ligne au plus
    caracteres: int = 24    # caractères par ligne au plus
    duree: float = 2.5      # durée d'affichage d'une ligne au plus (s)
    pause: float = 0.6      # silence entre deux mots qui force une nouvelle ligne (s)
    prolonger: float = 0.5  # une ligne reste affichée jusqu'à la suivante si l'écart est plus court (s)


def decouper(mots: list[Mot], r: Reglage = Reglage()) -> list[tuple[float, float, str]]:
    """Lignes (début, fin, texte) courtes, adaptées aux Shorts."""
    lignes, courant = [], []

    def clore():
        if courant:
            lignes.append([courant[0].debut, courant[-1].fin, " ".join(m.texte for m in courant)])
            courant.clear()

    for m in mots:
        if courant:
            texte = " ".join(x.texte for x in courant) + " " + m.texte
            if (len(courant) >= r.mots or len(texte) > r.caracteres or m.fin - courant[0].debut > r.duree
                    or m.debut - courant[-1].fin > r.pause):
                clore()
        courant.append(m)
        if re.search(r"[.!?…:;]$|[.!?…]»$", m.texte):   # fin de phrase : on coupe
            clore()
    clore()
    for a, b in zip(lignes, lignes[1:]):
        if 0 <= b[0] - a[1] < r.prolonger:
            a[1] = b[0]
        a[1] = min(a[1], b[0])   # jamais de chevauchement
    return [(round(d, 3), round(max(f, d + 0.05), 3), t) for d, f, t in lignes]


# ------------------------------------------------------------------ formats

def _h_srt(s):
    ms = int(round(s * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def _h_ass(s):
    cs = int(round(s * 100))
    return f"{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"


def en_srt(lignes) -> str:
    return "\n".join(f"{i}\n{_h_srt(d)} --> {_h_srt(f)}\n{t}\n" for i, (d, f, t) in enumerate(lignes, 1))


ENTETE_ASS = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Arial,{taille},&H00FFFFFF,&H0000FFFF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,6,2,2,60,60,{marge},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def en_ass(lignes, taille=80, marge=560) -> str:
    """Format vertical 1080 × 1920 : texte blanc cerné de noir, centré, assez haut pour éviter les boutons des Shorts."""
    corps = "".join(f"Dialogue: 0,{_h_ass(d)},{_h_ass(f)},Default,,0,0,0,,"
                    f"{t.replace('{', '(').replace('}', ')')}\n" for d, f, t in lignes)
    return ENTETE_ASS.format(taille=taille, marge=marge) + corps


def lire_srt(texte: str):
    """Relecture stricte d'un SRT (sert à le valider) : rend [(début, fin, texte)] ou lève ValueError."""
    blocs = [b for b in re.split(r"\n\s*\n", texte.strip()) if b.strip()]
    res, avant = [], 0.0
    for n, b in enumerate(blocs, 1):
        l = b.splitlines()
        x = re.fullmatch(r"(\d\d):(\d\d):(\d\d),(\d{3}) --> (\d\d):(\d\d):(\d\d),(\d{3})", l[1] if len(l) > 1 else "")
        if l[0].strip() != str(n) or not x or len(l) < 3:
            raise ValueError(f"bloc {n} mal formé")
        v = [int(g) for g in x.groups()]
        d = v[0] * 3600 + v[1] * 60 + v[2] + v[3] / 1000
        f = v[4] * 3600 + v[5] * 60 + v[6] + v[7] / 1000
        if f <= d or d < avant:
            raise ValueError(f"bloc {n} : heures incohérentes")
        res.append((d, f, "\n".join(l[2:])))
        avant = f
    return res


# ------------------------------------------------------------------ tâches

def preparer_audio(chemin: Path, dossier: Path) -> Path:
    """Audio ou vidéo → fichier envoyable à Groq. Vidéo ou fichier trop gros : piste son extraite par ffmpeg (mp3)."""
    if not chemin.is_file():
        raise EntreeInvalide(f"fichier introuvable : {chemin}")
    ext = chemin.suffix.lower().lstrip(".")
    video = ext in {"mp4", "webm", "mov", "mkv", "avi", "m4v"}
    if ext in FORMATS_DIRECTS and not video and chemin.stat().st_size <= TAILLE_DIRECTE_MAX:
        return chemin
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        if ext in FORMATS_DIRECTS and chemin.stat().st_size <= TAILLE_DIRECTE_MAX:
            return chemin
        raise EntreeInvalide("ffmpeg introuvable : impossible d'extraire le son de ce fichier "
                             "(format non accepté ou plus de 24 Mo).")
    sortie = dossier / "son.mp3"
    r = subprocess.run([ffmpeg, "-v", "error", "-y", "-i", str(chemin), "-vn", "-ac", "1", "-ar", "16000",
                        "-b:a", "48k", str(sortie)], capture_output=True, text=True)
    if r.returncode != 0 or not sortie.is_file():
        raise EntreeInvalide(f"extraction du son impossible : {r.stderr.strip()[:200]}")
    if sortie.stat().st_size > TAILLE_DIRECTE_MAX:
        raise EntreeInvalide("son de plus de 24 Mo même compressé (environ 70 minutes) : découper le fichier.")
    return sortie


def transcrire_mots(ctx, chemin: Path, langue="fr", script=None):
    """Transcription avec l'heure de chaque mot. Rend ([Mot], trajet, texte entier ponctué ou "")."""
    with tempfile.TemporaryDirectory() as tmp:
        audio = preparer_audio(chemin, Path(tmp))
        r, trajet = executer(ctx.reg, ctx.cpt, ctx.ordre("sous_titres"), "A",
                             lambda m: clients.transcrire_mots(m, audio, langue),
                             capacite="audio", octets=audio.stat().st_size)
    mots = [Mot(t.strip(), float(d), float(f)) for t, d, f in r["mots"] if t.strip()]
    if not mots:
        raise EntreeInvalide("transcription vide : aucun mot entendu")
    return mots, trajet, (r.get("texte") or "").strip()


def sous_titres(ctx, chemin: Path, base: Path, reglage: Reglage, script_texte=None, langue="fr", remplacer=False):
    from .taches import Resultat
    mots, trajet, texte_entier = transcrire_mots(ctx, chemin, langue)
    ecarts = []
    if script_texte:
        affiches, ecarts = aligner(mots, script_texte)
    elif texte_entier:   # mots rendus sans ponctuation : on la reprend du texte entier de la transcription
        affiches, _ = aligner(mots, texte_entier)
    else:
        affiches = mots
    lignes = decouper(affiches, reglage)
    def ecrire(voulu, contenu):
        if remplacer:
            return fichiers.remplacer(voulu, contenu)
        ecrit = fichiers.ecrire_nouveau(voulu, contenu)
        if ecrit != voulu:   # comportement inchangé ; seulement signalé
            print(f"{voulu.name} existe déjà : écrit sous {ecrit.name} (--sortie pour remplacer)", file=sys.stderr)
        return ecrit

    srt =ecrire(base.with_suffix(".srt"), en_srt(lignes))
    ass = ecrire(base.with_suffix(".ass"), en_ass(lignes))
    mots_tsv = ecrire(base.with_suffix(".mots.tsv"),
                      "debut\tfin\tmot\n" + "".join(f"{m.debut:.3f}\t{m.fin:.3f}\t{m.texte}\n" for m in mots))
    texte = (f"Sous-titres : {srt}\n            {ass}\nMots horodatés : {mots_tsv}\n"
             f"{len(lignes)} lignes, {len(mots)} mots entendus, durée {_h_srt(mots[-1].fin)}.")
    if script_texte:
        texte += f"\nTexte repris du script ; {len(ecarts)} écart(s) entre script et audio (voir ia controle-voix)."
    return Resultat(texte, {"lignes": len(lignes), "mots": len(mots), "ecarts": len(ecarts)}, [trajet])


def rapport_ecarts(ecarts) -> str:
    noms = {"different": "différent", "manquant": "manquant", "ajoute": "ajouté"}
    lignes = []
    for e in ecarts:
        # ponctuation collée au mot (« soir, ») retirée de l'affichage ; apostrophes et traits d'union gardés
        e = {**e, **{k: (e.get(k) or "").strip(" ,.;:!?…«»\"()") for k in ("script", "entendu")}}
        h = _h_srt(e["debut"] or 0.0)[:-1].replace(",", ".")   # HH:MM:SS.mm
        if e["type"] == "different":
            lignes.append(f"{h}  différent : script « {e['script']} » ; entendu « {e['entendu']} »")
        elif e["type"] == "manquant":
            lignes.append(f"{h}  manquant  : « {e['script']} » non entendu")
        else:
            lignes.append(f"{h}  ajouté    : « {e['entendu']} » entendu, absent du script")
    return "\n".join(lignes)


def controle_voix(ctx, audio: Path, script_texte: str, langue="fr"):
    from .taches import Resultat
    mots, trajet, _ = transcrire_mots(ctx, audio, langue)
    _, ecarts = aligner(mots, script_texte)
    if not ecarts:
        texte = f"Aucun écart : les {len(script_texte.split())} mots du script sont entendus."
    else:
        texte = f"{len(ecarts)} écart(s) entre le script et l'audio :\n" + rapport_ecarts(ecarts)
    return Resultat(texte, {"ecarts": len(ecarts), "mots": len(mots)}, [trajet])
